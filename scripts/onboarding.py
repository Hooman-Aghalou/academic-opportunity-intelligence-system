"""Explicit local setup. No implicit root, account lookup or case selection."""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import stat
import uuid

if __package__:
    from . import aois, profiles, storage
else:
    import aois, profiles, storage


def register(commands):
    parser = commands.add_parser("onboard", help="Create or verify a private local workspace")
    steps = parser.add_subparsers(dest="step", required=True)
    create = steps.add_parser("create", allow_abbrev=False)
    create.add_argument("root", type=Path)
    choice = create.add_mutually_exclusive_group(required=True)
    choice.add_argument("--source", type=Path, action="append")
    choice.add_argument("--no-cv", action="store_true")
    reopen = steps.add_parser("reopen", allow_abbrev=False)
    reopen.add_argument("root", type=Path)
    reopen.add_argument("workspace", nargs="?")
    reopen.add_argument("revision", nargs="?")


def require(condition):
    if not condition:
        raise storage.RevisionConflict("Check the original workspace and profile.")


def private(path, *, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR(info.st_mode) if directory else (
        stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    if not kind or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != (
            0o700 if directory else 0o600):
        raise PermissionError
    return info


def check_git(folder, *, ancestor=False):
    marker = folder / ".git"
    try:
        info = marker.lstat()
    except FileNotFoundError:
        return
    # Missing HEAD can mean damaged metadata. Only ignore an empty, read-only
    # sandbox mount above the selection. Inspection errors must propagate.
    if (ancestor and stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o222
            and marker.is_mount() and os.statvfs(marker).f_flag & os.ST_RDONLY
            and not any(marker.iterdir())):
        return
    raise PermissionError


def location(path):
    if not path.is_absolute() or ".git" in path.parts or ".." in path.parts or path.anchor != "/":
        raise PermissionError
    # In a user namespace system directories can have an unmapped uid.
    system_uid = Path("/").stat().st_uid
    for parent in reversed(path.parents):
        info = parent.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.geteuid(), system_uid)
                or (info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX)):
            raise PermissionError
        check_git(parent, ancestor=True)
        for marker in (".aois-local", ".aois-endpoint"):
            try:
                (parent / marker).lstat()
            except FileNotFoundError:
                continue
            raise PermissionError
    if path.parent.stat().st_uid != os.geteuid():
        raise PermissionError
    if path.is_symlink() or aois.external(path) != path:
        raise PermissionError
    return path


def binding(root, key, first):
    # Bind the selection to this local directory and the existing I10 endpoint.
    info = private(root, directory=True)
    private(root / "storage", directory=True)
    endpoint = root / "storage/.aois-endpoint"
    private(endpoint)
    return dict(schema="aois-local/1", root=str(root), inode=info.st_ino,
                workspace=storage.checked(endpoint.read_text(encoding="ascii")),
                profile=storage.checked(key), first=first)


def create(root, sources):
    if os.path.lexists(root):
        raise FileExistsError
    for path in sources:
        location(path)
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or not info.st_mode & 0o400 or info.st_mode & 0o022):
            raise PermissionError
        if info.st_mode & 0o077:
            private(path.parent, directory=True)
    # Extraction failures should leave the requested destination unused.
    doc = profiles.background(sources, [])
    # Extraction can take time. Revalidate the destination before reserving it.
    location(root)
    root.mkdir(mode=0o700)
    private(root, directory=True)
    storage.sync_dir(root.parent)
    storage.Store(root / "storage").endpoint()
    store = storage.Store(root / "profiles")
    key = uuid.uuid4().hex
    first = profiles.update(store, key, "new", lambda _: doc)
    record = binding(root, key, first)
    storage.sync_dir(root)
    aois.create(root / ".aois-local", storage.encode(record))
    storage.sync_dir(root)
    return record["workspace"], first


def reopen(root, workspace, expected):
    with verified(root, workspace, expected) as (summary, _):
        return summary


@contextmanager
def verified(root, workspace, expected):
    """Hold the profile writer lock through dependent case transactions."""
    private(root, directory=True)
    check_git(root)
    marker = root / ".aois-local"
    private(marker)
    record = aois.load(marker)
    key = storage.checked(record["profile"])
    require(marker.read_bytes() == storage.encode(binding(root, key, record["first"])).encode())
    require(workspace is None or workspace == record["workspace"])
    folder = root / "profiles" / key
    private(folder.parent, directory=True)
    require(list(folder.parent.iterdir()) == [folder])
    private(folder, directory=True)
    private(folder / "writer.lock")
    store = storage.Store(folder.parent)
    with storage.writer(folder):
        manifest = folder / "manifest.json"
        private(manifest)
        revision = store.head(key)
        require(storage.valid_hash(revision) and aois.load(manifest) == {"revision": revision})
        require(expected is None or expected == revision)
        # Verify ancestry and reject ambiguous orphan snapshots after interrupted writes.
        remaining = set(folder.iterdir()) - {manifest, folder / "writer.lock"}
        approvals = {}
        current = revision
        while True:
            snapshot = folder / (current + ".json")
            require(snapshot in remaining)
            remaining.remove(snapshot)
            private(snapshot)
            doc = profiles.read(store, key, current)
            approvals[current] = set(profiles.approved(doc))
            if current == revision:
                head = doc
            if doc["parent"] == "new":
                require(current == record["first"] and not remaining)
                break
            current = doc["parent"]
        require(record == binding(root, key, current))
        summary = dict(workspace=record["workspace"], profile=key, revision=revision,
                    sources=len(head["sources"]), facts=len(head["content"]["facts"]),
                    approved=len(profiles.approved(head)), pdf_reader=bool(shutil.which("pdftotext")),
                    automation=aois.DEFAULTS["automation"], connections="unchecked",
                    options=["Use locally", "Connect storage (simulation)",
                             "Add research tools (simulation)", "Skip for now"])
        yield summary, approvals


def run(args):
    if os.name != "posix":
        raise PermissionError
    root = location(args.root)
    if args.step == "create":
        workspace, expected = create(root, args.source or [])
    else:
        workspace, expected = args.workspace, args.revision
    return reopen(root, workspace, expected)
