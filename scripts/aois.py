"""Portable, offline AOIS setup and report builder. Requires Python 3.10+."""
import argparse
from datetime import date
from urllib.parse import urlsplit
import json
import os
from pathlib import Path
import re
import sys
import tempfile

# The builder stamps this flag. Neither a directory name nor mutable JSON selects the boundary.
PACKAGED = False
ROOT = Path(__file__).resolve().parents[1]
PRIVATE_EXCLUSION = ROOT.parent.parent if PACKAGED else ROOT
if PACKAGED and __name__ == "__main__":
    sys.dont_write_bytecode = True  # Keep the verified tree intact even if the caller omits -B.

DEFAULTS = json.loads((ROOT / "config/defaults.json").read_text(encoding="utf-8"))
NAME = DEFAULTS["private_config"]


def external(path):
    path = Path(path).expanduser().resolve()
    if path.is_relative_to(PRIVATE_EXCLUSION) or any(
        (p / ".git").is_file() or (p / ".git" / "HEAD").exists() for p in (path.parent, *path.parent.parents)
    ):
        raise ValueError("Choose a private location outside the AOIS installation and Git checkouts.")
    return path


def location():
    base = Path(os.environ.get("APPDATA", Path.home())) if os.name == "nt" else Path(
        os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return external(base / "aois" / NAME)


def invalid_number(_):
    raise ValueError("Invalid JSON number.")


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field.")
    return result


def load(path):
    return json.loads(external(path).read_text(encoding="utf-8-sig"),
                      parse_constant=invalid_number, object_pairs_hook=unique_fields)


def check(config):
    if not isinstance(config, dict) or set(config) != {
        "plan", "repository", "branch", "timezone", "automation", "drive"
    }:
        raise ValueError("Unexpected configuration fields.")
    for key in ("plan", "repository", "branch", "automation"):
        if json.dumps(config[key], sort_keys=True) != json.dumps(DEFAULTS[key], sort_keys=True):
            raise ValueError("Version, repository or disabled policy mismatch.")
    if not re.fullmatch(r"[A-Za-z_+-]+(?:/[A-Za-z_+-]+)*", config["timezone"]):
        raise ValueError("Invalid timezone label.")
    drive = config["drive"]
    if not isinstance(drive, dict) or set(drive) != {"root", *DEFAULTS["folders"]} or not all(
        re.fullmatch(r"[a-zA-Z0-9_-]{10,150}", v) for v in drive.values()
    ) or len(set(drive.values())) != len(drive):
        raise ValueError("Check private folder IDs.")


def create(path, content):
    path = external(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Exclusive creation keeps an existing config or published snapshot intact.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write(content.encode("utf-8"))
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def report(data):
    if not isinstance(data, dict) or data.get("schema") != DEFAULTS["snapshot_schema"]:
        raise ValueError("Wrong snapshot schema.")
    if not isinstance(data.get("universities"), list) or not all(
        isinstance(data.get(k), str) and data[k].strip() for k in ("revision", "asOf")
    ):
        raise ValueError("Missing snapshot header.")
    if date.fromisoformat(data["asOf"]).isoformat() != data["asOf"]:
        raise ValueError("Invalid snapshot date.")
    # Only the panel projection may be embedded. Never serialize a whole profile.
    for u in data["universities"]:
        if not isinstance(u, dict) or set(u) != {"name", "country", "coverage", "gaps", "findings"}:
            raise ValueError("Invalid institution.")
        if not isinstance(u["findings"], list) or not all(
            isinstance(u[k], str) and u[k].strip() for k in ("name", "country", "coverage", "gaps")
        ):
            raise ValueError("Invalid institution fields.")
        seen = set()
        for f in u["findings"]:
            if not isinstance(f, dict) or set(f) != {
                "id", "kind", "title", "status", "detail", "url", "deadline"
            } or not all(isinstance(v, str) for v in f.values()):
                raise ValueError("Invalid finding.")
            if not all(f[k].strip() for k in ("id", "title", "detail", "status")):
                raise ValueError("Missing finding field.")
            if f["kind"] not in {"Researcher", "Opportunity", "Funding", "History"}:
                raise ValueError("Unknown kind.")
            if f["id"] in seen:
                raise ValueError("Duplicate finding ID.")
            seen.add(f["id"])
            if f["deadline"] and date.fromisoformat(f["deadline"]).isoformat() != f["deadline"]:
                raise ValueError("Invalid deadline.")
            if f["url"] or f["status"] == "Open":
                url = urlsplit(f["url"])
                if (url.scheme not in ("https", "http") or not url.hostname or
                        url.username is not None or any(c.isspace() for c in url.netloc)):
                    raise ValueError("Invalid source link.")
    if set(data) != {"schema", "asOf", "revision", "universities"}:
        raise ValueError("Unexpected snapshot fields.")
    raw = json.dumps(data, ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    html = (ROOT / "panel/index.html").read_text(encoding="utf-8")
    marker = '<script id="snapshot" type="application/json">null</script>'
    if html.count(marker) != 1:
        raise ValueError("Panel template mismatch.")
    return html.replace(marker, marker.replace("null", raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("setup").add_argument("config", type=Path)
    commands.add_parser("status")
    render = commands.add_parser("panel")
    render.add_argument("snapshot", type=Path)
    render.add_argument("output", type=Path)
    doctor = commands.add_parser("doctor", help="Run local readiness checks without network access")
    doctor.add_argument("--offline", action="store_true", required=True)
    doctor.add_argument("--surface", choices=("local-a", "local-b"), required=True)
    doctor.add_argument("--private-root", type=Path, required=True)
    verify = commands.add_parser("verify-probe", help="Check a downloaded synthetic probe set")
    verify.add_argument("directory", type=Path)
    if __package__:
        from . import storage, handoff, profiles, sources, planner
    else:
        import storage, handoff, profiles, sources, planner
    validate = commands.add_parser("validate", help="Check a private research graph offline")
    validate.add_argument("file", type=Path)
    expand = commands.add_parser("expand", help="Build a private, unsearched vocabulary ledger")
    expand.add_argument("request", type=Path)
    expand.add_argument("output", type=Path)
    expand.add_argument("--pack", type=Path)
    storage.register(commands)
    handoff.register(commands)
    profiles.register(commands)
    sources.register(commands)
    planner.register(commands)
    args = parser.parse_args()
    if args.action == "plan":
        return planner.run(args)
    if args.action == "sources":
        return sources.run(args)
    if args.action == "profile":
        return profiles.run(args)
    if args.action == "expand":
        if __package__:
            from . import vocabulary
        else:
            import vocabulary
        return vocabulary.run(args)
    if args.action == "handoff":
        return handoff.run(args)
    if args.action == "validate":
        data = load(args.file)
        try:
            storage.records.validate(data)
        except storage.records.Invalid as error:
            print(f"Invalid research graph ({error}).")
            return 1
        print("AOIS research graph valid. Source accuracy requires separate review.")
        return 0
    if args.action == "store":
        return storage.run(args)
    if args.action in {"doctor", "verify-probe"}:
        if __package__:
            from . import readiness
        else:
            import readiness
        if args.action == "verify-probe":
            readiness.verify_probe(external(args.directory))
            print("AOIS I01 | all three probe hashes verified")
            return
        return readiness.run(args.surface, args.private_root)
    if args.action == "panel":
        if args.output.suffix.lower() != ".html":
            raise ValueError("Use an HTML output file.")
        create(args.output, report(load(args.snapshot)))
        print("Private panel created. No network activity.")
        return
    path = location()
    config = load(args.config if args.action == "setup" else path)
    check(config)
    if args.action == "setup":
        if not path.exists():
            create(path, json.dumps(config, indent=2) + "\n")
        if load(path) != config:
            raise ValueError("A different configuration already exists. Review it first.")
    print("AOIS 2.1 | private config valid | checks, reminders and alerts OFF")
    print("Drive pointers only. Access and synchronization require a connected client.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, RecursionError) as error:
        sys.exit(f"AOIS {type(error).__name__}. Check input format, private paths and existing files.")
