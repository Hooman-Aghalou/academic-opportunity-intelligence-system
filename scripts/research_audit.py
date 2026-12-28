"""Cross-check a frozen private investigation without ranking or retrieving anything."""
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

if __package__:
    from . import aois, dossiers, institution_map, opportunities, records, researchers, sources, storage, vocabulary
else:
    import aois, dossiers, institution_map, opportunities, records, researchers, sources, storage, vocabulary


def register(commands):
    parser = commands.add_parser("audit", help="Audit one private research snapshot offline")
    parser.add_argument("--offline", action="store_true", required=True)
    for name in ("graph", "ledger", "map_review", "people_review", "route_review", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--baseline-sha256")


def source_health(rows, ledger):
    """Use one denominator per required source instance and language, including missing instances."""
    attempts = ledger["observations"]
    languages = defaultdict(list)
    families = defaultdict(list)
    for row in rows:
        languages[row["language"]].append(row)
        families[row["family"]].append(row)

    def counts(items):
        return dict(planned=len(items), attempted=sum(bool(r["attempts"]) for r in items),
                    inspected=sum(r["status"] == "inspected" for r in items),
                    usable_on_snapshot=sum(not r["issues"] for r in items),
                    unresolved=sum(bool(r["issues"]) for r in items),
                    statuses=Counter(r["status"] for r in items))

    return dict(total=counts(rows), languages={k: counts(v) for k, v in languages.items()},
                families={k: counts(v) for k, v in families.items()},
                attempts=Counter(r["status"] for r in attempts), observations=attempts, checks=rows,
                cursors=[dict(index=i, **r) for i, r in enumerate(attempts) if r["cursor"]],
                failures=[dict(index=i, **r) for i, r in enumerate(attempts) if r["status"] != "inspected"])


def claim_checks(graph, rows, as_of, availability):
    """Follow both sides to their dated readings. Shared origins count at most once."""
    visits = {row["reference"]: row for row in rows if row.get("pages")}
    unresolved_availability = {k for statement in availability if statement["stated"] is None
                               for k in statement["claims"]}
    citations = {}
    groups = defaultdict(list)
    for key, row in graph.items():
        if row["kind"] == "claim" and row["predicate"] != "fact":
            route = researchers.scope_term(row["route"] or "")
            groups[row["subject"], row["predicate"], route].append(key)
        if row["kind"] != "evidence":
            continue
        ref = row["observation"]
        visit = graph[ref]
        origin = graph[visit["source"]]
        check = visits.get(ref)
        issues = list(check["issues"]) if check else ["unreconciled_visit"]
        if visit["retrieved"] != as_of or visit["captured"] not in (None, as_of):
            issues.append("dated_reading")
        citations[key] = dict(**row, source=visit["source"], lineage=origin["lineage"],
                              original=origin["url"], resolved=visit["resolved"], first_seen=visit["first_seen"],
                              published=visit["published"], language=visit["language"], fidelity=visit["fidelity"],
                              root=check["lineage_root"] if check else None,
                              authority=origin["authority"], retrieved=visit["retrieved"],
                              captured=visit["captured"], depth=visit["depth"], issues=issues)

    conflicts = []
    for ids in groups.values():
        values = {graph[k]["value"] for k in ids if graph[k]["value"] is not None}
        if len(values) > 1:
            conflicts.append(sorted(ids))
    contested = {key for group in conflicts for key in group}
    findings = {}
    for key, claim in graph.items():
        if claim["kind"] != "claim":
            continue
        supports = claim["supports"]
        issues = []
        if not supports:
            issues.append("missing_support")
        if claim["status"] != "verified":
            issues.append(claim["status"])
        if claim["verified"] != as_of:
            issues.append("verification_not_current")
        if claim["effective"] and claim["effective"] > as_of:
            issues.append("future_effective")
        if claim["predicate"] == "availability":
            if claim["effective"] != as_of:
                issues.append("availability_not_current")
            elif key in unresolved_availability:
                issues.append("review_availability")
        if key in contested:
            issues.append("conflicting_values")
        roots = set()
        lineages = set()
        urls = set()
        for item in supports + claim["refutes"]:
            citation = citations[item]
            if citation["issues"] or citation["depth"] != "full":
                issues.append("review_reading")
            if citation["authority"] not in ("issuer", "delegated") and claim["predicate"] != "fact":
                issues.append("secondary_source")
            if claim["verified"] and citation["retrieved"] > claim["verified"]:
                issues.append("reading_after_verification")
            source = graph[citation["source"]]
            pages = {page for page, _, _ in institution_map.passages(graph, [item])}
            lineage = researchers.scope_term(source["lineage"])
            root = citation["root"]
            if lineage in lineages or pages & urls or (root and root in roots):
                issues.append("shared_origin")
            lineages.add(lineage)
            roots.add(root)
            urls.update(pages)
        findings[key] = dict(**claim, issues=sorted(set(issues)))
    return dict(claims=findings, citations=citations, conflicting_values=sorted(conflicts),
                unsupported=[k for k, c in findings.items() if not c["supports"]],
                disputed=[k for k, c in findings.items() if c["refutes"]],
                needs_review=[k for k, c in findings.items() if c["issues"]])


def call_checks(graph, snapshot, routes, claims):
    """Reconcile the I08 display and the stricter I14 decision for each stable ID."""
    displayed = {row["id"]: row for row in snapshot["calls"]}
    sources.require(displayed.keys() == routes["calls"].keys())
    rejected = []
    calls = {}
    for key, reviewed in routes["calls"].items():
        candidate = displayed[key]
        proposed = any(graph[c]["value"] == "open" for c in reviewed["openings"])
        if reviewed["state"] != "current_call" and (proposed or candidate["state"] == "actionable"):
            rejected.append(key)
        related = reviewed["openings"] + reviewed["deadlines"]
        cautions = [k for k in related if claims["claims"][k]["issues"]]
        calls[key] = dict(dossier=candidate, review=reviewed, claim_reviews=cautions)
    return dict(calls=calls, blocked_open_ids=rejected,
                display_downgrades=[k for k in rejected if displayed[k]["state"] == "actionable"],
                states=Counter(row["state"] for row in routes["calls"].values()))


def compare(report, baseline, pin):
    """A trusted prior report is a denominator, never an input to discovery."""
    sources.require(vocabulary.digest(baseline) == pin and baseline["schema"] == report["schema"]
                    and report["context"] == baseline["context"]
                    and report["mapping"]["boundary"] == baseline["mapping"]["boundary"]
                    and report.keys() == baseline.keys()
                    and baseline["inventory"].keys() == report["inventory"].keys()
                    and baseline["second_pass"] is None)
    if baseline["pins"] == report["pins"]:
        sources.require(baseline["inventory"] == report["inventory"])
    changes = {}
    for kind, inventory in report["inventory"].items():
        previous = baseline["inventory"][kind]
        sources.require(baseline["counts"][kind] == len(previous)
                        and all(row["kind"] == kind for row in previous.values()))
        added = sorted(inventory.keys() - previous.keys())
        removed = sorted(previous.keys() - inventory.keys())
        changed = sorted(k for k in inventory.keys() & previous.keys() if inventory[k] != previous[k])
        changes[kind] = dict(before=len(previous), after=len(inventory), additional=added,
                             missing=removed, changed=changed)

    def current(snapshot):
        return {k for k, row in snapshot["recruitment"]["calls"].items()
                if row["review"]["state"] == "current_call"}

    citations = report["evidence"]["citations"]
    before = baseline["evidence"]["citations"]
    return dict(baseline_sha256=pin, same_inputs=baseline["pins"] == report["pins"], changes=changes,
                new_evidence=sorted(citations.keys() - before.keys()),
                lost_evidence=sorted(before.keys() - citations.keys()),
                new_snapshot_calls=sorted(current(report) - current(baseline)),
                lost_snapshot_calls=sorted(current(baseline) - current(report)),
                gaps_before=baseline["gap_counts"], gaps_after=report["gap_counts"])


def audit(data, ledger, mapping, people_review, route_review, *, baseline=None, pin=None):
    snapshot = dossiers.project(data, evidence=True)
    mapped = institution_map.audit(data, ledger, mapping)
    people = researchers.audit(data, ledger, mapping, people_review)
    routes = opportunities.audit(data, ledger, mapping, route_review)
    graph = data["records"]
    context = dict(graph[mapped["run"]], run=mapped["run"], name=mapped["name"], country=mapped["country"])
    queue = context.pop("queue")
    inventory = {kind: {} for kind in sorted(records.ENTITIES | {"identity", "coverage"})}
    names = defaultdict(list)
    for key, row in graph.items():
        if row["kind"] == "person":
            names[researchers.scope_term(row["name"])].append(key)
        if row["kind"] in inventory:
            inventory[row["kind"]][key] = row
    sources.require(inventory["person"].keys() == people["inventory"].keys()
                    and inventory["opportunity"].keys() == routes["calls"].keys())
    checks = routes["checks"]
    claims = claim_checks(graph, checks, mapped["as_of"], routes["availability"])
    calls = call_checks(graph, snapshot, routes, claims)
    gaps = dict(mapping=mapped["gaps"], people=[g for g in people["gaps"] if g["reason"] != "map"],
                opportunities=[g for g in routes["gaps"] if g["reason"] != "map"])
    # Preserve the detailed procedures alongside their denominators. A reviewed
    # exclusion still warrants attention when it contains a person or programme.
    linked = defaultdict(set)
    # Children of an excluded parent can be relevant even without a listed member.
    for key, unit in mapped["units"].items():
        if unit["decision"] != "outside":
            linked[unit["parent"]].add(key)
    for key, row in graph.items():
        if row["kind"] in ("role", "project", "programme"):
            linked[row["unit"]].add(key)
        elif row["kind"] == "evidence":
            for unit in mapped["units"].keys() & set(row["subjects"]):
                linked[unit].update(k for k in row["subjects"] if graph[k]["kind"] in (
                    "person", "role", "output", "opportunity", "project", "programme"))
    gaps["branches"] = [dict(reason="review_exclusion", unit=k, leads=sorted(linked[k]))
                        for k, unit in mapped["units"].items() if unit["decision"] == "outside" and linked[k]]
    gaps["names"] = [dict(reason="same_name", people=sorted(ids)) for ids in names.values() if len(ids) > 1]
    health = source_health(checks, ledger)
    counts_by_unit = Counter(row["decision"] for row in mapped["units"].values())
    units = [k for k, row in mapped["units"].items() if row["decision"] != "outside"]
    branches = dict(decisions=counts_by_unit, required=len(units), required_ids=sorted(units),
                    inspected=sum(mapped["units"][k]["inspected"] for k in units),
                    unfinished=[k for k in units if not mapped["units"][k]["inspected"]],
                    exclusions_to_review=len(gaps["branches"]))
    route_checks = {key: dict(**row, remaining=row["planned"] - row["inspected"])
                    for key, row in routes["routes"].items()}
    counts = {name: len(rows) for name, rows in gaps.items()}
    counts.update(unfinished_units=len(branches["unfinished"]),
                  remaining_route_checks=sum(r["remaining"] for r in route_checks.values()),
                  claim_reviews=len(claims["needs_review"]), blocked_open=len(calls["blocked_open_ids"]),
                  unresolved_source_languages=health["total"]["unresolved"], queued=len(queue))
    report = dict(schema="aois-research-audit/1", context=context, queue=queue,
                  pins=dict(graph=mapped["graph_sha256"], ledger=mapped["ledger_sha256"],
                            mapping=mapped["review_sha256"], people=vocabulary.digest(people_review),
                            routes=vocabulary.digest(route_review), dossier=snapshot["revision"]),
                  inventory=inventory, counts={k: len(v) for k, v in inventory.items()},
                  mapping=mapped, branches=branches, sources=health, researchers=people["inventory"],
                  channel_yield=people["yield_by_channel"], routes=route_checks,
                  people_review=people_review, route_review=route_review,
                  history_signals=routes["signals"], boundary_confirmed=mapped["boundary_confirmed"],
                  availability=routes["availability"], hypotheses=route_review["hypotheses"],
                  evidence=claims, recruitment=calls, checked_observations=people["checked_observations"],
                  identity_reviews=[g for g in gaps["people"] + gaps["names"]
                                    if g["reason"] in ("review_identity_pair", "identifier_collision", "same_name")],
                  gaps=gaps, gap_counts=counts, second_pass=None,
                  coverage="partial", qualification=routes["qualification"], requests=0,
                  live_authorized=False, incremental_spend_usd=0)
    if baseline is not None or pin is not None:
        sources.require(isinstance(baseline, dict) and isinstance(pin, str))
        report["second_pass"] = compare(report, baseline, pin)
    # Freeze the in-memory proposal too when a caller later extends the same graph.
    return deepcopy(report)


def run(args):
    def read(path):
        return aois.load(dossiers.private_path(path, source=True))

    sources.require(args.output.suffix.lower() == ".json")
    result = audit(read(args.graph), read(args.ledger), read(args.map_review),
                   read(args.people_review), read(args.route_review),
                   baseline=read(args.baseline) if args.baseline else None, pin=args.baseline_sha256)
    aois.create(dossiers.private_path(args.output), storage.encode(result))
    return dict(created=True, schema=result["schema"], revision=vocabulary.digest(result),
                coverage=result["coverage"], gaps=result["gap_counts"], requests=0,
                live_authorized=False, incremental_spend_usd=0)
