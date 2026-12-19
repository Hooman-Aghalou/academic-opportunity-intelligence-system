"""Offline I11.7 acceptance harness. Copy beside the trusted build_plugin.py outside Git."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
from unittest.mock import patch

SCHOOLS = {"north": "Fictional North University", "south": "Fictional South University"}
OFF = dict(checks=False, reminders=False, notifications=False, targets=[], schedule=None)


def check(condition, label):
    if not condition:
        raise ValueError(label)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(data if isinstance(data, str) else json.dumps(data, sort_keys=True))
    return path


def call(*args, error=None):
    import aois
    reply = aois.operate(list(map(str, args)))
    check(reply["mode"] == "packaged" and reply["ok"] == (error is None)
          and reply["error"] == ({"code": error} if error else None),
          f'{reply["operation"]} returned {reply["error"]}, expected {error}')
    return reply["result"]


def pins(root, user):
    return root, user["workspace"], user["profile"], user["revision"]


def profile(root, user, action, *args):
    return call("profile", "--root", root / "profiles", action, user["profile"],
                *args, "--expected", user["revision"])


def enroll(root, scratch):
    facts = {"mapping": "Fictional map design", "coding": "Fictional code review"}
    source = write(scratch / "summary.txt", "\n".join(facts.values()))
    user = call("onboard", "create", root, "--source", source)
    template = scratch / "template.json"
    profile(root, user, "export", "template", template)
    proposal = read(template)
    for i, (key, value) in enumerate(facts.items(), 1):
        proposal["content"]["facts"][key] = dict(
            kind="skill", value=value, dates=None, status=None, basis="self_reported", terms=[],
            evidence=[dict(document="d1", number=i, quote=value)])
    proposed = profile(root, user, "propose", write(scratch / "facts.json", proposal))
    user.update(proposed)
    user.update(profile(root, user, "decide", "--approve", "mapping"))
    approved = scratch / "approved.json"
    profile(root, user, "export", "approved", approved)
    check(set(read(approved)["facts"]) == {"mapping"}, "selective approval")
    return user


def checkpoint(case, school, scratch):
    import storage
    key = ("1" if school == "north" else "2") * 32
    label = write(scratch / (school + ".txt"), SCHOOLS[school])
    first = call("case", "create", *case, key, "--name-file", label)
    base = (*case, key, first["revision"], first["epoch"])
    original = scratch / (school + ".json")
    call("case", "resume", *base, original)
    work = read(original)
    work["findings"][school] = school.title() + " directory note"
    if school == "north":
        work.update(queue=["directory"], cursors={"directory": "page2"},
                    updates={school: dict(text="Check map design overlap", facts=["mapping"])})
    proposal = write(scratch / (school + "-proposal.json"), work)
    saved = call("case", "save", *base, proposal)
    call("case", "save", *base, proposal, error="conflict")
    if school == "north":
        current = (*case, key, saved["revision"], saved["epoch"])
        path = scratch / "accepted.json"
        call("case", "resume", *current, path)
        interrupted = dict(read(path), queue=[], cursors={})
        with patch.object(storage, "publish", side_effect=OSError) as publish:
            call("case", "save", *current, write(scratch / "interrupted.json", interrupted),
                 error="unavailable")
            publish.assert_called_once()
    return saved


def connect(client, service, operation):
    cmd = ("connections", *client, service)
    selection = call(*cmd, "select", "alpha", operation, "--expected", "new")
    grant = call(*cmd, "authorize", "--consent", selection["account"], "--expected", selection["revision"])
    return call(*cmd, "verify", operation, "--expected", grant["revision"])


def failures(client):
    for service, op, reason in (("firecrawl", "map", "revoked"), ("openalex", "works", "signed-out")):
        grant = connect(client, service, op)
        failed = call("connections", *client, service, "verify", op, "--simulate", reason,
                      "--expected", grant["revision"], error=reason)
        blocked = call("provider", *client, service, op, "one", "attempt", "--permit",
                       "--binding", failed["revision"], "--cursor", 0, "--expected", "new", error="binding")
        check(not blocked["evidence"] and blocked["cursor"] == 0, "blocked discovery")


def transport(home, scratch):
    # Independent fixtures. No Drive selection in either applicant workspace.
    import handoff
    import storage
    root = scratch / "drive-demo"
    user = call("onboard", "create", root, "--no-cv")
    client = (root, user["workspace"], "local-a")
    grant = connect(client, "drive", "readback")
    cmd = ("provider", *client, "drive", "readback", "one", "attempt", "--permit",
           "--binding", grant["revision"])
    ok = call(*cmd, "--cursor", 0, "--expected", "new")
    failed = call(*cmd, "--cursor", ok["cursor"], "--expected", ok["revision"],
                  "--simulate", "changed-bytes", error="changed-bytes")
    check(ok["cursor"] == 1 and failed["cursor"] == 1, "Drive byte mismatch")
    sender, receiver = storage.Store(scratch / "sender"), storage.Store(scratch / "receiver")
    key = "3" * 32
    graph = read(home / "north-graph.json")
    rev = sender.save(key, "new", graph)
    bundle, receipt = scratch / "bundle", scratch / "receipt"
    sha = handoff.prepare(sender, key, rev, receiver.endpoint(), bundle)
    code = handoff.release(sender, bundle, sha, receipt)
    check(handoff.accept(receiver, bundle, sha, receipt, code, "new") == rev
          and receiver.read(key) == sender.read(key), "handoff fidelity")
    try:
        sender.save(key, rev, graph)
    except storage.StorageError:
        return
    raise ValueError("sender still writable")


def graph_fixture(skill, home, school):
    data = read(skill / "tests/fixtures/research-example.json")
    rows = data["records"]
    rows["uni"]["name"] = SCHOOLS[school]
    rows["source"]["url"] = rows["visit"]["resolved"] = f"https://{school}.example.org/lab"
    rows["due"] = dict(rows["opening"], predicate="deadline", value="2027-01-31")
    rows["ad"]["passage"] += " Applications close January 31, 2027."
    if school == "south":
        rows["branch"].update(status="checked", gap=None, cursor=None)
        rows["run1"]["queue"] = []
    write(home / (school + "-graph.json"), data)


def snapshot(home, out, user):
    case = pins(home / "owner", user)
    rows = call("case", "list", *case)["cases"]
    check(len(rows) == 2 and len({r["run"] for r in rows}) == 2, "separate runs")
    for row in rows:
        path = out / (row["institution"] + ".json")
        call("case", "resume", *case, row["institution"], row["revision"], row["epoch"], path)
        work = read(path)
        school = next(name for name, label in SCHOOLS.items() if label == work["name"])
        pending = school == "north"
        check(work["findings"] == {school: school.title() + " directory note"}
              and work["queue"] == (["directory"] if pending else [])
              and work["cursors"] == ({"directory": "page2"} if pending else {})
              and work["stale"] == (["north"] if pending else [])
              and len(work["history"]) == 2 and work["history"][-1]["revision"] == row["revision"],
              "restored findings, queue, history or stale assessment")
    portfolio = out / "portfolio.json"
    call("case", "portfolio", *case, portfolio)
    call("panel", portfolio, portfolio.with_suffix(".html"))
    projected = read(portfolio)
    check([x["revision"] for x in projected["universities"]] == [r["revision"] for r in rows]
          and [x["findings"][0]["stale"] for x in projected["universities"]] == [True, False],
          "portfolio revision or stale flags")
    dossiers = {}
    for school in SCHOOLS:
        target = out / (school + ".json")
        call("dossier", "--evidence", home / (school + "-graph.json"), target)
        call("panel", target, target.with_suffix(".html"))
        doc = read(target)
        check(doc["name"] == SCHOOLS[school] and doc["unfinished"] == (school == "north")
              and doc["calls"][0]["state"] == "uncertain", "evidence and dates")
        dossiers[school] = doc["revision"]
    health = out / "health.json"
    call("health", case[0], case[1], "local-a", health)
    call("panel", health, health.with_suffix(".html"))
    doc = read(health)
    services = {r["service"]: r["observed"] for r in doc["services"]}
    check(services["drive"] == "visible" and services["firecrawl"] == "revoked"
          and services["openalex"] == "signed-out" and doc["synthetic"]
          and not (doc["live_access"] or doc["ceiling_usd"] or doc["top_up"])
          and all(r["readiness"] == "blocked" for r in doc["services"]), "simulation boundaries")
    return dict(cases=rows, portfolio=projected["revision"], dossiers=dossiers, services=services)


def setup(skill, home, scratch):
    root = home / "owner"
    user = enroll(root, scratch)
    case = pins(root, user)
    failures((root, user["workspace"], "local-a"))
    saved = [checkpoint(case, name, scratch) for name in SCHOOLS]
    check(call("case", "list", *case)["cases"] == saved and saved[0]["stale"] == 0,
          "interruption recovery")
    user.update(profile(root, user, "decide", "--reject", "coding"))
    call("case", "list", *case, error="conflict")
    other = home / "other"
    second = call("onboard", "create", other, "--no-cv")
    call("case", "list", other, *pins(root, user)[1:], error="conflict")
    for school in SCHOOLS:
        graph_fixture(skill, home, school)
    transport(home, scratch)
    return user, second


def inventory(home):
    files = {}
    for path in home.rglob("*"):
        check(not path.is_symlink(), "unexpected link")
        if not path.is_dir():
            check(path.is_file() and path.stat().st_nlink == 1, "unexpected file")
            files[str(path.relative_to(home))] = digest(path)
    return files


def observe(home, out, users):
    for name, user in zip(("owner", "other"), users):
        root = home / name
        current = call("onboard", "reopen", root, user["workspace"], user["revision"])
        check(current["profile"] == user["profile"] and current["automation"] == OFF, "onboarding")
        if name == "owner":
            approved = out / "approved-current.json"
            profile(root, current, "export", "approved", approved)
            check(set(read(approved)["facts"]) == {"mapping"}, "approved facts on reopen")
        else:
            check(not current["sources"] and not current["facts"]
                  and not call("case", "list", *pins(root, current))["cases"], "second user")
    return snapshot(home, out, users[0])


def phase(skill, home, pin, trusted):
    # An isolated interpreter, standard library and only the verified package at runtime.
    sys.path.insert(0, str(skill / "scripts"))
    os.umask(0o077)
    proof = home / "proof.json"
    check(not proof.is_symlink(), "unexpected proof link")
    with patch("socket.socket", side_effect=RuntimeError("network disabled")) as network:
        resources = call("resources")
        check(resources["source_sha"] == pin["revision"] and resources["plugin_version"] == pin["version"],
              "runtime pin")
        scratch = Path.cwd()
        if not trusted:
            users = setup(skill, home, scratch)
            observed = observe(home, home, users)
            checks = ["selected-approval", "stale-writer-refused", "interrupted-publication",
                      "profile-change", "second-user-isolated", "blocked-provider-attempts",
                      "simulated-drive-readback-and-mismatch", "local-handoff-and-frozen-sender"]
            write(proof, dict(pin=pin, users=users, observed=observed, files=inventory(home), checks=checks))
        else:
            check(digest(proof) == trusted, "proof digest")
            record = read(proof)
            checks = record["checks"]
            expected = {**record["files"], "proof.json": trusted}
            check(record["pin"] == pin and inventory(home) == expected, "retained inputs")
            observed = observe(home, scratch, record["users"])
            check(observed == record["observed"], "reopened revisions")
            for name in (*SCHOOLS, "1" * 32, "2" * 32, "approved-current"):
                for suffix in ([".json", ".html"] if name in SCHOOLS else [".json"]):
                    file = name + suffix
                    check(digest(scratch / file) == expected[file], "recreated export")
            # Portfolio dates and health timestamps change when an export is rebuilt.
            for name in ("portfolio", "health"):
                file = name + ".json"
                old, new = read(home / file), read(scratch / file)
                for view in (old, new):
                    view.pop("asOf")
                    if name == "health":
                        view.pop("revision")
                check(old == new, "recreated " + name)
            check(inventory(home) == expected, "resume changed retained files")
        network.assert_not_called()
    return dict(proof_sha256=digest(proof), setup_checks=checks, **observed)


def run(args, home):
    import build_plugin as plugin
    package = plugin.no_links(args.package)
    home = plugin.no_links(home)
    check(os.name == "posix" and re.fullmatch("[0-9a-f]{40}", args.revision), "POSIX and full SHA required")
    check(package.is_dir() and not home.is_relative_to(package) and not package.is_relative_to(home),
          "separate package and fixture directories required")
    for root in (home, package):
        check(".git" not in root.parts and not any(
            (p / ".git").is_file() or (p / ".git/HEAD").exists() for p in (root, *root.parents)),
              "choose paths outside Git")
    pin = dict(revision=args.revision, version=plugin.VERSION, inventory_sha256=args.inventory_sha256)
    trusted = args.proof_sha256
    check((args.resume is None and trusted is None)
          or (args.resume and trusted and re.fullmatch("[0-9a-f]{64}", trusted)), "resume needs proof digest")
    if args.output:
        plugin.verify(package, args.revision, args.inventory_sha256)
        home.mkdir(mode=0o700)
    check(home.stat().st_uid == os.geteuid() and home.stat().st_mode & 0o777 == 0o700, "private directory required")
    worker = ('import runpy, sys, json, pathlib; '
              'phase = runpy.run_path(sys.argv[1])["phase"]; '
              'print(json.dumps(phase(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), '
              'json.loads(sys.argv[4]), sys.argv[5])))')
    for step in (["resume"] if args.resume else ["setup", "resume"]):
        count = plugin.verify(package, args.revision, args.inventory_sha256)
        with tempfile.TemporaryDirectory() as tmp:
            child = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", worker, Path(__file__).resolve(),
                                    package / plugin.SKILL, home, json.dumps(pin), trusted or ""],
                                   env=dict(HOME=tmp, PATH=tmp, TMPDIR=tmp), cwd=tmp, stdout=subprocess.PIPE,
                                   check=True)
            result = json.loads(child.stdout)
            trusted = result["proof_sha256"]
    plugin.verify(package, args.revision, args.inventory_sha256)
    return dict(schema="aois-walkthrough/1", **pin, **result, files_verified=count,
                utc=datetime.now(timezone.utc).isoformat(), system=platform.system(), python=platform.python_version(),
                setup="prior" if args.resume else "passed", fresh_process="passed", storage="local",
                synthetic=True, live_access=False, automation=OFF, installation="not-tested",
                chat_activation="not-tested", browser="separate", other_clients="not-tested")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--inventory-sha256", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path)
    mode.add_argument("--resume", type=Path)
    parser.add_argument("--proof-sha256")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(run(args, args.output or args.resume or Path(tmp)), indent=2))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
