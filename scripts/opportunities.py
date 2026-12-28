"""Private, offline opportunity and historical review over I03, I06 and I12 records."""
from collections import defaultdict
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

if __package__:
    from . import aois, dossiers, institution_map, records, researchers, sources, storage, vocabulary
else:
    import aois, dossiers, institution_map, records, researchers, sources, storage, vocabulary


require = sources.require
CALL_FAMILIES = {"degree", "employment", "delegated_hr", "funding", "mobility"}
SIGNALS = {"history", "project", "grant", "output", "role"}
PROCESSES = {"admission", "employment", "funding", "nomination", "consent", "host", "other"}


def register(commands):
    parser = commands.add_parser("opportunities", help="Review opportunity routes and history offline")
    parser.add_argument("--offline", action="store_true", required=True)
    for name in ("graph", "ledger", "map_review", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--review", type=Path)


def prepare(data, ledger, mapping):
    report = institution_map.audit(data, ledger, mapping)
    _, pack = sources.catalog()
    shell = dict(schema="aois-opportunity-review/1", run=report["run"], institution=report["institution"],
                 graph_sha256=report["graph_sha256"], ledger_sha256=report["ledger_sha256"],
                 map_sha256=report["review_sha256"], routes={}, calls={}, hypotheses=[], gaps=[])
    for route in pack["routes"]:
        shell["routes"][route] = dict(observations=[], leads=[])
    for key, row in data["records"].items():
        if row["kind"] == "opportunity":
            shell["calls"][key] = dict(attachments="unknown", documents=[], processes={})
    return shell, report


def checks(graph, ledger, as_of, gaps):
    """Retain all attempts. Only a latest, inspected primary page can support a current claim."""
    registry, pack = sources.catalog()
    rows = sources.audit(registry, pack, ledger)["rows"]
    visits = ledger["observations"]
    candidates = {}
    endpoints = defaultdict(list)
    for row in rows:
        instance = row["instance"]
        if row["latest"] is not None:
            obs = visits[row["latest"]]
            row.update(reference=obs["reference"], pages=obs["pages"], filters=obs["filters"], years=obs["years"])
            if obs["filters"] or (obs["years"] and row["family"] not in ("archive", "grant")):
                row["issues"].append("limited_scope")
            entry = ledger["instances"][instance]
            endpoints[researchers.endpoint(entry)[1:], row["language"]].append(row)
            if obs["pages"]:
                ref = obs["reference"]
                visit = graph[ref]
                if visit["depth"] != "full":
                    row["issues"].append("incomplete_read")
                if visit["retrieved"] != as_of or visit["captured"] not in (None, as_of):
                    row["issues"].append("dated_visit")
                source = graph[visit["source"]]
                if (not dossiers.visible_link(source["url"]) or not dossiers.visible_link(visit["resolved"])
                        or researchers.endpoint(entry)[1:] !=
                        researchers.endpoint(dict(entry, url=visit["resolved"]))[1:]):
                    row["issues"].append("redirect")
                if source["authority"] != row["authority"]:
                    row["issues"].append("authority_mismatch")
        if any(visits[i]["cursor"] for i in row["attempts"][:-1]) and row["status"] != "inspected":
            row["issues"].append("prior_pagination_unresolved")
        if row["issues"]:
            gaps.append(dict(reason="source", source=row["source"], instance=instance,
                             language=row["language"], issues=row["issues"], cursor=row["cursor"], gap=row["gap"]))
        elif row["family"] in CALL_FAMILIES | {"lab", "directory"}:
            candidates[row["reference"]] = row

    for aliases in endpoints.values():
        if len(aliases) > 1:
            for row in aliases:
                candidates.pop(row["reference"], None)
                row["issues"].append("reconcile_aliases")
            gaps.append(dict(reason="reconcile_aliases", instances=[r["instance"] for r in aliases]))
    for ref, row in list(candidates.items()):
        if row["authority"] != "delegated":
            continue
        evidence = visits[row["latest"]]["delegation_reference"]
        link = graph.get(evidence, {})
        issuer = candidates.get(link.get("observation"))
        if (link.get("kind") != "evidence" or not issuer or issuer["family"] != "employment"
                or issuer["instance"] != ledger["instances"][row["instance"]]["original"]
                or issuer["language"] != row["language"]
                or not any(graph[k]["kind"] == "opportunity" for k in link["subjects"])):
            del candidates[ref]
            row["issues"].append("review_delegation")
            gaps.append(dict(reason="review_delegation", observation=ref))
        else:
            row["delegation"] = evidence
    return rows, candidates


def branches(graph, ledger, routes, rows, gaps):
    """Preserve raw leads even if the review has no decisions or no vacancy."""
    observations = ledger["observations"]
    results = {}
    for route, decision in routes.items():
        sources.fields(decision, "observations leads")
        records.field(graph, "*observation", decision["observations"])
        records.field(graph, "*entity", decision["leads"])
        planned = [r for r in rows if route in r["routes"]]
        references = {observations[i]["reference"] for r in planned for i in r["attempts"]
                      if observations[i]["pages"]}
        require(set(decision["observations"]) <= references)
        pending = [row for row in planned if row["issues"] or row["reference"] not in decision["observations"]]
        results[route] = dict(planned=len(planned), inspected=len(planned) - len(pending),
                              leads=decision["leads"], observations=decision["observations"])
        if pending:
            gaps.append(dict(reason="route_review", route=route, remaining=len(pending)))
    return results


def primary(graph, key, checked, subject, route):
    evidence = graph[key]
    ref = evidence["observation"]
    row = checked.get(ref)
    if not row or subject not in evidence["subjects"]:
        return False
    statement = graph[subject]["kind"] in ("person", "unit")
    if statement:
        # General lab and directory pages can contain an explicit route statement
        # even when the registry assigns no opportunity pass to that source.
        if not row["routes"]:
            return row["family"] in ("directory", "lab")
        if row["family"] not in ("lab", "degree", "employment", "delegated_hr"):
            return False
    elif row["family"] not in CALL_FAMILIES:
        return False
    if route not in row["reviewed_routes"]:
        return False
    if row["authority"] == "delegated":
        link = graph[row["delegation"]]
        issuer = checked[link["observation"]]
        if subject not in link["subjects"] or route not in issuer["reviewed_routes"]:
            return False
        if statement:
            return any(graph[k]["kind"] == "opportunity" and graph[k]["route"] == route
                       for k in link["subjects"])
    return True


def verified(graph, claim, checked, as_of, route):
    if claim["predicate"] != "availability" and claim["route"] not in (None, route):
        return False
    return (claim["status"] == "verified" and claim["verified"] == as_of
            and (claim["effective"] is None or claim["effective"] <= as_of)
            and all(primary(graph, key, checked, claim["subject"], route) for key in claim["supports"]))


def distinct_documents(graph, openings, documents):
    """Treat every passage on the same original or resolved page as one reading."""
    body = {e for claim in openings for e in graph[claim]["supports"]} - set(documents)
    if not body:
        return False
    pages = {page for page, _, _ in institution_map.passages(graph, body)}
    return all(page not in pages for page, _, _ in institution_map.passages(graph, documents))


def processes(graph, key, review, openings, deadlines, checked, gaps):
    sources.fields(review, "attachments documents processes")
    status = review["attachments"]
    docs = review["documents"]
    records.field(graph, "*evidence", docs)
    require(status in ("unknown", "none", "reviewed", "partial"))
    require((status != "none" or not docs) and (status != "reviewed" or docs))
    route = graph[key]["route"]
    issues = []
    if (status in ("unknown", "partial")
            or any(not primary(graph, e, checked, key, route) for e in docs)
            or (docs and not distinct_documents(graph, openings, docs))):
        issues.append("attachment_review")
    steps = review["processes"]
    sources.mapping(steps)
    dependencies = {}
    assigned = set()
    for name, step in steps.items():
        sources.fields(step, "type requires instructions deadlines")
        require(step["type"] in PROCESSES)
        sources.strings(step["requires"], True)
        require(set(step["requires"]) <= steps.keys())
        dependencies[name] = step["requires"]
        records.field(graph, "*claim", step["deadlines"])
        require(set(step["deadlines"]) <= set(deadlines))
        assigned.update(step["deadlines"])
        records.field(graph, "*evidence", step["instructions"])
        if not step["instructions"] or not all(primary(graph, e, checked, key, route)
                                               for e in step["instructions"]):
            issues.append("process_instructions")
        if not step["deadlines"]:
            issues.append("process_deadline_unknown")
    try:
        order = list(TopologicalSorter(dependencies).static_order())
    except CycleError:
        raise ValueError from None
    if not steps or assigned != set(deadlines):
        issues.append("process_review")
    for issue in sorted(set(issues)):
        gaps.append(dict(reason=issue, opportunity=key))
    return order, issues


def audit(data, ledger, mapping, review):
    shell, report = prepare(data, ledger, mapping)
    graph = data["records"]
    sources.fields(review, " ".join(shell))
    for section in ("routes", "calls"):
        require(isinstance(review[section], dict) and review[section].keys() == shell[section].keys())
    for name in shell.keys() - {"routes", "calls", "hypotheses", "gaps"}:
        require(review[name] == shell[name])
    gaps = [dict(reason="map", detail=g) for g in report["gaps"]]
    require(isinstance(review["gaps"], list) and isinstance(review["hypotheses"], list))
    for gap in review["gaps"]:
        sources.fields(gap, "reason next")
        sources.text(gap["reason"])
        sources.text(gap["next"])
        gaps.append(dict(reason="operator", detail=gap))
    for idea in review["hypotheses"]:
        sources.fields(idea, "signal question")
        require(idea["signal"] in graph and graph[idea["signal"]]["kind"] in SIGNALS)
        sources.text(idea["question"])
    as_of = report["as_of"]
    rows, checked = checks(graph, ledger, as_of, gaps)
    routes = branches(graph, ledger, review["routes"], rows, gaps)
    for ref, source in checked.items():
        source["reviewed_routes"] = [r for r in source["routes"] if ref in routes[r]["observations"]]
    index = defaultdict(list)
    statements = defaultdict(list)
    signals = {}
    inventory = {}
    for key, row in graph.items():
        if row["kind"] == "claim":
            index[row["subject"], row["predicate"]].append(key)
            if row["predicate"] == "availability":
                statements[row["subject"], researchers.scope_term(row["route"] or "")].append(key)
        elif row["kind"] in SIGNALS:
            signals[key] = row
        elif row["kind"] in ("programme", "cycle", "funding", "opportunity"):
            inventory[key] = row

    availability = []
    for (subject, route), ids in statements.items():
        claims = [graph[k] for k in ids]
        current = bool(route and len({c["value"] for c in claims}) == 1
                       and all(c["effective"] == as_of and verified(graph, c, checked, as_of, route)
                               for c in claims))
        if graph[subject]["kind"] == "unit" and not researchers.verified_placement(report, subject):
            current = False
        if not current:
            gaps.append(dict(reason="availability_review", subject=subject, claims=ids))
        availability.append(dict(subject=subject, route=route, claims=ids,
                                 stated=claims[0]["value"] if current else None))

    calls = {}
    for call in dossiers.assess(graph, as_of):
        key = call["id"]
        row = graph[key]
        cycle = graph[row["cycle"]]
        programme = graph[cycle["programme"]]
        decision = review["calls"][key]
        openings = index[key, "opening"]
        order, issues = processes(graph, key, decision, openings, call["deadlines"], checked, gaps)
        relevant = openings + call["deadlines"]
        supported = openings and all(verified(graph, graph[k], checked, as_of, row["route"])
                                     for k in relevant)
        if call["state"] == "historical":
            # An ended cycle alone has no primary closure passage in the v1 graph.
            supported = supported and all(graph[k]["value"] == "closed" for k in openings)
        if call["state"] != "uncertain" and (not supported
                or not researchers.verified_placement(report, programme["unit"])
                or programme["route"] != row["route"]):
            call.update(state="uncertain", reason="recheck primary evidence")
        if call["state"] == "actionable":
            branch = routes.get(row["route"])
            if issues or not branch or key not in branch["leads"]:
                call.update(state="uncertain", reason="review scope or application steps")
            else:
                call.update(state="current_call", reason="current recruitment only")
        if call["state"] == "uncertain":
            gaps.append(dict(reason="review_call", opportunity=key, detail=call["reason"]))
        calls[key] = dict(**call, openings=openings, process_order=order, eligibility="unassessed",
                          funding_adequacy="unknown")
    uncategorized = sorted(set(calls).difference(k for route in routes.values() for k in route["leads"]))
    for key in uncategorized:
        gaps.append(dict(reason="route_assignment", opportunity=key))
    # Preserve unclassified snippets and failed visits as evidence for later review.
    leads = {}
    for key, evidence in graph.items():
        if evidence["kind"] != "evidence":
            continue
        ref = evidence["observation"]
        visit = graph[ref]
        leads[key] = dict(observation=ref, subjects=evidence["subjects"], source=visit["source"],
                          published=visit["published"], captured=visit["captured"],
                          retrieved=visit["retrieved"], first_seen=visit["first_seen"])
        if ref not in checked and any(subject in inventory or subject in signals
                                      for subject in evidence["subjects"]):
            gaps.append(dict(reason="context_only", evidence=key, observation=ref))
    return dict(schema="aois-opportunities/1", scope=report["scope"], as_of=as_of, review=review,
                checks=rows, routes=routes, leads=leads, inventory=inventory, calls=calls, signals=signals,
                availability=availability, claims={k: v for k, v in graph.items() if v["kind"] == "claim"},
                queue=graph[report["run"]]["queue"], gaps=gaps, coverage="partial",
                qualification="procedure completed; source coverage remains incomplete.",
                requests=0, live_authorized=False, incremental_spend_usd=0)


def run(args):
    def read(path):
        return aois.load(dossiers.private_path(path, source=True))

    inputs = read(args.graph), read(args.ledger), read(args.map_review)
    result = audit(*inputs, read(args.review)) if args.review else prepare(*inputs)[0]
    if args.output.suffix.lower() != ".json":
        raise ValueError
    aois.create(dossiers.private_path(args.output), storage.encode(result))
    return dict(created=True, schema=result["schema"], revision=vocabulary.digest(result),
                coverage="partial", gaps=len(result["gaps"]), requests=0,
                live_authorized=False, incremental_spend_usd=0)
