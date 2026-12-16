"""Portable, explicit ownership transfer. Transport is through private files."""
import base64
import json
import os
from pathlib import Path
import re
import secrets
import uuid

if __package__:
    from . import records, storage as st
    from .aois import DEFAULTS, create, external, unique_fields
else:
    import records
    import storage as st
    from aois import DEFAULTS, create, external, unique_fields

FORMAT = "aois-handoff/1"
BUNDLE_KEYS = {"schema", "plan", "workflow", "institution", "revision", "history",
               "previous", "sender", "recipient", "epoch", "session", "files", "commitment", "metadata"}


def require(ok, message="Invalid handoff. Check the original files and digests."):
    if not ok:
        raise st.StorageError(message)


def checksum(obj):
    return st.digest(st.encode(obj).encode())


def check_transfer(t):
    require(isinstance(t, dict) and set(t) == {"owner", "chain", "files", "metadata"})
    st.checked(t["owner"])
    require(isinstance(t["chain"], list) and t["chain"] and all(map(st.valid_hash, t["chain"])))
    require(isinstance(t["metadata"], dict))
    require(isinstance(t["files"], list) and all(map(st.valid_hash, t["files"])))


def read_file(path, expected):
    raw = external(path).read_bytes()
    require(st.valid_hash(expected) and st.digest(raw) == expected, "File checksum mismatch.")
    obj = json.loads(raw, object_pairs_hook=unique_fields)
    require(isinstance(obj, dict) and st.encode(obj).encode() == raw)
    return obj


def destination(store, path):
    path = external(path, output=True)
    require(store.root not in path.parents and store.root != path, "Choose a destination outside the store.")
    if path.exists():
        raise FileExistsError
    return path


def write_file(store, path, value):
    path = destination(store, path)
    create(path, st.encode(value))
    read_file(path, checksum(value))
    return checksum(value)


def attachment(path):
    path = external(path)
    require(path.suffix.lower() in {".html", ".csv", ".json"})
    require(path.name.lower() != DEFAULTS["private_config"] and not path.name.startswith("."),
            "Only attach reviewed investigation exports.")
    require(re.fullmatch(r"[\w .-]{1,180}", path.name))
    return {"name": path.name, "bytes": base64.b64encode(path.read_bytes()).decode("ascii")}


def file_bytes(item):
    require(isinstance(item, dict) and set(item) == {"name", "bytes"})
    require(isinstance(item["name"], str) and re.fullmatch(
        r"[\w .-]{1,180}\.(?:html|csv|json)", item["name"], re.I))
    return base64.b64decode(item["bytes"], validate=True)


def context(doc):
    run, institution, profile, version = records.validate(doc["state"])
    return (doc["profile"], doc["run"], run, institution, profile, version,
            doc["state"]["records"][run]["workflow"])


def validate(bundle):
    require(set(bundle) == BUNDLE_KEYS and bundle["schema"] == FORMAT
            and bundle["plan"] == DEFAULTS["plan"], "Incompatible handoff format or plan.")
    for name in ("sender", "recipient", "session", "institution"):
        st.checked(bundle[name])
    require(bundle["sender"] != bundle["recipient"], "Choose another endpoint.")
    require(st.valid_hash(bundle["commitment"]))
    metadata = bundle["metadata"]
    require(isinstance(metadata, dict) and set(metadata) == {
        "field_version", "country_version", "policy_version", "budget", "health"})
    for key in ("field_version", "country_version", "policy_version"):
        require(metadata[key] is None or isinstance(metadata[key], str))
    for key in ("budget", "health"):
        require(metadata[key] is None or isinstance(metadata[key], dict))
    require(metadata["policy_version"] == DEFAULTS["plan"], "Policy version mismatch.")
    prev = bundle["previous"]
    require(isinstance(prev, list) and all(map(st.valid_hash, prev))
            and len(set(prev)) == len(prev) and type(bundle["epoch"]) is int
            and bundle["epoch"] == len(prev) + 1)
    history = bundle["history"]
    require(isinstance(history, dict) and history and st.valid_hash(bundle["revision"]))
    current = bundle["revision"]
    identity = None
    seen = set()
    while current != "new":
        require(current in history and current not in seen, "Incomplete checkpoint chain.")
        seen.add(current)
        doc = st.decode(st.encode(history[current]).encode(), bundle["institution"], current)
        if identity is None:
            identity = context(doc)
            require(identity[-1] == bundle["workflow"] == DEFAULTS["plan"],
                    "Incompatible research workflow.")
        require(context(doc) == identity, "Case, profile or workflow mismatch.")
        current = doc["parent"]
    require(len(seen) == len(history))
    require(isinstance(bundle["files"], dict))
    for key, item in bundle["files"].items():
        require(key == checksum(item))
        file_bytes(item)


def prepare(store, key, expected, recipient, path, files=(), metadata=None):
    path = destination(store, path)  # Check before creating a release nonce.
    folder = store.folder(key)
    with st.writer(folder):
        head, transfer = store.manifest(key)
        sender = store.endpoint()
        require(head == expected and (not transfer or transfer["owner"] == sender),
                "Stale or frozen source.")
        history = {}
        current = head
        while current != "new":
            require(current not in history)
            history[current] = store.read(key, current)
            current = history[current]["parent"]
        previous = transfer["chain"] if transfer else []
        extras = {}
        for sha in transfer["files"] if transfer else []:
            extras[sha] = read_file(st.inside(folder, sha + ".artifact"), sha)
        for file in files:
            item = attachment(file)
            extras[checksum(item)] = item
        require(head != "new", "Missing case.")
        if metadata is None:
            metadata = transfer["metadata"] if transfer else {
                "policy_version": DEFAULTS["plan"], "field_version": None,
                "country_version": None, "budget": None, "health": None}
        nonce = secrets.token_hex(32)
        bundle = {"schema": FORMAT, "commitment": checksum(nonce), "metadata": metadata,
                  "plan": DEFAULTS["plan"], "institution": key,
                  "workflow": context(history[head])[-1], "history": history, "revision": head,
                  "sender": sender, "recipient": recipient, "epoch": len(previous) + 1,
                  "previous": previous, "session": uuid.uuid4().hex, "files": extras}
        validate(bundle)
        create(st.inside(folder, checksum(bundle) + ".release"), st.encode(nonce))
        st.sync_dir(folder)
        return write_file(store, path, bundle)


def verified(path, sha):
    bundle = read_file(path, sha)
    validate(bundle)
    return bundle


def transfer_for(bundle):
    return {"owner": bundle["recipient"], "chain": bundle["previous"] + [checksum(bundle)],
            "files": sorted(bundle["files"]), "metadata": bundle["metadata"]}


def keep(folder, name, obj):
    path = st.inside(folder, name)
    if not path.exists():
        create(path, st.encode(obj))
    read_file(path, checksum(obj))


def release(store, path, sha, receipt):
    """Run on the source using a verified readback. A retry recreates lost proof."""
    receipt = destination(store, receipt)  # Check before freezing. Publication is still exclusive.
    b = verified(path, sha)
    require(b["sender"] == store.endpoint(), "Wrong source.")
    key = b["institution"]
    folder = store.folder(key)
    target = transfer_for(b)
    nonce = json.loads(st.inside(folder, sha + ".release").read_bytes())
    require(checksum(nonce) == b["commitment"])
    proof = {"schema": "aois-release/1", "bundle": sha, "epoch": b["epoch"], "nonce": nonce}
    with st.writer(folder):
        head, old = store.manifest(key)
        require(head == b["revision"], "The source changed. Prepare another bundle.")
        if old != target:
            require((old["chain"] if old else []) == b["previous"]
                    and (not old or old["owner"] == b["sender"]), "Stale transfer.")
            for digest, item in b["files"].items():
                keep(folder, digest + ".artifact", item)
            st.sync_dir(folder)
            st.publish(folder, head, target)
        require(store.manifest(key) == (head, target))
        return write_file(store, receipt, proof)


def accept(store, path, sha, receipt, proof_sha, expected):
    b = verified(path, sha)
    proof = read_file(receipt, proof_sha)
    require(checksum(proof.get("nonce")) == b["commitment"] and proof == {
        "schema": "aois-release/1", "bundle": sha, "epoch": b["epoch"], "nonce": proof["nonce"]})
    require(b["recipient"] == store.endpoint(), "Wrong destination.")
    key = b["institution"]
    folder = store.folder(key)
    folder.mkdir(mode=0o700, exist_ok=True)
    st.sync_dir(store.root)
    target = transfer_for(b)
    with st.writer(folder):
        if st.inside(folder, "manifest.json").exists():
            head, old = store.manifest(key)
            if old == target and head == b["revision"]:
                return head
            require(old and old["owner"] != b["recipient"] and head == expected
                    and head in b["history"] and len(old["chain"]) < b["epoch"]
                    and b["previous"][:len(old["chain"])] == old["chain"],
                    "Stale transfer or competing writer.")
            require(set(old["files"]).issubset(b["files"]), "Missing prior attachments.")
        else:
            require(expected == "new", "Unexpected empty destination.")
            # A failed first import may have left verified but unpublished files.
            require(all(p.stem in b["history"] for p in folder.glob("*.json")),
                    "Unrelated local checkpoints.")
        for digest, doc in b["history"].items():
            keep(folder, digest + ".json", doc)
        for digest, item in b["files"].items():
            keep(folder, digest + ".artifact", item)
        st.sync_dir(folder)
        st.publish(folder, b["revision"], target)
        return store.head(key)


def register(commands):
    parser = commands.add_parser("handoff", help="Manual, verified private file transfer")
    parser.add_argument("--root", type=Path, default=os.environ.get(
        "AOIS_PRIVATE_ROOT", str(Path.home() / "AOIS-private" / "storage")))
    actions = parser.add_subparsers(dest="step", required=True)
    actions.add_parser("endpoint")
    actions.add_parser("status").add_argument("key")
    for step in ("prepare", "verify", "release", "accept", "extract"):
        op = actions.add_parser(step)
        op.add_argument("bundle", type=Path)
        if step == "prepare":
            op.add_argument("--metadata", type=Path)
            op.add_argument("--key", required=True)
            op.add_argument("--to", required=True)
            op.add_argument("--attach", type=Path, action="append", default=[])
        else:
            op.add_argument("--sha256", required=True)
        if step in ("prepare", "accept"):
            op.add_argument("--expected", required=True)
        if step in ("release", "accept"):
            op.add_argument("--receipt", type=Path, required=True)
        if step == "accept":
            op.add_argument("--receipt-sha", required=True)
        if step == "extract":
            op.add_argument("--output", type=Path, required=True)


def extract(bundle, output):
    # Never use an embedded path as a filename.
    folder = external(output, output=True)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    doc = bundle["history"][bundle["revision"]]
    create(folder / "state.json", st.encode(doc["state"]))
    for sha, item in bundle["files"].items():
        with (folder / (sha + Path(item["name"]).suffix.lower())).open("xb") as stream:
            stream.write(file_bytes(item))


def run(args):
    if args.step in {"verify", "extract"}:
        b = verified(args.bundle, args.sha256)
        if args.step == "extract":
            extract(b, args.output)
        return dict(recipient=b["recipient"], epoch=b["epoch"], revision=b["revision"],
                    checkpoints=len(b["history"]), files=len(b["files"]))
    store = st.Store(args.root)
    if args.step == "endpoint":
        return dict(endpoint=store.endpoint())
    if args.step == "status":
        head, info = store.manifest(args.key)
        owner = info["owner"] if info else store.endpoint()
        mode = "active" if owner == store.endpoint() else "frozen"
        return dict(mode=mode, owner=owner, epoch=len(info["chain"]) if info else 0, revision=head)
    if args.step == "prepare":
        return dict(bundle_sha256=prepare(store, args.key, args.expected, args.to, args.bundle,
                                          args.attach, st.load(args.metadata) if args.metadata else None))
    if args.step == "release":
        return dict(receipt_sha256=release(store, args.bundle, args.sha256, args.receipt))
    return dict(revision=accept(store, args.bundle, args.sha256, args.receipt,
                                args.receipt_sha, args.expected))
