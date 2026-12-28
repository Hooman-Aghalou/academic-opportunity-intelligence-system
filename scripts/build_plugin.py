"""Build the private AOIS plugin or check a ZIP/extracted plugin against a trusted inventory."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import stat
import subprocess
from zipfile import BadZipFile, ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.1.0"
MANIFESTS = ("plugin.json", ".codex-plugin/plugin.json")
CATEGORY = "Productivity"
NAME = f"aois-{VERSION}"
SKILL = "skills/aois/"
RECORD = SKILL + "build.json"
MARKET = "marketplace/.agents/plugins/marketplace.json"
PLUGIN = "marketplace/plugins/" + NAME
# No globs, directory copies, developer settings, expected answers or live workspace.
ASSETS = (
    "config/defaults.json", "config/countries/no.json", "config/fields/technical.json",
    "config/sources/registry.json", "panel/index.html",
    "scripts/aois.py", "scripts/operations.py", "scripts/connections.py", "scripts/onboarding.py",
    "scripts/cases.py", "scripts/dossiers.py", "scripts/providers.py", "scripts/health.py", "scripts/handoff.py", "scripts/planner.py",
    "scripts/profile_review.py", "scripts/profiles.py", "scripts/readiness.py", "scripts/records.py",
    "scripts/institution_map.py", "scripts/researchers.py", "scripts/opportunities.py",
    "scripts/investigation.py", "scripts/investigation_views.py", "panel/investigation.html",
    "scripts/research_audit.py", "scripts/sources.py", "scripts/storage.py", "scripts/vocabulary.py",
    "tests/fixtures/readiness/SHA256SUMS", "tests/fixtures/readiness/aois-i01-r1.html",
    "tests/fixtures/readiness/aois-i01-r1.json", "tests/fixtures/readiness/aois-i01-r2.json",
    "tests/fixtures/interests-example.json", "tests/fixtures/research-example.json",
    "docs/PROJECT_CHARTER.md", "docs/runbooks/cases.md", "docs/runbooks/connections.md", "docs/runbooks/workspace.md",
    "docs/runbooks/field-vocabulary.md", "docs/runbooks/handoff.md", "docs/runbooks/profile-intake.md",
    "docs/runbooks/private-storage.md", "docs/runbooks/query-planner.md",
    "docs/runbooks/investigation.md",
    "docs/runbooks/researchers.md", "docs/runbooks/opportunities.md", "docs/runbooks/research-audit.md",
    "docs/runbooks/institution-map.md", "docs/runbooks/operations.md", "docs/runbooks/research-records.md", "docs/runbooks/source-registry.md",
)
SOURCE = ".agents/skills/aois/SKILL.md"
OPTIONAL_DOCS = {
    "docs/runbooks/tool-readiness.md", "docs/architecture/implementation-plan-v2.2.md",
    "docs/archive/implementation-blueprint-v1.md",
}


def encoded(data):
    return (json.dumps(data, sort_keys=True, indent=2) + "\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def manifest():
    return encoded({
        "name": "aois", "version": VERSION, "skills": "./skills/", "category": CATEGORY,
        "description": "Review a fictional academic portfolio and plan university research offline.",
        "interface": {
            "displayName": "AOIS", "category": CATEGORY,
            "shortDescription": "Academic opportunity planning and private review",
            "defaultPrompt": ["Show me the fictional AOIS portfolio."],
        },
    })


def marketplace():
    return encoded({
        "name": "aois-private", "interface": {"displayName": "AOIS private test"},
        "plugins": [{
            "name": "aois", "source": {"source": "local", "path": "./plugins/" + NAME},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": CATEGORY,
        }],
    })


def git(*args):
    return subprocess.run(["git", "--no-optional-locks", "--no-replace-objects", "-C", str(ROOT), *args],
                          capture_output=True, check=True).stdout


def pinned(revision):
    if not re.fullmatch("[0-9a-f]{40}", revision) or git("rev-parse", "HEAD").strip() != revision.encode():
        raise ValueError("Supply the full approved SHA at HEAD")
    if git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"):
        raise ValueError("Dirty source tree. Use a clean checkout")


def no_links(path):
    if ".." in path.parts:
        raise ValueError("Parent traversal is not allowed")
    path = path.absolute()
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or part.resolve() != part:
            raise ValueError("Symlink or redirected path")
    return path


def sources(revision):
    pinned(revision)
    names = (SOURCE, *ASSETS)
    entries = git("ls-tree", "-rz", revision, "--", *names)
    files = {}
    for entry in entries.split(b"\0")[:-1]:
        meta, name = entry.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        if name not in names or mode not in ("100644", "100755") or kind != "blob":
            raise ValueError("Unexpected resource or symlink in source tree")
        if not no_links(ROOT / name).is_file():
            raise ValueError(f"Missing regular file {name}")
        # Always read the pinned blob. Ignore local filters, ignored files and filesystem metadata.
        files[name] = git("cat-file", "blob", oid)
    if set(files) != set(names):
        raise ValueError("Missing source resources: " + ", ".join(sorted(set(names) - files.keys())))
    pinned(revision)
    return files


def portable(name, raw, revision):
    """Remove only explicit manual sections. Unresolved local documentation fails closed."""
    text = raw.decode("utf-8")
    if re.search(r"(?i)(?:/(?:home|Users|root)/|[a-z]:[\\/]Users[\\/]|-----BEGIN [A-Z ]*PRIVATE KEY|"
                 r"\bBearer\s+[a-z0-9._-]{12,}|\b(?:api[_-]?key|password|access_token)[\x22']?\s*[:=]\s*[\x22']?[a-z0-9_-]{8,})", text):
        raise ValueError(f"Possible private path or credential in {name}")
    if name == "scripts/aois.py":
        # In the generated layout the resource root is two levels below the plugin root.
        text, count = re.subn(r"^PACKAGED = False(?=\r?$)", "PACKAGED = True", text, flags=re.M)
        if count != 1:
            raise ValueError("Missing or ambiguous package mode flag")
    if name.endswith(".md"):
        stamp = (f"Private AOIS plugin {VERSION} · source {revision}. Read build.json beside this "
                 "skill and confirm the version and source SHA. Resolve every resource and CLI "
                 "example from the directory containing this SKILL.md. Use Python with -B. "
                 "Report missing or mismatched files and stop if verification fails.")
        text, count = re.subn(r"<!-- manual-only -->.*?<!-- /manual-only -->",
                              stamp if name == "SKILL.md" else "", text, flags=re.S)
        if "manual-only" in text or (name == "SKILL.md" and count != 1):
            raise ValueError(f"Invalid manual section in {name}")

        def link(match):
            label, path = match.groups()
            if path.startswith("https://"):
                return f"{label} (optional external documentation)"
            target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
            if target in OPTIONAL_DOCS:
                return f"{label} (optional external documentation)"
            if target not in ASSETS:
                raise ValueError(f"Unresolved link in {name}: {path}")
            return match.group()

        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)
        for ref in re.findall(r"(?<![\w./-])(?:docs|scripts|config|panel|tests)/[\w./-]+\.(?:md|py|json|html)\b", text):
            if ref not in ASSETS:
                raise ValueError(f"Unresolved resource in {name}: {ref}")
        if re.search(r"AGENTS\.md|\.agents/|\bgit (clone|pull|rev-parse)|\bcheckout\b", text):
            raise ValueError(f"Checkout dependency in {name}")
    return text.encode()


def inventory(files, revision):
    return encoded({"name": "aois", "version": VERSION, "source_sha": revision,
                    "sha256": {name: digest(raw) for name, raw in files.items() if name != RECORD}})


def archive(files):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as package:
        for name, raw in sorted(files.items()):
            # Stored entries, DOS epoch and fixed permissions are independent of zlib and host.
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            package.writestr(entry, raw)
    return buffer.getvalue()


def read_package(path):
    expected = {*MANIFESTS, RECORD, SKILL + "SKILL.md", *(SKILL + name for name in ASSETS)}
    files = {}
    if path.is_dir():
        directories = {p.as_posix() for name in expected for p in Path(name).parents}
        for item in path.rglob("*"):
            name = item.relative_to(path).as_posix()
            if item.is_symlink() or item.resolve() != item:
                raise ValueError(f"Symlink in package: {name}")
            if item.is_dir() and name in directories:
                continue
            if name not in expected or not item.is_file():
                raise ValueError(f"Unexpected resource: {name}")
            files[name] = item.read_bytes()
    else:
        if not path.is_file():
            raise ValueError("Expected a regular ZIP file or plugin directory")
        raw = path.read_bytes()
        with ZipFile(BytesIO(raw)) as package:
            for entry in package.infolist():
                name = entry.filename
                if (name not in expected or name in files or entry.flag_bits & 1
                        or entry.compress_type != ZIP_STORED
                        or not stat.S_ISREG(entry.external_attr >> 16)):
                    raise ValueError(f"Unsafe or duplicate ZIP entry: {name}")
                files[name] = package.read(entry)
        if archive(files) != raw:
            raise ValueError("Noncanonical ZIP metadata or ordering")
    if expected - files.keys():
        raise ValueError("Missing resources: " + ", ".join(sorted(expected - files.keys())))
    return files


def verify(path, revision, trusted):
    files = read_package(no_links(path))
    if digest(files[RECORD]) != trusted:
        raise ValueError("Unexpected build.json digest")
    if files[RECORD] != inventory(files, revision):
        recorded = json.loads(files[RECORD])["sha256"]
        for name, raw in files.items():
            if name != RECORD and digest(raw) != recorded.get(name):
                raise ValueError(f"SHA-256 mismatch: {name}")
        raise ValueError("Build revision or inventory mismatch")
    if any(files[name] != manifest() for name in MANIFESTS):
        raise ValueError("Unexpected plugin manifest")
    return len(files)


def build(output, revision):
    output = no_links(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError("Choose a fresh destination in an existing directory")
    if ".git" in output.parts or ROOT in output.parents or any(
        (p / ".git").is_file() or (p / ".git/HEAD").exists() for p in output.parents
    ):
        raise ValueError("Choose a destination outside Git")
    data = sources(revision)
    data["SKILL.md"] = data.pop(SOURCE)
    files = {SKILL + name: portable(name, raw, revision) for name, raw in data.items()}
    files.update(dict.fromkeys(MANIFESTS, manifest()))
    # Bind the runtime to this resource set without a circular self-hash.
    entry = SKILL + "scripts/aois.py"
    hashes = {name: digest(raw) for name, raw in files.items() if name != entry}
    stamp = (revision, VERSION, digest(json.dumps(hashes, sort_keys=True).encode()))
    if files[entry].count(b"BUILD = None") != 1:
        raise ValueError("Missing or ambiguous runtime stamp")
    files[entry] = files[entry].replace(b"BUILD = None", f"BUILD = {stamp!r}".encode())
    files[RECORD] = inventory(files, revision)
    trusted = digest(files[RECORD])
    package = archive(files)
    output.mkdir(mode=0o700)
    for name, raw in files.items():
        path = output / PLUGIN / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    market = output / MARKET
    market.parent.mkdir(parents=True)
    with market.open("xb") as stream:
        stream.write(marketplace())
    zipped = output / (NAME + ".zip")
    with zipped.open("xb") as stream:
        stream.write(package)
    if market.read_bytes() != marketplace():
        raise ValueError("Marketplace verification failed")
    verify(output / PLUGIN, revision, trusted)
    count = verify(zipped, revision, trusted)
    return {"source_sha": revision, "version": VERSION, "files_verified": count,
            "inventory_sha256": trusted, "zip_sha256": digest(package),
            "marketplace_sha256": digest(market.read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("build")
    create.add_argument("--revision", required=True)
    create.add_argument("--output", type=Path, required=True)
    check = commands.add_parser("verify")
    check.add_argument("--revision", required=True)
    check.add_argument("--inventory-sha256", required=True)
    check.add_argument("artifact", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "build":
            print(encoded(build(args.output, args.revision)).decode(), end="")
        else:
            count = verify(args.artifact, args.revision, args.inventory_sha256)
            print(f"Verified {count} files at {args.revision}")
    except (ValueError, OSError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
