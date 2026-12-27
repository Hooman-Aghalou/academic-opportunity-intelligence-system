"""Offline researcher inventory over pinned I03 evidence and I12 map decisions."""
from collections import defaultdict
from pathlib import Path
import re
from unicodedata import normalize
from urllib.parse import urlsplit

if __package__:
    from . import aois, dossiers, institution_map, records, sources, storage, vocabulary
else:
    import aois, dossiers, institution_map, records, sources, storage, vocabulary


CHANNELS = {"directory": "directory", "lab": "lab", "cris": "cris", "repository": "thesis",
            "grant": "project", "news": "news", "archive": "archive", "structure": "structure"}
SCHOLARLY = ("institution", "topic", "text", "history")
UNIT_CHECKS = ("directory", "lab")
require = sources.require


def register(commands):
    parser = commands.add_parser("researchers", help="Prepare or reconcile a private researcher inventory")
    parser.add_argument("--offline", action="store_true", required=True)
    for name in ("graph", "ledger", "map_review", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--review", type=Path)


def prepare(data, ledger, mapping):
    report = institution_map.audit(data, ledger, mapping)
    graph = data["records"]
    shell = dict(schema="aois-researcher-review/1", run=report["run"], institution=report["institution"],
                 graph_sha256=report["graph_sha256"], ledger_sha256=report["ledger_sha256"],
                 map_sha256=report["review_sha256"], passes={}, units={}, authorships={}, gaps=[])
    for unit, row in report["units"].items():
        if row["decision"] != "outside":
            shell["units"][unit] = {channel: [] for channel in UNIT_CHECKS}
    for key, row in graph.items():
        if row["kind"] == "output":
            shell["authorships"][key] = {author: dict(decision="unknown", evidence=[])
                                          for author in row["authors"]}
    for check in report["checks"]:
        if check["family"] == "scholarly":
            for index in check["attempts"]:
                obs = ledger["observations"][index]
                if obs["pages"]:
                    shell["passes"][obs["reference"]] = dict(channel="unknown", query=None)
    return shell, report


def scope_term(value):
    return " ".join(normalize("NFKC", value).casefold().split())


def endpoint(instance):
    """Use the registered source and URL rather than a caller-chosen ledger alias."""
    url = urlsplit(instance["url"])
    port = url.port if url.port is not None else (443 if url.scheme == "https" else 80)
    return instance["source"], url.scheme, url.hostname, port, url.path or "/", url.query


def channels(ledger, report, passes, gaps):
    """Keep earlier and failed visits as leads. Only full latest checks can verify a role."""
    visits = {}
    known = defaultdict(set)
    scopes = defaultdict(dict)
    inspected = set()
    for check in report["checks"]:
        family = check["family"]
        for i in check["attempts"]:
            obs = ledger["observations"][i]
            if not obs["pages"]:
                continue
            ref = obs["reference"]
            if family == "scholarly":
                entry = passes[ref]
                sources.fields(entry, "channel query")
                channel = entry["channel"]
                require(channel in (*SCHOLARLY, "unknown"))
                if channel == "unknown":
                    require(entry["query"] is None)
                else:
                    sources.text(entry["query"])
                if channel == "institution":
                    require(not obs["filters"] and not obs["years"])
                if channel in ("topic", "text"):
                    require(entry["query"] in obs["filters"])
                if channel == "history":
                    require(obs["years"])
                if channel != "unknown":
                    # Language and the chosen label do not distinguish duplicate query scopes.
                    filters = frozenset(scope_term(f) for f in obs["filters"])
                    source = ledger["instances"][check["instance"]]
                    scope = (endpoint(source), filters, scope_term(obs["years"] or ""))
                    scopes[scope][ref] = check["instance"]
            else:
                channel = CHANNELS[family]
            visits[ref] = channel
            known[check["instance"], obs["language"]].add(channel)
            if check["latest"] != i or channel == "unknown":
                gaps.append(dict(reason="review_attempt", observation=ref, channel=channel))
                continue
            # A declared scholarly topic/text/period check is narrower by design.
            issues = set(check["issues"])
            if channel in ("topic", "text", "history"):
                issues.discard("filtered_scope")
            if family == "scholarly" and obs["years"]:
                gaps.append(dict(reason="limited_years", observation=ref, years=obs["years"]))
            if channel == "history":
                span = re.fullmatch(r"([0-9]{4})-([0-9]{4})", obs["years"])
                if (obs["filters"] or not span
                        or not (0 < int(span[1]) <= int(span[2]) < int(report["as_of"][:4]))):
                    issues.add("history_scope_unresolved")
            if not issues:
                inspected.add(ref)
            else:
                gaps.append(dict(reason="incomplete_pass", channel=channel, observation=ref,
                                 issues=sorted(issues), gap=obs["gap"], cursor=obs["cursor"]))
    for (instance, language), labels in known.items():
        if len(labels - {"unknown"}) > 1:
            gaps.append(dict(reason="mixed_pass_instance", instance=instance, language=language, channels=sorted(labels)))
            inspected.difference_update(obs["reference"] for obs in ledger["observations"]
                                        if obs["instance"] == instance and obs["language"] == language)
    for refs in scopes.values():
        labels = {visits[ref] for ref in refs}
        if len(labels) > 1:
            instances = sorted(set(refs.values()))
            gaps.append(dict(reason="overlapping_passes", instance=instances[0], instances=instances,
                             channels=sorted(labels),
                             observations=sorted(refs)))
            inspected.difference_update(refs)
    for channel in (*CHANNELS.values(), *SCHOLARLY):
        if not any(visits[ref] == channel for ref in inspected):
            gaps.append(dict(reason="missing_pass", channel=channel))
    return visits, inspected


def affiliation(graph, work, person, root, decision, visits, inspected, ambiguous):
    """Review only atomic author/work passages. Never spread a work-level match."""
    sources.fields(decision, "decision evidence")
    state, ids = decision["decision"], decision["evidence"]
    require(state in ("target", "elsewhere", "unknown", "disputed"))
    records.field(graph, "*evidence", ids)
    if state == "unknown":
        return state
    require(ids)
    if state == "disputed":
        require(all(e in graph[work]["evidence"] and person in graph[e]["subjects"] for e in ids))
        return state
    for key in ids:
        row = graph[key]
        subjects = set(row["subjects"])
        ref = row["observation"]
        if (key not in graph[work]["evidence"] or not {work, person} <= subjects
                or any(graph[k]["kind"] in {"person", "output"} for k in subjects - {work, person})
                or ref not in inspected or visits[ref] not in SCHOLARLY
                or graph[graph[ref]["source"]]["authority"] != "scholarly"
                or key in ambiguous):
            return "unknown"
        if state == "target" and root not in subjects:
            return "unknown"
        if state == "elsewhere" and root in subjects:
            return "unknown"
    return state


def ambiguous_slots(graph):
    """Compare explicit subjects on both pages, including evidence omitted from a work's list."""
    slots = defaultdict(set)
    citations = defaultdict(list)
    for key, row in graph.items():
        if row["kind"] != "evidence":
            continue
        subjects = row["subjects"]
        people = {s for s in subjects if graph[s]["kind"] == "person"}
        works = {s for s in subjects if graph[s]["kind"] == "output"}
        roles = {s for s in subjects if graph[s]["kind"] == "role"}
        if not people or not (works or roles):
            continue
        # A conflicting target assignment for the same author also needs review.
        institutions = frozenset(s for s in subjects if graph[s]["kind"] == "institution")
        for page, field, value in institution_map.passages(graph, [key]):
            if field == "locator":
                for work in works:
                    slot = (work, page, field, value)
                    slots[slot].update((person, institutions) for person in people)
                    citations[slot].append(key)
            if roles:
                slot = ("roster", page, field, value)
                slots[slot].add((frozenset(roles), frozenset(people)))
                citations[slot].append(key)
    return {key for slot, ids in citations.items() if len(slots[slot]) > 1 for key in ids}


def verified_placement(report, unit):
    """Require the I12 placement chain all the way to the confirmed boundary."""
    if not report["boundary_confirmed"]:
        return False
    unresolved = {g["unit"] for g in report["gaps"]
                  if g["reason"] in ("placement_unconfirmed", "disputed_fact") and "unit" in g}
    while unit != report["institution"]:
        screen = report["units"][unit]
        if unit in unresolved or screen["decision"] == "outside":
            return False
        unit = screen["parent"]
    return True


def official(graph, key, visits, inspected):
    ref = graph[key]["observation"]
    return (ref in inspected and visits[ref] in ("directory", "lab", "structure")
            and graph[graph[ref]["source"]]["authority"] == "issuer")


def appointments(graph, role_id, role, claims, visits, inspected, as_of, ambiguous):
    """A reviewed current-role claim needs the exact official role, holder, unit and date."""
    if role["end"] and role["end"] < as_of:
        return "former"
    if role["start"] and role["start"] > as_of:
        return "future"
    if any(c["status"] == "disputed" or (c["status"] == "verified"
            and c["predicate"] == "fact" and c["effective"] == as_of
            and c["value"] != "current role") for c in claims):
        return "disputed"
    for claim in claims:
        if (claim["status"] != "verified" or claim["predicate"] != "fact"
                or claim["value"] != "current role" or claim["verified"] != as_of
                or claim["effective"] != as_of):
            continue
        required = {role_id, role["person"], role["unit"]}
        for key in claim["supports"]:
            row = graph[key]
            if (key not in ambiguous and key in role["evidence"] and required <= set(row["subjects"])
                    and all(graph[k]["kind"] not in ("person", "role") for k in set(row["subjects"]) - required)
                    and graph[row["observation"]]["retrieved"] == as_of
                    and graph[row["observation"]]["captured"] in (None, as_of)
                    and official(graph, key, visits, inspected)):
                return "current"
    return "unknown"


def identities(graph, people, gaps):
    """Keep the original handles and decisions. Flag contradictory external mappings."""
    undone = {r["previous"] for r in graph.values() if r["kind"] == "identity" and r["action"] == "undo"}
    links = defaultdict(set)
    for key, row in graph.items():
        if row["kind"] != "identity":
            continue
        for person in (row["person"], row["other"]):
            if person:
                people[person]["identity"].append(key)
        if key in undone or row["action"] == "undo":
            continue
        if row["other"]:
            gaps.append(dict(reason="review_identity_pair", decision=key, action=row["action"]))
        elif row["action"] == "link":
            links[row["external_id"]].add(row["person"])
    for identifier, owners in links.items():
        if len(owners) > 1:
            gaps.append(dict(reason="identifier_collision", people=sorted(owners), external_id=identifier))


def yield_by_channel(people):
    seen = set()
    rows = []
    for channel in (*CHANNELS.values(), *SCHOLARLY, "unknown"):
        found = {key for key, row in people.items() if channel in row["channels"]}
        confirmed = sorted(k for k in found if channel in SCHOLARLY and any(
            edge["affiliation"] == "target" and set(edge["evidence"]).intersection(people[k]["channels"][channel])
            for edge in people[k]["works"].values()))
        rows.append(dict(channel=channel, leads=len(found), overlap=len(seen & found),
                         target_authors=confirmed,
                         additional=sorted(found - seen),
                         exclusive=sorted(k for k in found if len(people[k]["channels"]) == 1)))
        seen.update(found)
    return rows


def audit(data, ledger, mapping, review):
    shell, report = prepare(data, ledger, mapping)
    require(isinstance(review, dict) and review.keys() == shell.keys())
    sections = {"passes", "units", "authorships"}
    for key in sections:
        require(isinstance(review[key], dict) and review[key].keys() == shell[key].keys())
    for key in shell.keys() - sections - {"gaps"}:
        require(shell[key] == review[key])
    graph = data["records"]
    gaps = [dict(reason="map", detail=gap) for gap in report["gaps"]]
    require(isinstance(review["gaps"], list))
    for row in review["gaps"]:
        sources.fields(row, "reason next")
        sources.text(row["reason"])
        sources.text(row["next"])
        gaps.append(dict(reason="operator", detail=row))
    visits, inspected = channels(ledger, report, review["passes"], gaps)
    # Joint listings can contain several units. A structural read for any one
    # of them cannot also stand in for a separate people inspection.
    citations = {key for screen in mapping["units"].values()
                 for field in ("placement", "evidence", "traversal") for key in screen[field]}
    structural = set(institution_map.passages(graph, citations))
    for unit, checks in review["units"].items():
        sources.fields(checks, " ".join(UNIT_CHECKS))
        for channel, ids in checks.items():
            records.field(graph, "*evidence", ids)
            checked = ids and structural.isdisjoint(institution_map.passages(graph, ids)) and all(
                unit in graph[e]["subjects"] and visits.get(graph[e]["observation"]) == channel
                and official(graph, e, visits, inspected) for e in ids)
            if not checked:
                gaps.append(dict(reason="unit_people_check", unit=unit, channel=channel))

    people = {k: dict(name=row["name"], channels=defaultdict(list), roles={}, works={},
                      projects=[], grants=[], history=[], claims=[], availability=[], identity=[],
                      supervision="unknown", recruitment="unknown", fit="unassessed")
              for k, row in graph.items() if row["kind"] == "person"}
    claims = defaultdict(list)
    for key, row in graph.items():
        if row["kind"] == "claim":
            subject = row["subject"]
            claims[subject].append(row)
            if graph[subject]["kind"] == "role":
                people[graph[subject]["person"]]["claims"].append(key)
            if subject in people:
                people[subject]["claims"].append(key)
                if row["predicate"] == "availability":
                    people[subject]["availability"].append(key)
            if row["status"] == "disputed":
                gaps.append(dict(reason="disputed_claim", claim=key, subject=subject,
                                 supports=row["supports"], refutes=row["refutes"]))

    ambiguous = ambiguous_slots(graph)

    def lead(person, evidence):
        ref = graph[evidence]["observation"]
        channel = visits.get(ref, "unknown")
        people[person]["channels"][channel].append(evidence)
        if ref not in inspected:
            gaps.append(dict(reason="check_lead", person=person, evidence=evidence))

    for key, row in graph.items():
        kind = row["kind"]
        if kind == "evidence":
            for subject in row["subjects"]:
                if subject in people:
                    lead(subject, key)
        elif kind == "role":
            state = appointments(graph, key, row, claims[key], visits, inspected, report["as_of"], ambiguous)
            if state == "current" and not verified_placement(report, row["unit"]):
                state = "unknown"
            people[row["person"]]["roles"][key] = dict(unit=row["unit"], title=row["title"],
                start=row["start"], end=row["end"], status=state, evidence=row["evidence"])
        elif kind == "history" and row["subject"] in people:
            people[row["subject"]]["history"].append(key)
        elif kind == "project":
            for person in row["investigators"]:
                people[person]["projects"].append(key)
        elif kind == "grant":
            for person in graph[row["project"]]["investigators"]:
                people[person]["grants"].append(key)
        elif kind == "output":
            decisions = review["authorships"][key]
            require(isinstance(decisions, dict) and decisions.keys() == set(row["authors"]))
            for person, choice in decisions.items():
                state = affiliation(graph, key, person, report["institution"], choice,
                                    visits, inspected, ambiguous)
                if state == "target" and not report["boundary_confirmed"]:
                    state = "unknown"
                people[person]["works"][key] = dict(affiliation=state, published=row["published"],
                                                   evidence=choice["evidence"])
                if state in ("unknown", "disputed"):
                    gaps.append(dict(reason="author_affiliation", person=person, work=key))

    identities(graph, people, gaps)
    for person, row in people.items():
        row["target_works"] = sorted(work for work, edge in row["works"].items()
                                     if edge["affiliation"] == "target")
        unresolved = sorted(k for k, role in row["roles"].items() if role["status"] in ("unknown", "disputed"))
        if unresolved:
            gaps.append(dict(reason="role_review", person=person, roles=unresolved))
        if not row["channels"]:
            gaps.append(dict(reason="uncited_person", person=person))
        if not any(r["status"] == "current" for r in row["roles"].values()):
            gaps.append(dict(reason="verify_current_role", person=person))
    return dict(schema="aois-researchers/1", scope=report["scope"], as_of=report["as_of"],
                checked_observations=sorted(inspected), channels=visits, queue=graph[report["run"]]["queue"],
                review=review, map_coverage=report["coverage"], checks=report["checks"],
                inventory=people, count=len(people), yield_by_channel=yield_by_channel(people),
                gaps=gaps, coverage="partial", qualification="procedure completed; source coverage remains incomplete.",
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
