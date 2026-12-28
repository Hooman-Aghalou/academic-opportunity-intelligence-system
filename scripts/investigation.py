"""Bounded local proposals against a verified workspace and an immutable evidence bundle."""
import json
import os
from pathlib import Path

if __package__:
    from . import aois, cases, dossiers, institution_map, investigation_views, onboarding
    from . import opportunities, planner, profiles, records, research_audit, researchers, storage, vocabulary
else:
    import aois, cases, dossiers, institution_map, investigation_views, onboarding
    import opportunities, planner, profiles, records, research_audit, researchers, storage, vocabulary


STAGES = ("plan", "map", "researchers", "opportunities", "audit", "export")


def register(commands):
    parser = commands.add_parser("investigate", allow_abbrev=False,
                                 help="Run or resume a pinned private offline investigation")
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("root", type=Path)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument("--inspect", action="store_true")


def verify_inputs(bundle, resources):
    vocabulary.fields(bundle, "schema pins source_sha graph ledger mapping people routes plan")
    pins = bundle["pins"]
    vocabulary.fields(pins, "workspace profile profile_revision institution revision run store_profile epoch")
    cases.require(bundle["schema"] == "aois-investigation-input/1" and bundle["source_sha"]
                  and bundle["source_sha"] == resources["source_sha"]
                  and resources["versions"]["policy"] == "2.1" and type(pins["epoch"]) is int)
    graph = bundle["graph"]
    run, institution, profile, version = records.validate(graph)
    context = graph["records"][run]
    cases.require((institution, profile, version, context["workflow"]) ==
                  (pins["institution"], pins["profile"], pins["profile_revision"], "2.1"))
    cases.require(bundle["mapping"]["run"] == run and bundle["ledger"]["scope"] == run)
    for review in (bundle["mapping"], bundle["people"], bundle["routes"]):
        cases.require(review["graph_sha256"] == vocabulary.digest(graph)
                      and review["ledger_sha256"] == vocabulary.digest(bundle["ledger"]))
    # Check the whole I07 attempt history before publishing even the empty checkpoint.
    # A retry removes a block from the current queue, never from the dated record.
    for batch in bundle["plan"]["progress"]["batches"]:
        for attempt in batch["results"]:
            records.field(graph["records"], "day", attempt["observed"])
            cases.require(attempt["observed"] <= context["as_of"])
    scope = bundle["plan"]["inputs"]["scope"]
    if scope["schema"] == "aois-scope/1":
        cases.require(scope["profile"] == profile and scope["revision"] == version
                      and scope["preferences"]["as_of"] == context["as_of"])
    else:
        cases.require(scope["schema"] == "aois-interests/1" and scope["include_all"] is True)
    cases.require(graph["records"][institution]["country"] == bundle["ledger"]["country"]
                  == bundle["plan"]["country"])
    cases.require(bundle["plan"]["inputs"]["institution"] == graph["records"][institution]["name"])
    return context


def procedure(stage, bundle):
    data, ledger, mapping = bundle["graph"], bundle["ledger"], bundle["mapping"]
    if stage == "plan":
        saved = bundle["plan"]
        # Rebuild the I07 tasks and verify every recorded slot, including failed pages.
        plan = planner.build(**saved["inputs"])
        plan["progress"] = planner.replay(plan, saved["progress"]["batches"])
        cases.require(storage.encode(plan) == storage.encode(saved))
        return plan["progress"]
    if stage == "map":
        return institution_map.audit(data, ledger, mapping)
    if stage == "researchers":
        return researchers.audit(data, ledger, mapping, bundle["people"])
    if stage == "opportunities":
        return opportunities.audit(data, ledger, mapping, bundle["routes"])
    if stage == "audit":
        return research_audit.audit(data, ledger, mapping, bundle["people"], bundle["routes"])
    raise ValueError


def directory(parent, name, create):
    folder = storage.inside(parent, name)
    if create and not folder.exists():
        folder.mkdir(mode=0o700)
        storage.sync_dir(parent)
    onboarding.private(folder, directory=True)
    onboarding.check_git(folder)
    return folder


def immutable(path, content):
    """Retry an interrupted publication only when existing bytes match exactly."""
    if not os.path.lexists(path):
        aois.create(path, content)
    onboarding.private(path)
    cases.require(path.read_bytes() == content.encode())


def restore(folder, initial, expected, inspect):
    manifest = storage.inside(folder, "manifest.json")
    if not os.path.lexists(manifest):
        # One unpublished first file is recoverable. A missing head over later
        # revisions needs a verified backup, never an implicit restart.
        cases.require(expected == "new" and not inspect and len(list(folder.glob("*.json"))) <= 1)
        return "new", initial
    onboarding.private(manifest)
    raw = manifest.read_bytes()
    head = json.loads(raw)["revision"]
    cases.require(storage.valid_hash(head) and raw == storage.encode(dict(revision=head)).encode())
    if not inspect:
        cases.require(expected == head)
    revision = head
    latest = None
    ancestry = set()
    # The manifest is the only publication point. Never adopt an orphan by age.
    for depth in range(len(STAGES) + 1):
        cases.require(storage.valid_hash(revision))
        path = storage.inside(folder, revision + ".json")
        onboarding.private(path)
        raw = path.read_bytes()
        cases.require(storage.digest(raw) == revision)
        doc = json.loads(raw)
        cases.require(raw == storage.encode(doc).encode()
                      and doc.keys() == initial.keys()
                      and all(doc[k] == initial[k] for k in ("schema", "pins", "queue", "cursors"))
                      and doc["completed"] == list(STAGES[:len(doc["completed"])])
                      and doc["pending"] == list(STAGES[len(doc["completed"]):])
                      and set(doc["results"]) == set(doc["completed"]))
        if latest is None:
            latest = doc
        else:
            cases.require(len(doc["completed"]) + depth == len(latest["completed"])
                          and all(doc["results"][k] == latest["results"][k] for k in doc["completed"]))
        ancestry.add(revision)
        if doc["parent"] == "new":
            cases.require(doc == initial)
            cases.require(depth == len(latest["completed"]) and (not inspect or expected == "new"
                          or expected in ancestry))
            return head, latest
        revision = doc["parent"]
    raise ValueError


def save(folder, state):
    content = storage.encode(state)
    revision = storage.digest(content.encode())
    immutable(storage.inside(folder, revision + ".json"), content)
    storage.sync_dir(folder)
    storage.publish(folder, revision)
    return revision


def investigate(args, bundle, resources, folder, context):
    cursor = [dict(index=i, cursor=row["cursor"]) for i, row in enumerate(bundle["ledger"]["observations"])
              if row["cursor"]]
    state = dict(schema="aois-investigation-checkpoint/1",
                 pins=dict(case=bundle["pins"], resources=resources, input_sha256=args.sha256,
                           graph=vocabulary.digest(bundle["graph"]), workflow=context["workflow"]),
                 parent="new", queue=context["queue"], cursors=cursor, completed=[],
                 pending=list(STAGES), results={})
    revision, state = restore(folder, state, args.expected, args.inspect)
    used = len(state["completed"])
    cases.require(args.inspect or used <= args.budget)
    if revision == "new":
        # Publish the accepted zero-work boundary before any procedure is entered.
        revision = save(folder, state)
    if not args.inspect:
        for stage in STAGES[used:args.budget]:
            if stage == "export":
                result = investigation_views.publish(folder, state, bundle)
            else:
                result = procedure(stage, bundle)
            state["results"][stage] = result
            state["completed"].append(state["pending"].pop(0))
            state["parent"] = revision
            revision = save(folder, state)
    if not state["pending"]:
        investigation_views.verify(folder, state["results"]["export"])
    return dict(revision=revision, used=len(state["completed"]), pending=state["pending"],
                completed=state["completed"],
                interrupted=bool(state["pending"]), coverage="partial", requests=0,
                incremental_spend_usd=0, live_authorized=False)


def run(args):
    if __package__:
        from . import operations
    else:
        import operations
    if os.name != "posix":
        raise PermissionError
    vocabulary.require(0 <= args.budget <= len(STAGES) and (not args.inspect or args.budget == 0))
    vocabulary.require(args.expected == "new" or storage.valid_hash(args.expected))
    root = onboarding.location(args.root)
    raw = dossiers.private_path(args.bundle, source=True).read_bytes()
    cases.require(storage.digest(raw) == args.sha256)
    bundle = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=aois.unique_fields,
                        parse_constant=aois.invalid_number)
    resources = operations.resources(None)
    assets = ("panel/investigation.html", "scripts/investigation.py", "scripts/investigation_views.py",
              "scripts/institution_map.py", "scripts/researchers.py", "scripts/opportunities.py",
              "scripts/research_audit.py", "scripts/planner.py")
    resources["sha256"].update({name: storage.digest((aois.ROOT / name).read_bytes()) for name in assets})
    context = verify_inputs(bundle, resources)
    pins = bundle["pins"]
    with onboarding.verified(root, pins["workspace"], pins["profile_revision"]) as (user, approvals):
        cases.require(user["profile"] == pins["profile"])
        identity = {k: pins[k] for k in ("workspace", "institution", "profile", "profile_revision")}
        onboarding.check_git(root / "storage")
        store = storage.Store(root / "storage")
        row, proposal, _ = cases.read_case(store, identity, approvals)
        cases.require(row["writable"] and row["saved_profile_revision"] == pins["profile_revision"]
                      and proposal["pins"] == pins
                      and proposal["name"] == bundle["graph"]["records"][pins["institution"]]["name"])
        scope = bundle["plan"]["inputs"]["scope"]
        if scope["schema"] == "aois-scope/1" or any(
                seed["origin"] == "background" for seed in scope["seeds"]):
            profile = profiles.read(storage.Store(root / "profiles"), pins["profile"], pins["profile_revision"])
            mode = "scope" if scope["schema"] == "aois-scope/1" else "seeds"
            approved = profiles.project(profile, pins["profile_revision"], mode)
            cases.require(storage.encode(scope) == storage.encode(approved))
        # Recheck the manifest under the writer lock after the history walk.
        key = pins["institution"]
        case = store.folder(key)
        with storage.writer(case):
            revision, transfer = store.manifest(key)
            cases.require(revision == pins["revision"] and
                          (len(transfer["chain"]) if transfer else 0) == pins["epoch"]
                          and (not transfer or transfer["owner"] == pins["workspace"]))
            create = not args.inspect and args.expected == "new"
            base = directory(case, "investigations", create)
            folder = directory(base, args.sha256, create)
            return investigate(args, bundle, resources, folder, context)
