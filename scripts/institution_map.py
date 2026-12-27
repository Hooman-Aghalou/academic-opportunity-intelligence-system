"""Audit one declared institution map from private research records and source checks."""
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from unicodedata import normalize
from urllib.parse import urlsplit

if __package__:
    from . import aois, dossiers, records, sources, storage, vocabulary
else:
    import aois, dossiers, records, sources, storage, vocabulary


# The map pass is independent of route-specific HR, admissions and funding checks.
FAMILIES = {"structure", "directory", "lab", "cris", "repository", "scholarly",
            "grant", "news", "archive"}
RELATIONS = {"joint", "affiliate", "campus", "renamed_to", "merged_into", "linked"}
UNITS = {"faculty", "school", "department", "institute", "centre", "lab", "group",
         "programme", "doctoral_school", "campus", "affiliate", "joint", "platform", "other"}
BLOCKED = {"blocked", "unavailable", "retired", "language_gap", "terms_unknown",
           "failed", "empty", "rate_limited"}


def register(commands):
    parser = commands.add_parser("map", help="Prepare or audit a private institution map offline")
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("graph", type=Path)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--review", type=Path)


def prepare(data, ledger):
    run_id, institution, _, _ = records.validate(data)
    graph = data["records"]
    shell = dict(schema="aois-map-review/1", run=run_id, institution=institution,
                 graph_sha256=vocabulary.digest(data), ledger_sha256=vocabulary.digest(ledger),
                 boundary=dict(decision="uncertain", reason=None, evidence=[]),
                 portals={}, reconciled={}, links=[], gaps=[], units={})
    for key, row in graph.items():
        if row["kind"] == "unit":
            shell["units"][key] = dict(type="other", placement=[], themes=[], rationale=None,
                                       decision="uncertain", evidence=[], traversal=[])
    return shell


def reconcile(graph, ledger, review, as_of):
    """Join the I06 latest check to a dated I03 observation and its inspected passages."""
    registry, pack = sources.catalog()
    audit = sources.audit(registry, pack, ledger)
    sources.require(ledger["scope"] == review["run"])
    sources.require(graph[review["institution"]]["country"] == pack["country"])
    observations = ledger["observations"]
    seen = set()
    for obs in observations:
        sources.require(obs["observed"] <= as_of)
        if obs["pages"]:
            ref = obs["reference"]
            records.field(graph, "observation", ref)
            visit = graph[ref]
            origin = graph[visit["source"]]
            sources.require(ref not in seen and visit["language"] == obs["language"]
                            and visit["retrieved"] == obs["observed"]
                            and origin["url"] == ledger["instances"][obs["instance"]]["url"])
            seen.add(ref)

    # A passage about another subject cannot silently reconcile known unit leads.
    leads = {}
    subjects = review["units"].keys() | {review["institution"]}
    for key, row in graph.items():
        if row["kind"] == "evidence" and subjects.intersection(row["subjects"]):
            leads.setdefault(row["observation"], set()).add(key)

    checked = {}
    rows = []
    decisions = review["reconciled"]
    sources.require(isinstance(decisions, dict) and decisions.keys() <= seen)
    for reference, ids in decisions.items():
        records.field(graph, "+evidence", ids)
        for key in ids:
            sources.require(graph[key]["observation"] == reference)
    for row in audit["rows"]:
        if row["family"] not in FAMILIES:
            continue
        rows.append(row)
        if row["latest"] is None:
            continue
        obs = observations[row["latest"]]
        row.update(filters=obs["filters"], years=obs["years"], pages=obs["pages"],
                   reference=obs["reference"])
        if any(observations[i]["cursor"] for i in row["attempts"][:-1]) and obs["status"] != "inspected":
            row["issues"].append("prior_pagination_unresolved")
        if not obs["pages"]:
            continue
        ref = obs["reference"]
        visit = graph[ref]
        url = graph[visit["source"]]["url"]
        resolved, original = urlsplit(visit["resolved"]), urlsplit(url)
        if resolved.netloc != original.netloc:
            row["issues"].append("redirect_authority")
        if resolved.scheme != original.scheme:
            row["issues"].append("redirect_scheme")
        if obs["filters"] or (obs["years"] and row["family"] not in {"archive", "grant"}):
            row["issues"].append("filtered_scope")
        if visit["depth"] != "full":
            row["issues"].append("insufficient_depth")
        if not leads.get(ref):
            row["issues"].append("no_map_evidence")
        elif not leads[ref].issubset(decisions.get(ref, [])):
            row["issues"].append("reconciliation_pending")
        if row["issues"]:
            continue
        for key in decisions[ref]:
            checked[key] = row
    return rows, checked


def passages(graph, ids):
    """Match the original or resolved page across copied observations and record IDs."""
    def clean(value):
        return " ".join(normalize("NFKC", value).casefold().split())

    for key in ids:
        evidence = graph[key]
        visit = graph[evidence["observation"]]
        for url in (graph[visit["source"]]["url"], visit["resolved"]):
            parts = urlsplit(url)
            # urlsplit folds hostname case, while paths and query strings retain theirs.
            port = parts.port if parts.port is not None else (443 if parts.scheme == "https" else 80)
            page = parts.scheme, parts.hostname, port, parts.path, parts.query
            for field in ("locator", "passage"):
                yield page, field, clean(evidence[field])


def audit(data, ledger, review):
    shell = prepare(data, ledger)
    sources.fields(review, " ".join(shell))
    for field in ("schema", "run", "institution", "graph_sha256", "ledger_sha256"):
        sources.require(shell[field] == review[field])
    graph = data["records"]
    root = review["institution"]
    context = graph[review["run"]]
    screens = review["units"]
    sources.require(isinstance(screens, dict) and screens.keys() == shell["units"].keys())
    rows, checked = reconcile(graph, ledger, review, context["as_of"])
    gaps = []

    def issue(reason, *, pending=True, **details):
        gaps.append(dict(reason=reason, pending=pending, **details))

    def support(ids, subjects, families=None, *, official=False):
        records.field(graph, "*evidence", ids)
        usable = bool(ids)
        for key in ids:
            evidence = graph[key]
            sources.require(subjects <= set(evidence["subjects"]))
            row = checked.get(key)
            visit = graph[evidence["observation"]]
            if not row or (families and row["family"] not in families):
                usable = False
            if official and graph[visit["source"]]["authority"] != "issuer":
                usable = False
        return usable

    disputed = set()
    for key, claim in graph.items():
        if (claim["kind"] == "claim" and claim["status"] == "disputed"
                and (claim["subject"] == root or claim["subject"] in screens)):
            disputed.add(claim["subject"])
            issue("disputed_fact", unit=claim["subject"], claim=key,
                  supports=claim["supports"], refutes=claim["refutes"])

    boundary = review["boundary"]
    sources.fields(boundary, "decision reason evidence")
    sources.require(boundary["decision"] in ("confirmed", "uncertain"))
    if boundary["reason"] is not None:
        sources.text(boundary["reason"])
    supported = support(boundary["evidence"], {root}, {"structure"}, official=True)
    confirmed = bool(root not in disputed and supported and boundary["reason"] and boundary["decision"] == "confirmed")
    if not confirmed:
        issue("boundary_unconfirmed")
    top = sorted(key for key in screens if not graph[key]["parent"])
    if not top:
        issue("no_top_level_units")

    # Count every registered source instance × required language, even failed attempts.
    for row in rows:
        if row["issues"]:
            terminal = row["status"] in BLOCKED and not row["cursor"] and not row["pages"]
            terminal = terminal and "prior_pagination_unresolved" not in row["issues"]
            issue("source", pending=not terminal, source=row["source"], instance=row["instance"],
                  language=row["language"], issues=row["issues"], cursor=row["cursor"], gap=row["gap"])

    portals = review["portals"]
    instances = {row["instance"] for row in rows if row["family"] == "cris" and row["instance"]}
    sources.require(isinstance(portals, dict) and portals.keys() <= instances)
    detected = []
    for key in sorted(instances):
        if key in portals:
            portal = portals[key]
            sources.fields(portal, "platform discovery contents")
            sources.text(portal["platform"])
            delegated = support(portal["discovery"], {root}, {"structure"}, official=True)
            inspected = support(portal["contents"], {root}, {"cris"})
            if delegated and inspected and any(
                    e in checked and checked[e]["instance"] == key for e in portal["contents"]):
                detected.append(key)
                continue
        issue("portal_unverified", instance=key)
    if not instances:
        issue("portal_detection_pending")

    sources.require(isinstance(review["links"], list))
    linked = set()
    succession = TopologicalSorter()
    for row in review["links"]:
        sources.fields(row, "origin target relation effective status evidence")
        left, right = row["origin"], row["target"]
        sources.require(left in screens and right in (screens.keys() | {root}) and left != right)
        sources.require(row["relation"] in RELATIONS and row["status"] in ("confirmed", "uncertain"))
        if row["effective"] is not None:
            sources.day(row["effective"])
            sources.require(row["effective"] <= context["as_of"])
        proof = support(row["evidence"], {left, right}, official=True)
        if not proof or row["status"] != "confirmed":
            issue("relationship_unresolved", origin=left, target=right)
        elif row["relation"] in ("renamed_to", "merged_into"):
            succession.add(right, left)
        linked.update((left, right))
    # A stable predecessor ID cannot succeed itself, even via mixed link types.
    try:
        succession.prepare()
    except CycleError as exc:
        issue("succession_cycle", cycle=exc.args[1])

    coverage = {}
    for key, row in graph.items():
        if row["kind"] == "coverage":
            sources.require(row["unit"] not in coverage)
            coverage[row["unit"]] = key

    units = {}
    for key in sorted(screens):
        unit = graph[key]
        parent = unit["parent"] or root
        screen = screens[key]
        sources.fields(screen, "type placement themes rationale decision evidence traversal")
        sources.require(screen["type"] in UNITS)
        sources.strings(screen["themes"], True)
        if screen["rationale"] is not None:
            sources.text(screen["rationale"])
        decision = screen["decision"]
        sources.require(decision in ("relevant", "uncertain", "outside"))
        placed = support(screen["placement"], {key, parent}, official=True)
        if not placed:
            issue("placement_unconfirmed", unit=key)
        thematic = support(screen["evidence"], {key}, {"structure", "lab", "directory", "cris"},
                           official=True)
        screened = bool(key not in disputed and thematic and screen["themes"] and screen["rationale"])
        if not screened:
            issue("theme_review", unit=key)
        entry = graph.get(coverage.get(key))
        walked = support(screen["traversal"], {key}, {"structure", "lab", "directory", "cris"})
        walked = walked and set(passages(graph, screen["traversal"])).isdisjoint(
            passages(graph, screen["evidence"]))
        inspected = bool(walked and entry and entry["status"] == "checked" and not entry["gap"])
        # A proposed exclusion is only effective after review. Keep cross-links open.
        if decision == "outside" and (not (confirmed and placed and screened) or key in linked
                                      or (entry and not inspected)):
            decision = "uncertain"
        if not screened:
            decision = "uncertain"
        if entry and not inspected:
            issue("unfinished_branch", pending=entry["status"] != "blocked" or bool(entry["cursor"]),
                  unit=key, coverage=coverage[key], gap=entry["gap"], cursor=entry["cursor"])
        elif decision != "outside" and not inspected:
            issue("traversal_required", unit=key)
        units[key] = dict(name=unit["name"], parent=parent, review=screen, screened=screened,
                          decision=decision, inspected=inspected, coverage=coverage.get(key))

    sources.require(isinstance(review["gaps"], list))
    for row in review["gaps"]:
        sources.fields(row, "unit reason next")
        sources.require(row["unit"] in screens or row["unit"] == root)
        sources.text(row["reason"])
        sources.text(row["next"])
        issue(row["reason"], unit=row["unit"], next=row["next"])
    for task in context["queue"]:
        issue("queued", next=task)

    status = "coverage-complete"
    if any(row["pending"] for row in gaps):
        status = "partial"
    elif gaps:
        status = "coverage-complete with unresolved gaps"
    counts = dict(mapped=len(units), top_level=len(top),
                  top_screened=sum(units[k]["screened"] for k in top),
                  screened=sum(r["screened"] for r in units.values()),
                  inspected=sum(r["inspected"] for r in units.values()),
                  accounted=sum(r["screened"] and (r["decision"] == "outside" or r["inspected"]
                                or bool(r["coverage"])) for r in units.values()),
                  source_language=len(rows), attempted=sum(bool(r["attempts"]) for r in rows),
                  successful=sum(not r["issues"] for r in rows))
    return dict(schema="aois-institution-map/1", run=review["run"], institution=root,
                name=graph[root]["name"], country=graph[root]["country"],
                scope=context["scope"], as_of=context["as_of"], top_level=top, units=units,
                boundary=boundary, boundary_confirmed=confirmed, links=review["links"],
                portals=portals, detected=detected, reconciled=review["reconciled"],
                graph_sha256=review["graph_sha256"], ledger_sha256=review["ledger_sha256"],
                review_sha256=vocabulary.digest(review), checks=rows, gaps=gaps,
                coverage=status, confidence="low" if status == "partial" else "medium" if gaps else "high",
                qualification="procedure completed; source coverage remains incomplete." if gaps else None,
                counts=counts, requests=0, live_authorized=False, incremental_spend_usd=0)


def run(args):
    def read(path):
        return aois.load(dossiers.private_path(path, source=True))

    graph, ledger = read(args.graph), read(args.ledger)
    if args.review:
        result = audit(graph, ledger, read(args.review))
    else:
        result = prepare(graph, ledger)
        # Reject mismatched ledgers before publishing the starter.
        reconcile(graph["records"], ledger, result, graph["records"][result["run"]]["as_of"])
    if args.output.suffix.lower() != ".json":
        raise ValueError
    aois.create(dossiers.private_path(args.output), storage.encode(result))
    return dict(created=True, schema=result["schema"], revision=vocabulary.digest(result),
                coverage=result.get("coverage", "partial"), gaps=len(result["gaps"]),
                requests=0, live_authorized=False, incremental_spend_usd=0)
