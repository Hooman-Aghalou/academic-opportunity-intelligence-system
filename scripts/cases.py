"""Local university cases. The accepted I02 manifests are the only index authority."""
from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile

if __package__:
    from . import aois, onboarding, profiles, storage
else:
    import aois, onboarding, profiles, storage


def register(commands):
    parser = commands.add_parser("case", help="Private local university cases")
    steps = parser.add_subparsers(dest="step", required=True)
    for step in ("list", "portfolio", "create", "resume", "save"):
        op = steps.add_parser(step, allow_abbrev=False)
        op.add_argument("root", type=Path)
        op.add_argument("workspace")
        op.add_argument("profile")
        op.add_argument("profile_revision")
        if step == "portfolio":
            op.add_argument("output", type=Path)
            continue
        if step == "list":
            op.add_argument("--output", type=Path)
            continue
        op.add_argument("institution")
        if step == "create":
            op.add_argument("--name-file", required=True, type=Path)
        else:
            op.add_argument("revision")
            op.add_argument("epoch", type=int)
            op.add_argument("file", type=Path)


def require(ok):
    if not ok:
        raise storage.RevisionConflict("Verify the case, profile, authority and accepted revisions.")


def write(path, data):
    aois.create(onboarding.location(path), storage.encode(data))


def validate(state, identity, approvals, previous):
    profiles.shape(state, "schema workspace profile profile_revision institution name "
                          "findings queue cursors assessments")
    require(state["schema"] == storage.CASE_SCHEMA)
    require(all(state[k] == identity[k] for k in ("workspace", "profile", "institution")))
    version = state["profile_revision"]
    require(version in approvals)
    profiles.text(state["name"])
    queue = state["queue"]
    profiles.strings(queue)
    profiles.require(len(queue) == len(set(queue)))
    cursors = state["cursors"]
    profiles.require(isinstance(cursors, dict) and cursors.keys() <= set(queue))
    for cursor in cursors.values():
        profiles.text(cursor)
    findings = state["findings"]
    profiles.require(isinstance(findings, dict))
    for key, value in findings.items():
        profiles.text(key)
        profiles.text(value)
    assessments = state["assessments"]
    profiles.require(isinstance(assessments, dict))
    if previous:
        require(state["name"] == previous["name"])
        require(previous["findings"].items() <= findings.items())
        require(previous["assessments"].keys() <= assessments.keys())
    profiles.require(assessments.keys() <= findings.keys())
    for key, item in assessments.items():
        profiles.shape(item, "text facts profile_revision")
        profiles.text(item["text"])
        facts = item["facts"]
        profiles.strings(facts)
        basis = item["profile_revision"]
        if not previous or item != previous["assessments"].get(key):
            require(basis == version)
        profiles.require(facts and len(facts) == len(set(facts)) and set(facts) <= approvals[basis])


def read_case(store, identity, approvals, *, listing=False):
    key = identity["institution"]
    folder = store.folder(key)
    onboarding.private(folder, directory=True)
    onboarding.check_git(folder)
    # A failed legacy store new/save may reserve a directory and lock
    # without publishing any data. Never skip a manifest-less snapshot.
    if listing and not any(folder.iterdir()):
        return None
    onboarding.private(folder / "writer.lock")
    with storage.writer(folder):
        if listing and list(folder.iterdir()) == [folder / "writer.lock"]:
            return None
        onboarding.private(folder / "manifest.json")
        revision, transfer = store.manifest(key)
        expected = {"revision": revision}
        if transfer:
            expected["transfer"] = transfer
        require(aois.load(folder / "manifest.json") == expected)
        current = revision
        chain = {}
        # Unpublished files, including interrupted saves, have no authority.
        while current != "new":
            require(current not in chain)
            onboarding.private(folder / (current + ".json"))
            doc = store.read(key, current)
            chain[current] = doc
            current = doc["parent"]
        head = chain[revision]
        # A workspace may also hold unbound I02/I03 checkpoints. Never
        # infer their applicant from opaque store IDs or adopt a mixed chain.
        if listing and all(doc["state"].get("schema") != storage.CASE_SCHEMA for doc in chain.values()):
            return None
        previous = None
        history = []
        for digest, doc in reversed(chain.items()):
            require(doc["profile"] == head["profile"] and doc["run"] == head["run"])
            state = doc["state"]
            validate(state, identity, approvals, previous)
            history.append(dict(revision=digest, saved_utc=doc["saved_utc"],
                                profile_revision=state["profile_revision"]))
            previous = state
        pins = dict(identity, revision=revision, run=head["run"], store_profile=head["profile"],
                    epoch=len(transfer["chain"]) if transfer else 0)
        writable = not transfer or transfer["owner"] == identity["workspace"]
        stale = sorted(k for k, v in state["assessments"].items()
                       if v["profile_revision"] != identity["profile_revision"])
        summary = dict(pins, writable=writable, saved_profile_revision=state["profile_revision"],
                       findings=len(state["findings"]), pending=len(state["queue"]),
                       assessments=len(state["assessments"]), stale=len(stale), revisions=len(history))
        proposal = dict(pins=pins, name=state["name"], history=history, stale=stale,
                        queue=state["queue"], cursors=state["cursors"], findings=state["findings"],
                        assessments=state["assessments"], updates={})
        return summary, proposal, state


def create(store, identity, path):
    onboarding.private(onboarding.location(path))
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    profiles.require(len(lines) == 1)
    name = lines[0].strip()
    profiles.text(name)
    key = identity["institution"]
    target = store.folder(key)
    require(not os.path.lexists(target))
    state = dict(identity, schema=storage.CASE_SCHEMA, name=name, findings={}, queue=[],
                 cursors={}, assessments={})
    # Publish the entire first checkpoint at once. On interruption keep staging
    # outside the case enumeration, never promote it based on timestamps.
    stage = Path(tempfile.mkdtemp(dir=store.root.parent, prefix=".case-stage-"))
    staging = storage.Store(stage)
    staging._save(key, "new", state, case_epoch=0)
    require(not os.path.lexists(target))
    staging.folder(key).rename(target)
    storage.sync_dir(store.root)
    stage.rmdir()


def save(store, proposal, previous, path, approvals):
    onboarding.private(onboarding.location(path))
    incoming = aois.load(path)
    profiles.shape(incoming, "pins name history stale queue cursors findings assessments updates")
    for field in ("pins", "name", "history", "stale", "assessments"):
        require(storage.encode(incoming[field]) == storage.encode(proposal[field]))
    pins = proposal["pins"]
    version = pins["profile_revision"]
    assessments = previous["assessments"].copy()
    profiles.require(isinstance(incoming["updates"], dict))
    for key, item in incoming["updates"].items():
        profiles.shape(item, "text facts")
        assessments[key] = dict(item, profile_revision=version)
    state = dict(previous, profile_revision=version, assessments=assessments,
                 queue=incoming["queue"], cursors=incoming["cursors"], findings=incoming["findings"])
    validate(state, pins, approvals, previous)
    store._save(pins["institution"], pins["revision"], state, case_epoch=pins["epoch"])


def run(args):
    if os.name != "posix":
        raise PermissionError
    root = onboarding.location(args.root)
    with onboarding.verified(root, args.workspace, args.profile_revision) as (user, approvals):
        require(user["profile"] == args.profile)
        identity = dict(workspace=args.workspace, profile=args.profile,
                        profile_revision=args.profile_revision)
        onboarding.check_git(root / "storage")
        store = storage.Store(root / "storage")
        if args.step in ("list", "portfolio"):
            universities = []
            rows = []
            names = {}
            for folder in sorted(store.root.iterdir()):
                if folder.name == ".aois-endpoint":
                    continue
                key = storage.checked(folder.name)
                verified = read_case(store, dict(identity, institution=key), approvals, listing=True)
                if verified is None:
                    continue
                row, proposal, state = verified
                if args.step == "portfolio":
                    stale = set(proposal["stale"])
                    universities.append(dict(
                        institution=key, name=state["name"], revision=row["revision"],
                        revisions=row["revisions"], savedProfileRevision=row["saved_profile_revision"],
                        writable=row["writable"], queue=state["queue"],
                        findings=[dict(id=k, text=v, stale=k in stale)
                                  for k, v in state["findings"].items()]))
                    continue
                rows.append(row)
                names[key] = state["name"]
            if args.step == "portfolio":
                snapshot = dict(schema=aois.PORTFOLIO, profileRevision=args.profile_revision,
                                universities=universities)
                snapshot["revision"] = storage.digest(storage.encode(snapshot).encode())
                snapshot["asOf"] = datetime.now(timezone.utc).date().isoformat()
                aois.validate_portfolio(snapshot)
                if args.output.suffix.lower() != ".json":
                    raise ValueError
                write(args.output, snapshot)
                return dict(created=True, schema=aois.PORTFOLIO, revision=snapshot["revision"],
                            universities=len(universities))
            result = dict(identity, cases=rows)
            if args.output:
                write(args.output, dict(result, names=names))
            return result
        identity["institution"] = storage.checked(args.institution)
        if args.step == "create":
            create(store, identity, args.name_file)
        row, proposal, previous = read_case(store, identity, approvals)
        if args.step != "create":
            require(row["revision"] == args.revision and row["epoch"] == args.epoch)
            if args.step == "resume":
                write(args.file, proposal)
            else:
                require(row["writable"])
                save(store, proposal, previous, args.file, approvals)
                row, _, _ = read_case(store, identity, approvals)
        return row
