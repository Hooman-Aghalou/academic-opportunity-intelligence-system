"""Offline-only checks for AOIS-I01. All live observations belong in private storage."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

if __package__:
    from .aois import ROOT, check, create, external, load, location, report
else:
    from aois import ROOT, check, create, external, load, location, report


FIXTURES = ROOT / "tests" / "fixtures" / "readiness"
PROBES = ("aois-i01-r1.json", "aois-i01-r1.html", "aois-i01-r2.json")
SURFACES = ("local-a", "local-b", "chatgpt-work-web", "dot-cloud")
STATES = ("passed", "failed", "blocked", "not-tested", "not-applicable")
# Fixed messages only. Raw errors, configuration values and paths never enter a report.
FOLLOW_UP = {
    "python": "Run with Python 3.10 or later.",
    "repository": "Verify the checkout and compare the commit to GitHub.",
    "instructions-file": "Restore AGENTS.md from the pinned revision.",
    "skill-file": "Restore the AOIS skill from the same commit.",
    "instructions-auto": "Observe instruction loading in a fresh client before manual reads.",
    "skill-auto": "Observe automatic skill discovery in the actual client.",
    "manual-load": "Load the pinned procedure explicitly and record the result.",
    "config": "Install the private configuration with setup and check folder pointers.",
    "private-storage": "Check private path permissions and hard link support.",
    "restore": "Check the probe manifest and retest immutable save and restore.",
    "panel-render": "Inspect the panel template and run the offline suite.",
    "browser-discovery": "Locate an installed browser or verify one manually.",
    "browser-render": "Open the panel and exercise the browser checklist.",
    "search-fetch": "Search for and open one public reference using native tools.",
    "drive-root": "Check the configured root, children and permissions in Drive.",
    "drive-save": "Write only the synthetic fixtures to a new private run directory.",
    "drive-reload": "Download original bytes and compare all three hashes.",
    "drive-resume": "Repeat from a fresh session without local context.",
    "drive-restore": "Recover the older JSON and HTML from Drive and verify hashes.",
    "computers-off": "Verify cloud-only execution with both computers offline.",
    "openalex": "Verify the approved API route within free limits.",
    "openalex-auth": "Confirm approved key access and free pagination separately.",
    "firecrawl-allowance": "Inspect current credit metadata without spending credits.",
    "firecrawl": "Verify allowance and free cost before any page retrieval.",
    "apify-metadata": "Inspect metadata only. Never run an Actor for I01.",
    "scheduler-list": "Inspect schedule availability without creating a task.",
}


def digest(raw):
    return sha256(raw).hexdigest()


def manifest():
    hashes = {}
    for line in (FIXTURES / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        checksum, name = line.split()
        if name not in PROBES or name in hashes or not re.fullmatch("[0-9a-f]{64}", checksum):
            raise ValueError("Invalid probe manifest")
        hashes[name] = checksum
    if set(hashes) != set(PROBES):
        raise ValueError("Incomplete manifest")
    return hashes


def verify_probe(directory):
    hashes = manifest()
    for name in PROBES:
        path = directory / name
        if path.is_symlink() or not path.is_file() or digest(path.read_bytes()) != hashes[name]:
            raise ValueError("Probe mismatch")


def read_revision():
    # Resolve a local ref only. No fetch, credential helper or remotes.
    run = subprocess.run(
        ["git", "-C", str(ROOT), "rev-parse", "--verify", "HEAD"],
        capture_output=True, timeout=5, check=True,
    )
    sha = run.stdout.strip().decode("ascii")
    if not re.fullmatch("[0-9a-f]{40}(?:[0-9a-f]{24})?", sha):
        raise ValueError("Missing local revision")
    return sha


def package_revision():
    build = json.loads((ROOT / "build.json").read_bytes())
    sha = build["source_sha"]
    if not re.fullmatch("[0-9a-f]{40}", sha) or build["name"] != "aois":
        raise ValueError("Invalid package revision")
    if digest((ROOT / "SKILL.md").read_bytes()) != build["sha256"]["skills/aois/SKILL.md"]:
        raise ValueError("Mismatched package skill")
    return sha


def immutable_probe(folder):
    verify_probe(FIXTURES)
    for name in PROBES:
        create(folder / name, (FIXTURES / name).read_bytes().decode("utf-8"))
    try:
        create(folder / PROBES[0], "must not replace")
    except FileExistsError:
        pass
    else:
        raise ValueError("Overwrite accepted")
    verify_probe(folder)
    return "Exclusive creation, collision refusal and byte checks passed."


def recover(folder):
    verify_probe(folder)
    hashes = manifest()
    for name in PROBES[:2]:
        expected = hashes[name]
        damaged = folder / ("damaged-" + name)
        create(damaged, "truncated")
        if digest(damaged.read_bytes()) == expected:
            raise ValueError("Damage undetected")
        restored = folder / ("restored-" + name)
        create(restored, (folder / name).read_bytes().decode("utf-8"))
        if digest(restored.read_bytes()) != expected:
            raise ValueError("Restore mismatch")
    verify_probe(folder)
    return "Detected two damaged copies and restored r1 JSON and HTML after r2."


def exercise_panel():
    for name in (PROBES[0], PROBES[2]):
        data = json.loads((FIXTURES / name).read_bytes())
        if data["revision"] not in report(data):
            raise ValueError("Snapshot missing")
    data_for_test = json.loads((FIXTURES / PROBES[0]).read_bytes())
    finding = data_for_test["universities"][0]["findings"][0]
    finding["title"] = "</script><img src=x>"
    if finding["title"] in report(data_for_test):
        raise ValueError("Unsafe title")
    finding["url"] = "javascript:alert(1)"
    try:
        report(data_for_test)
    except ValueError:
        return "Rendered populated and empty probes, escaped text and rejected unsafe link."
    raise ValueError("Unsafe link accepted")


def resource(relative, markers):
    raw = (ROOT / relative).read_bytes()
    if not all(token in raw.decode("utf-8") for token in markers):
        raise ValueError("Missing expected content")
    return "SHA256 " + digest(raw)


def configuration():
    check(load(location()))
    return "Validated private configuration and disabled automation policy."


def python_version():
    if sys.version_info < (3, 10):
        raise ValueError("Unsupported Python")
    return "Python " + ".".join(map(str, sys.version_info[:3]))


def browser():
    if not any(shutil.which(x) for x in ("google-chrome", "chromium", "firefox", "msedge", "chrome")):
        raise FileNotFoundError
    return "Browser executable found on PATH. No launch attempted."


def observe(fn):
    try:
        return "passed", fn()
    except (FileNotFoundError, PermissionError, subprocess.TimeoutExpired):
        return "blocked", "Required file, permission or tool unavailable."
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
        return "failed", "Local check did not validate."


def run(surface, private_root):
    if surface not in SURFACES[:2]:
        raise ValueError("Local surface required")
    root = external(private_root)
    if root == Path(root.anchor) or (root / ".git").is_file() or (root / ".git/HEAD").exists():
        raise ValueError("Private directory required")
    run_id = "i01-" + uuid.uuid4().hex
    folder = external(root / run_id)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    checks = {
        "python": python_version,
        "config": configuration,
        "private-storage": lambda: immutable_probe(folder),
        "restore": lambda: recover(folder),
        "panel-render": exercise_panel,
        "browser-discovery": browser,
    }
    packaged = ROOT.parts[-2:] == ("skills", "aois") or (ROOT / "build.json").is_file()
    if packaged:
        checks["skill-file"] = package_revision
    else:
        checks["repository"] = read_revision
        checks["instructions-file"] = lambda: resource("AGENTS.md", ["AOIS repository instructions"])
        checks["skill-file"] = lambda: resource(".agents/skills/aois/SKILL.md", ["name: aois", "AGENTS.md"])
    observed = {op: observe(fn) for op, fn in checks.items()}
    state, sha = observed["skill-file" if packaged else "repository"]
    revision = sha if state == "passed" else "unknown"
    if packaged:
        for op in ("repository", "instructions-file", "instructions-auto"):
            observed[op] = "not-applicable", "Package mode, no repository checks."
    rows = []
    for target in SURFACES:
        for op, follow_up in FOLLOW_UP.items():
            state, evidence = "not-tested", ""
            if target == surface and op in observed:
                state, evidence = observed[op]
            elif target in SURFACES[:2] and op == "computers-off":
                state, evidence = "not-applicable", "Cloud-only test."
            rows.append({
                "surface": target, "operation": op, "status": state,
                "evidence": evidence, "next_action": follow_up if state not in ("passed", "not-applicable") else "",
                "limitation": "Offline CLI only." if target == surface else "Different execution surface.",
                "observed_by": "aois doctor" if target == surface and op in checks else None,
                "observed_utc": timestamp if target == surface and op in checks else None,
                "client": "AOIS CLI" if target == surface else "unknown",
                "version": "2.1" if target == surface else "unknown",
                "revision": revision if target == surface else "unknown",
            })
    result = {"schema": "aois-readiness/1", "run_id": run_id, "surface": surface,
              "generated_utc": timestamp, "head": revision, "platform": sys.platform,
              "offline": True, "rows": rows}
    create(folder / "report.json", json.dumps(result, indent=2) + "\n")
    if load(folder / "report.json") != result:
        raise ValueError("Report did not round-trip")
    required = set(checks) - {"browser-discovery"}
    issues = [op for op in checks if observed[op][0] != "passed"]
    print(f"AOIS I01 | {surface} | {run_id} | {len(checks)-len(issues)}/{len(checks)} local checks passed")
    if issues:
        print("Review " + ", ".join(issues))
    print("Private report saved. Cloud, network and client activation require separate checks.")
    return int(bool(required.intersection(issues)))
