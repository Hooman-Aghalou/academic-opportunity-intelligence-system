"""Private, local AOIS checkpoint store. No network or distributed locks."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import uuid

if __package__:
    from . import records
    from .aois import create, external, load
else:
    import records
    from aois import create, external, load


CASE_SCHEMA = "aois-case/1"


class StorageError(ValueError):
    """Only fixed, non-sensitive messages may be displayed."""


class RevisionConflict(StorageError):
    """The caller must reconcile with the current writer and revision."""


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def checked(name):
    if not isinstance(name, str) or not re.fullmatch("[0-9a-f]{32}", name):
        raise StorageError("Use a full generated ID.")
    return name


def inside(folder, name):
    path = folder / name
    if path.is_symlink() or external(path) != path:
        raise StorageError("Unexpected link in private storage.")
    return path


def sync_dir(path):
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


@contextmanager
def writer(folder):
    # The OS releases this lock on process exit. Never unlink the lock file.
    path = inside(folder, "writer.lock")
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "r+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise StorageError("Writer lock unavailable. Retry after the writer exits.") from exc
        yield


def publish(folder, revision, transfer=None):
    target = inside(folder, "manifest.json")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
        temp = Path(stream.name)
        try:
            data = {"revision": revision}
            if transfer is not None:
                data["transfer"] = transfer
            stream.write(encode(data).encode())
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, target)
        sync_dir(folder)
    finally:
        temp.unlink(missing_ok=True)


def decode(raw, key, revision):
    if not valid_hash(revision) or digest(raw) != revision:
        raise StorageError("Checkpoint checksum mismatch.")
    doc = json.loads(raw)
    if (not isinstance(doc, dict) or doc.get("schema") != "aois-checkpoint/1"
            or doc.get("institution") != key or not isinstance(doc.get("state"), dict)
            or not isinstance(doc.get("saved_utc"), str)
            or not (doc.get("parent") == "new" or valid_hash(doc.get("parent")))
            or not (doc.get("restored_from") is None or valid_hash(doc["restored_from"]))
            or encode(doc).encode() != raw):
        raise StorageError("Invalid checkpoint or wrong institution.")
    for name in ("run", "profile", "save_id"):
        checked(doc.get(name))
    records.check_transition(doc["state"], None)
    return doc


class Store:
    def __init__(self, root):
        self.root = external(root)
        if self.root.parent == self.root or (self.root / ".git").exists():
            raise StorageError("Select an external private root.")
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        if os.name == "posix" and self.root.stat().st_mode & 0o077:
            raise StorageError("Use an owner-only private directory.")

    def endpoint(self):
        path = inside(self.root, ".aois-endpoint")
        if not path.exists():
            try:
                create(path, uuid.uuid4().hex)
                sync_dir(self.root)
            except FileExistsError:
                pass
        return checked(path.read_text(encoding="ascii"))

    def folder(self, key):
        return inside(self.root, checked(key))

    def manifest(self, key):
        manifest = inside(self.folder(key), "manifest.json")
        if not manifest.exists():
            if any(manifest.parent.glob("*.json")):
                raise StorageError("Missing manifest. Recover to an empty private root.")
            return "new", None
        data = load(manifest)
        if not isinstance(data, dict) or not valid_hash(data.get("revision")):
            raise StorageError("Invalid manifest. Recover to an empty private root.")
        transfer = data.get("transfer")
        if "transfer" in data:
            if __package__:
                from .handoff import check_transfer
            else:
                from handoff import check_transfer
            check_transfer(transfer)
        return data["revision"], transfer

    def head(self, key):
        return self.manifest(key)[0]

    def read(self, key, revision=None):
        revision = self.head(key) if revision is None else revision
        if not valid_hash(revision):
            raise StorageError("No readable revision selected.")
        path = inside(self.folder(key), revision + ".json")
        return decode(path.read_bytes(), key, revision)

    def save(self, key, expected, state, *, recovered=None, restored_from=None):
        return self._save(key, expected, state, recovered=recovered, restored_from=restored_from)

    def _save(self, key, expected, state, *, recovered=None, restored_from=None, case_epoch=None):
        # Reject imports before creating a directory that could pollute the index.
        if not isinstance(state, dict):
            raise StorageError("Checkpoint input must be a JSON object.")
        managed = state.get("schema") == CASE_SCHEMA
        if managed != (case_epoch is not None):
            raise RevisionConflict("Use the workspace case operation.")
        folder = self.folder(key)
        folder.mkdir(mode=0o700, exist_ok=True)
        sync_dir(self.root)
        with writer(folder):
            current, transfer = self.manifest(key)
            if transfer and transfer["owner"] != self.endpoint():
                raise RevisionConflict("Frozen after handoff. Accept a verified return first.")
            if current != expected:
                raise RevisionConflict("Stale revision. Read the current manifest before retrying.")
            previous = None if expected == "new" else self.read(key, expected)
            if recovered and previous and recovered["profile"] != previous["profile"]:
                raise StorageError("Backup belongs to another profile.")
            base = recovered or previous
            if previous and managed != (previous["state"].get("schema") == CASE_SCHEMA):
                raise RevisionConflict("Cannot change case format.")
            if managed and case_epoch != (len(transfer["chain"]) if transfer else 0):
                raise RevisionConflict("Reopen with current authority.")
            records.check_transition(state, previous["state"] if previous else None,
                                     restoring=recovered is not None)
            doc = {
                "schema": "aois-checkpoint/1", "institution": key,
                "run": base["run"] if base else uuid.uuid4().hex,
                "profile": base["profile"] if base else uuid.uuid4().hex,
                "save_id": uuid.uuid4().hex, "parent": expected,
                "saved_utc": datetime.now(timezone.utc).isoformat(),
                "restored_from": restored_from, "state": state,
            }
            content = encode(doc)
            revision = digest(content.encode())
            create(inside(folder, revision + ".json"), content)
            sync_dir(folder)
            self.read(key, revision)
            publish(folder, revision, transfer)
            return revision

    def backup(self, key, revision, destination):
        destination = external(destination, output=True)
        if self.root == destination or self.root in destination.parents:
            raise StorageError("Keep backups outside the store.")
        doc = self.read(key, revision)
        create(destination, encode(doc))
        decode(destination.read_bytes(), key, revision)

    def restore(self, key, expected, revision, source):
        doc = decode(external(source).read_bytes(), key, revision)
        return self.save(key, expected, doc["state"], recovered=doc, restored_from=revision)


def register(commands):
    parser = commands.add_parser("store", help="Private local checkpoint operations")
    parser.add_argument("--root", type=Path, default=os.environ.get(
        "AOIS_PRIVATE_ROOT", str(Path.home() / "AOIS-private" / "storage")))
    actions = parser.add_subparsers(dest="operation", required=True)
    actions.add_parser("init")
    for action in ("new", "save", "status", "export", "backup", "restore"):
        op = actions.add_parser(action)
        if action != "new":
            op.add_argument("institution")
        if action in ("save", "restore"):
            op.add_argument("--expected", required=True)
        if action in ("backup", "restore"):
            op.add_argument("--revision", required=True)
        if action != "status":
            op.add_argument("file", type=Path)


def run(args):
    store = Store(args.root)
    action = args.operation
    if action == "init":
        return dict(ready=True)
    key = uuid.uuid4().hex if action == "new" else checked(args.institution)
    if action in ("new", "save"):
        expected = "new" if action == "new" else args.expected
        if action == "save" and not valid_hash(expected):
            raise StorageError("Supply the revision returned by the last save.")
        revision = store.save(key, expected, load(args.file))
    elif action == "restore":
        revision = store.restore(key, args.expected, args.revision, args.file)
    elif action == "backup":
        revision = args.revision
        store.backup(key, revision, args.file)
    else:
        revision = store.head(key)
        doc = store.read(key, revision)
        if action == "export":
            destination = external(args.file, output=True)
            if store.root in destination.parents:
                raise StorageError("Export outside the store.")
            create(destination, encode(doc["state"]))
    return dict(institution=key, revision=revision)
