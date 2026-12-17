"""One-university, offline query plans and replayable page budgets."""
from collections import defaultdict
from itertools import islice, zip_longest
import json
from pathlib import Path
import re

if __package__:
    from . import profiles, sources, storage, vocabulary as v
    from .aois import create, load
else:
    import profiles, sources, storage, vocabulary as v
    from aois import create, load


def require(ok):
    if not ok:
        raise ValueError("Invalid query plan, checkpoint or result.")


def unpack(scope, registry):
    terms = registry["route_terms"]
    if scope["schema"] == "aois-interests/1":
        return scope, terms
    v.fields(scope, "schema profile revision unit live_authorized preferences field_request "
                    "registry_sha256 route_terms_en")
    require(scope["schema"] == "aois-scope/1" and scope["unit"] == "one_university"
            and scope["live_authorized"] is False and scope["registry_sha256"] == v.digest(registry))
    storage.checked(scope["profile"])
    require(storage.valid_hash(scope["revision"]))
    v.fields(scope["preferences"], "as_of regions funding start_window")
    selected = scope["route_terms_en"]
    require(isinstance(selected, dict) and selected and selected.keys() <= terms.keys())
    require(all(selected[k] == terms[k] for k in selected))
    profiles.validate_preferences(dict(scope["preferences"], routes=list(selected),
                                       language_scores=None, coauthored=[]), {})
    return scope["field_request"], selected


def check_bindings(bindings, institution, paths):
    """Optional reviewed OpenAlex identifiers. Never guess an ID from a name."""
    v.fields(bindings, "institution affiliation topics")
    require(bindings["institution"] == institution and isinstance(bindings["topics"], dict))
    require(bindings["topics"].keys() <= paths.keys())

    def check(row, prefix):
        v.fields(row, "id reference")
        require(re.fullmatch(prefix + r"[1-9][0-9]*", row["id"]))
        v.text(row["reference"])

    if bindings["affiliation"] is not None:
        check(bindings["affiliation"], "I")
    for rows in bindings["topics"].values():
        require(isinstance(rows, list) and rows)
        for row in rows:
            check(row, "T")
        require(len({row["id"] for row in rows}) == len(rows))


def build(institution, scope, bindings=None, pack=None):
    v.text(institution)
    require(len(institution) <= 120 and len(institution.split()) <= 12)
    registry, country = sources.catalog()
    request, routes = unpack(scope, registry)
    v.items(request["languages"])
    languages = list(dict.fromkeys(request["languages"] + country["languages"]))
    field = v.technical() if pack is None else json.loads(json.dumps(pack, sort_keys=True))
    expansion = v.expand(field, dict(request, languages=languages))
    if bindings is None:
        bindings = dict(institution=institution, affiliation=None, topics={})
    check_bindings(bindings, institution, expansion["paths"])
    inputs = dict(institution=institution, scope=scope, bindings=bindings, pack=pack)
    pins = dict(registry=v.digest(registry), country=v.digest(country),
                field=expansion["pack_sha256"], inputs=v.digest(inputs))
    plan_id = v.digest(["aois-plan/1", pins])
    groups = defaultdict(list)

    def add(group, family, source, lang, phrase, reason, hold=None):
        v.text(phrase)
        if len(phrase) > 120 or len(phrase.split()) > 12:
            hold = "long_phrase"
        task = dict(family=family, source=source, language=lang,
                    query=None if hold else phrase, reason=reason, review=hold)
        if hold:
            task["review_value"] = phrase
        if source == "works":
            affiliation = bindings["affiliation"]
            task["institution_filter"] = affiliation["id"] if affiliation else None
        task["id"] = v.digest([plan_id, task])
        groups[group].append(task)

    # A source walk has no field, vacancy, funding or recency predicate.
    for sid, spec in country["sources"].items():
        family = spec["family"]
        channels = registry["families"][family]["channels"]
        for lang in country["languages"]:
            add("institution", "institution", sid, lang, institution, "whole_source")
            if "history" in channels:
                add("history", "history", sid, lang, institution, "all_periods")

    for q in expansion["queries"]:
        if q["status"] == "review":
            continue  # Retained with its original text and reasons in expansion.
        targets = ("units", "groups") if q["channel"] == "units" else (
            "works", "staff", "groups", "portal", "nva", "theses", "projects", "notices")
        for sid in targets:
            add(q["channel"], "text", sid, q["language"], q["text"], q["id"])

    for concept in sorted(expansion["paths"]):
        for topic in bindings["topics"].get(concept, [None]):
            # Only an evidenced topic ID can fill a topic filter.
            hold = None
            if not topic:
                hold = "resolve_topic"
            elif not bindings["affiliation"]:
                hold = "resolve_affiliation"
            add("topic", "topic", "works", "und", topic["id"] if topic else concept,
                concept, hold)

    for name in sorted(routes):
        route = country["routes"][name]
        for lang, words in sorted(route["terms"].items()):
            for phrase in words:
                for sid in route["sources"]:
                    historical = country["sources"][sid]["family"] == "archive"
                    add(name, "history" if historical else "route", sid, lang, phrase, name)

    # Interleave independent branches. A small preview never truncates the inventory.
    rows = [task for turn in zip_longest(*groups.values()) for task in turn if task]
    require(len({q["id"] for q in rows}) == len(rows))
    review = [t["id"] for t in rows if t["review"]]
    return dict(schema="aois-plan/1", id=plan_id, inputs=inputs, pins=pins,
                review_tasks=review, resolve_affiliation=bindings["affiliation"] is None,
                country=country["country"], source_map=country["sources"],
                families=registry["families"], gaps=country["gaps"],
                route_checks={k: country["routes"][k]["verify"] for k in routes},
                expansion=expansion, tasks=rows, live_authorized=False,
                requests=0, incremental_spend_usd=0, coverage="partial")


def replay(plan, batches):
    """Each recorded attempt consumes a slot, even a failed page. Preserve every result."""
    pending = {t["id"]: None for t in plan["tasks"] if not t["review"]}
    blocked, seen, dates = {}, defaultdict(set), {}
    used = limit = 0
    require(isinstance(batches, list) and batches)
    for batch in batches:
        v.fields(batch, "budget results retry")
        require(type(batch["budget"]) is int and batch["budget"] >= limit)
        v.items(batch["retry"])
        require(all(k in blocked for k in batch["retry"]))
        results = batch["results"]
        # Results must belong to the previous preview. Raising the ceiling only
        # makes additional work available in the NEXT preview.
        require(isinstance(results, list) and len(results) <= limit - used)
        offered = set()
        if results:
            offered = set(islice(pending, min(len(pending), limit - used)))
        for row in results:
            v.fields(row, "task cursor status next observed reference results gap")
            key = row["task"]
            require(key in offered and row["cursor"] == pending[key])
            offered.remove(key)
            sources.day(row["observed"])
            require(row["observed"] >= dates.get(key, ""))
            dates[key] = row["observed"]
            v.text(row["reference"])
            v.items(row["results"])
            status, cursor = row["status"], row["next"]
            require(status in ("done", "partial", "blocked", "empty"))
            if status in ("blocked", "empty"):
                v.text(row["gap"])
                require(not row["results"])
            else:
                require(row["gap"] is None and (status == "partial" or row["results"]))
            previous = pending.pop(key)
            if status == "partial":
                v.text(cursor)
                require(cursor not in seen[key])
                seen[key].add(cursor)
                pending[key] = cursor
            else:
                require(cursor is None)
                if status in ("blocked", "empty"):
                    blocked[key] = previous
            used += 1
        for key in batch["retry"]:
            pending[key] = blocked.pop(key)
        limit = batch["budget"]

    frontier = [dict(task=k, cursor=c) for k, c in pending.items()]
    return dict(batches=batches, used=used, budget=limit, blocked=blocked,
                frontier=frontier, preview=frontier[:limit - used],
                exhausted=used == limit and bool(frontier or blocked))


def start(institution, scope, budget, bindings=None, pack=None):
    plan = build(institution, scope, bindings, pack)
    plan["progress"] = replay(plan, [dict(budget=budget, results=[], retry=[])])
    return plan


def resume(saved, expected, budget=None, submission=None):
    if v.digest(saved) != expected:
        raise storage.RevisionConflict("Plan revision changed.")
    plan = build(**saved["inputs"])
    previous = saved["progress"]["batches"]
    plan["progress"] = replay(plan, previous)
    require(v.digest(plan) == expected)
    if submission is None:
        submission = dict(revision=expected, results=[], retry=[])
    v.fields(submission, "revision results retry")
    require(submission["revision"] == expected)
    batch = dict(budget=plan["progress"]["budget"] if budget is None else budget,
                 results=submission["results"], retry=submission["retry"])
    plan["progress"] = replay(plan, previous + [batch])
    return plan


def register(commands):
    parser = commands.add_parser("plan", help="Plan one university offline")
    parser.add_argument("--offline", action="store_true", required=True)
    ops = parser.add_subparsers(dest="step", required=True)
    first = ops.add_parser("start")
    first.add_argument("--country", choices=("no",), required=True)
    first.add_argument("--institution", required=True)
    first.add_argument("--budget", type=int, required=True)
    first.add_argument("--bindings", type=Path)
    first.add_argument("--pack", type=Path)
    more = ops.add_parser("resume")
    more.add_argument("--expected", required=True)
    more.add_argument("--budget", type=int)
    more.add_argument("--submission", type=Path)
    for op in (first, more):
        op.add_argument("input", type=Path)
        op.add_argument("output", type=Path)


def run(args):
    data = load(args.input)
    if args.step == "start":
        plan = start(args.institution, data, args.budget,
                     load(args.bindings) if args.bindings else None,
                     load(args.pack) if args.pack else None)
    else:
        plan = resume(data, args.expected, args.budget,
                      load(args.submission) if args.submission else None)
    create(args.output, json.dumps(plan, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    state = plan["progress"]
    return dict(revision=v.digest(plan), tasks=len(plan["tasks"]), preview=len(state["preview"]),
                pending=len(state["frontier"]), held=len(plan["review_tasks"]),
                blocked=len(state["blocked"]), used=state["used"], budget=state["budget"],
                coverage=plan["coverage"], requests=0)
