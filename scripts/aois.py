"""Portable, offline AOIS setup and report builder. Requires Python 3.10+."""
from datetime import date
from hashlib import sha256
from urllib.parse import urlsplit
import json
import os
from pathlib import Path
import re
import sys
import tempfile

# The builder stamps this flag. Neither a directory name nor mutable JSON selects the boundary.
PACKAGED = False
BUILD = None  # Stamped source SHA, plugin version and resource digest.
ROOT = Path(__file__).resolve().parents[1]
PRIVATE_EXCLUSION = ROOT.parent.parent if PACKAGED else ROOT
if PACKAGED and __name__ == "__main__":
    sys.dont_write_bytecode = True  # Keep the verified tree intact even if the caller omits -B.

if __name__ == "__main__":
    # Direct script execution and imports by sibling handlers share one runtime.
    sys.modules["aois"] = sys.modules[__name__]

try:
    DEFAULTS = json.loads((ROOT / "config/defaults.json").read_text(encoding="utf-8"))
    NAME = DEFAULTS["private_config"]
except (OSError, ValueError, KeyError, TypeError, RecursionError):
    DEFAULTS = None  # Report damaged resources through the same safe entry point.


class PrivatePathError(ValueError):
    pass


def external(path, *, output=False):
    path = Path(path).expanduser()
    if output and path.is_symlink():
        raise PrivatePathError("Choose a new private file.")
    path = path.resolve()
    if path.is_relative_to(PRIVATE_EXCLUSION) or any(
        (p / ".git").is_file() or (p / ".git" / "HEAD").exists() for p in (path.parent, *path.parent.parents)
    ):
        raise PrivatePathError("Choose a private location outside the AOIS installation and Git checkouts.")
    return path


def location():
    base = Path(os.environ.get("APPDATA", Path.home())) if os.name == "nt" else Path(
        os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return external(base / "aois" / NAME, output=True)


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
    path = external(path, output=True)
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


PORTFOLIO = "aois-portfolio/1"


def validate_portfolio(data):
    """Allow only case notes and continuity metadata into this private view."""
    def check(ok):
        if not ok:
            raise ValueError("Invalid portfolio snapshot.")

    def text(value):
        return isinstance(value, str) and value.strip()

    def digest(value):
        return text(value) and re.fullmatch("[0-9a-f]{64}", value)

    check(isinstance(data, dict) and set(data) == {
        "schema", "profileRevision", "revision", "asOf", "universities"})
    check(data["schema"] == PORTFOLIO and digest(data["revision"]) and digest(data["profileRevision"]))
    check(text(data["asOf"]) and date.fromisoformat(data["asOf"]).isoformat() == data["asOf"])
    check(isinstance(data["universities"], list))
    seen = set()
    for u in data["universities"]:
        check(isinstance(u, dict) and set(u) == {
            "institution", "name", "revision", "revisions", "savedProfileRevision",
            "writable", "queue", "findings"})
        key = u["institution"]
        check(text(key) and re.fullmatch("[0-9a-f]{32}", key) and key not in seen)
        seen.add(key)
        check(text(u["name"]) and digest(u["revision"]) and digest(u["savedProfileRevision"]))
        check(type(u["revisions"]) is int and 1 <= u["revisions"] < 2**53 and type(u["writable"]) is bool)
        queue = u["queue"]
        check(isinstance(queue, list) and all(map(text, queue)) and len(set(queue)) == len(queue))
        check(isinstance(u["findings"], list))
        ids = set()
        for f in u["findings"]:
            check(isinstance(f, dict) and set(f) == {"id", "text", "stale"})
            check(text(f["id"]) and f["id"] not in ids and text(f["text"]) and type(f["stale"]) is bool)
            ids.add(f["id"])


def validate_legacy(data):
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


def report(data):
    if __package__:
        from . import dossiers, health
    else:
        import dossiers, health
    if isinstance(data, dict) and data.get("schema") in (dossiers.SCHEMA, dossiers.EVIDENCE):
        dossiers.validate(data)
    elif isinstance(data, dict) and data.get("schema") == health.SCHEMA:
        health.validate(data)
    elif isinstance(data, dict) and data.get("schema") == PORTFOLIO:
        validate_portfolio(data)
    else:
        validate_legacy(data)
    raw = json.dumps(data, ensure_ascii=True, allow_nan=False).replace("<", r"\u003c")
    html = (ROOT / "panel/index.html").read_text(encoding="utf-8")
    marker = '<script id="snapshot" type="application/json">null</script>'
    if html.count(marker) != 1:
        raise ValueError("Panel template mismatch.")
    return html.replace(marker, marker.replace("null", raw))


def verify_runtime():
    """Detect drift before importing handlers or touching any private files."""
    if not DEFAULTS or DEFAULTS.get("plan") != "2.1":
        raise ValueError
    if not PACKAGED:
        return
    revision, version, expected = BUILD
    record = ROOT / "build.json"
    if record.is_symlink():
        raise ValueError
    raw = record.read_bytes()
    build = json.loads(raw, object_pairs_hook=unique_fields)
    if raw != (json.dumps(build, sort_keys=True, indent=2) + "\n").encode():
        raise ValueError
    hashes = build.pop("sha256")
    if build != dict(name="aois", source_sha=revision, version=version):
        raise ValueError
    # The builder pins every other file in this entry point. Its own hash is in build.json.
    entry = "skills/aois/scripts/aois.py"
    if hashes.pop(entry) != sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError
    if sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() != expected:
        raise ValueError
    for name, digest in hashes.items():
        path = PRIVATE_EXCLUSION / name
        if path.resolve() != path or not path.is_file() or sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError


def _invoke(argv, *, human=False):
    response = dict(schema="aois-operation/1", mode="packaged" if PACKAGED else "manual",
                    operation=None, ok=False, result=None, error=None, next_steps=[])
    try:
        verify_runtime()
        if __package__:
            from . import operations
        else:
            import operations
    except Exception:
        response.update(error={"code": "resources"},
                        next_steps=["Restore the verified AOIS resources from the approved revision."])
        return response

    try:
        args = operations.parse(argv, human=human)
        step = getattr(args, "step", None) or getattr(args, "operation", None)
        name = args.action + ("." + step if step else "")
        response["operation"] = name
        result = operations.HANDLERS[args.action](args)
        response["result"] = result
        if args.action == "provider":
            response["next_steps"] = [result["next_step"]]
            if step == "attempt" and result["blocked"]:
                response["error"] = {"code": result["blocked"]}
            else:
                response["ok"] = True
            return response
        if args.action == "connections":
            response["next_steps"] = [result["next_step"]]
            if step in ("authorize", "reconnect", "verify") and not result["authorized"]:
                response["error"] = {"code": result["observed"]}
            else:
                response["ok"] = True
            return response
        response["next_steps"] = [operations.NEXT.get(name, operations.NEXT[args.action])]
        if name == "doctor" and not result["ready"]:
            response["error"] = {"code": "readiness"}
        else:
            response["ok"] = True
    except Exception as exc:
        if human and _print_text_error(operations, response["operation"], exc):
            return response
        code, remedy = operations.failure(exc)
        response.update(error={"code": code}, next_steps=[remedy])
        if (response["operation"] or "").startswith("onboard."):
            if code == "exists":
                response["next_steps"] = ["Creation requires a new directory. Never replace existing records."]
            if code == "permission":
                response["next_steps"].append(
                    "Use absolute POSIX paths under user-owned folders, workspace directories (700) "
                    "and files (600). Inputs may be 400 or 644 in a private folder. Avoid links.")
            response["next_steps"].append(
                "Preserve partial saves. Reopen only the confirmed original root or recover a verified backup.")
        if response["operation"] == "handoff.release":
            response["next_steps"].append(
                "Check sender status. If frozen, retry the same bundle with a fresh receipt.")
    return response


def operate(argv):
    """Run one offline command from a list of strings. Return JSON-compatible data without printing."""
    return _invoke(argv)


def _print_text_error(operations, name, exc):
    """Preserve the text CLI's fixed domain diagnostics and in-process exception behavior."""
    if name == "health" or isinstance(exc, operations.UsageError) or (name or "").startswith(("profile.", "onboard.", "connections.", "provider.", "case.")):
        return False
    if isinstance(exc, operations.storage.StorageError) and (name or "").startswith(("store.", "handoff.")):
        label = "storage" if name.startswith("store.") else "handoff"
        print(f"AOIS {label}: {exc}")
    elif isinstance(exc, operations.storage.records.Invalid) and name == "validate":
        print(f"Invalid research graph ({exc}).")
    else:
        raise exc
    return True


# Text remains an adapter for existing shell workflows, including bare handoff digests.
FORMATS = {
    "investigate": "AOIS | {revision} | {used}/6 offline stages | {coverage} | {requests} requests",
    "health": "Private simulated health snapshot created. Revision {revision}.",
    "dossier": "Private dossier created. Revision {revision}.",
    "panel": "Private panel created. No network activity.",
    "validate": "AOIS research graph valid. Source accuracy requires separate review.",
    "verify-probe": "AOIS I01 | all three probe hashes verified",
    "store.init": "Private local storage ready.",
    "store": "institution={institution} revision={revision}",
    "onboard": "workspace={workspace} profile={profile} revision={revision} sources={sources} "
               "facts={facts} approved={approved} PDF reader visible={pdf_reader} connections unchecked",
    "profile": "profile={profile} revision={revision} sources={sources} facts={facts} approved={approved}",
    "handoff.endpoint": "{endpoint}",
    "handoff.status": "{mode} owner={owner} epoch={epoch} revision={revision}",
    "handoff.prepare": "{bundle_sha256}",
    "handoff.release": "{receipt_sha256}",
    "handoff.accept": "{revision}",
    "handoff": "Verified recipient={recipient} epoch={epoch} revision={revision} "
               "checkpoints={checkpoints} files={files}",
    "map": "AOIS | {schema} | revision={revision} | {coverage} | {gaps} gaps | {requests} requests",
    "sources": "AOIS | {country} | {sources} sources | {routes} routes | {rows} source/language rows | "
               "{unresolved} unresolved | live access unverified | {requests} requests",
    "expand": "AOIS | {concepts} concepts | {candidates} candidates | {review} review items | "
              "{executed} searches executed",
    "plan": "AOIS | revision={revision} | {tasks} tasks | {preview} preview | {pending} pending | "
            "{held} held | {blocked} blocked | {used}/{budget} slots | {coverage} coverage | {requests} requests",
}


def main():
    argv = sys.argv[1:]
    machine = argv[:1] == ["--json"]
    response = operate(argv[1:]) if machine else _invoke(argv, human=True)
    name, result = response["operation"], response["result"]
    if machine:
        print(json.dumps(response, sort_keys=True, allow_nan=False))
    elif result is None:
        if response["next_steps"]:
            print(" ".join(response["next_steps"]), file=sys.stderr)
    elif name == "doctor":
        print("AOIS I01 | {surface} | {run_id} | {passed}/{total} local checks passed".format(**result))
        if result["issues"]:
            print("Review " + ", ".join(result["issues"]))
        print("Private report saved. Cloud, network and client activation require separate checks.")
    elif name in ("setup", "status"):
        print("AOIS 2.1 | private config valid | checks, reminders and alerts OFF")
        print("Drive pointers only. Access and synchronization require a connected client.")
    elif name == "resources" or name.startswith(("connections.", "provider.", "case.")):
        print(json.dumps(result, sort_keys=True, indent=2))
    else:
        print((FORMATS.get(name) or FORMATS[name.split(".")[0]]).format(**result))
    if not response["ok"]:
        return 2 if response["error"] == {"code": "usage"} else 1
    if machine or name in ("validate", "doctor"):
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit("AOIS operation failed. Check input format, private paths and existing files.")
