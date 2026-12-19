"""Synthetic parity checks in separate processes, with no plugin installation."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from scripts import aois, build_plugin as plugin, operations
from test_aois import config
from test_plugin import PluginFixture


class PythonInterface(unittest.TestCase):
    def test_return_only_and_redaction(self):
        log = StringIO()
        with redirect_stdout(log), redirect_stderr(log), patch("socket.socket", side_effect=AssertionError):
            for args in ([], None, ["--help"], ["plan", "--help"], ["private-canary"]):
                response = aois.operate(args)
                self.assertEqual(response["error"], {"code": "usage"})
                self.assertIsNone(response["operation"])
                self.assertNotIn("private-canary", json.dumps(response))
            with patch.dict(operations.HANDLERS, status=Mock(
                    side_effect=RuntimeError("private-canary"))):
                response = aois.operate(["status"])
                self.assertEqual(response["error"], {"code": "failed"})
                self.assertNotIn("private-canary", json.dumps(response))
        self.assertEqual(log.getvalue(), "")


class Parity(PluginFixture):
    def setUp(self):
        super().setUp()
        self.build()
        self.package = self.root / "extracted"
        with ZipFile(self.zip) as archive:
            archive.extractall(self.package)
        self.prepare()

    def prepare(self):
        self.skill = self.package / plugin.SKILL
        self.work = self.root / "private-canary"
        self.work.mkdir(mode=0o700)
        for src, dst in (("readiness/aois-i01-r1.json", "panel.json"),
                         ("interests-example.json", "terms.json"), ("research-example.json", "graph.json")):
            shutil.copyfile(self.skill / "tests/fixtures" / src, self.work / dst)
        (self.work / "config.json").write_text(json.dumps(config()), encoding="utf-8")
        (self.work / "bad.json").write_text('{"private-canary":true}', encoding="utf-8")

    def invoke(self, packaged, *args, error=None, api=False, text_error=None):
        root = self.skill if packaged else self.repo
        home = str(self.work)
        env = dict(PATH=home if packaged else str(Path(shutil.which("git")).parent),
                   HOME=home, USERPROFILE=home, XDG_CONFIG_HOME=home, APPDATA=home, PYTHONNOUSERSITE="1")
        if "SYSTEMROOT" in os.environ:
            env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        cmd = [root / "scripts/aois.py", "--json"]
        if text_error is not None:
            cmd = [root / "scripts/aois.py"]
        elif api:
            # Import the real package in a clean interpreter with no source tree on sys.path.
            cmd = ["-I", "-c", "import json, sys; sys.path.insert(0,sys.argv[1]); "
                   "from scripts import aois; print(json.dumps(aois.operate(sys.argv[2:])))", root]
        proc = subprocess.run([sys.executable, "-B", *cmd, *args], env=env, cwd=self.work,
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.stderr, "")
        if text_error is not None:
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(proc.stdout, text_error + "\n")
            return
        for secret in ("private-canary", "synthetic_root", str(self.root), "Traceback"):
            self.assertNotIn(secret, proc.stdout)
        self.assertEqual(proc.returncode, 0 if api or not error else 2 if error == "usage" else 1, proc.stdout)
        response = json.loads(proc.stdout)
        self.assertEqual(response["schema"], "aois-operation/1")
        self.assertEqual(response.pop("mode"), "packaged" if packaged else "manual")
        self.assertEqual(response["ok"], error is None, response)
        self.assertEqual(response["error"], {"code": error} if error else None)
        self.assertTrue(response["next_steps"])
        return response

    def both(self, *args, error=None):
        manual = self.invoke(False, *args, error=error)
        self.assertEqual(manual, self.invoke(True, *args, error=error))
        return manual["result"]

    @unittest.skipUnless(os.name == "posix", "Owner-only POSIX files")
    def test_dossier(self):
        for options in ([], ["--evidence"]):
            self.dossier_roundtrip(options)

    def dossier_roundtrip(self, options):
        source = self.work / "graph.json"
        source.chmod(0o600)
        views = []
        for mode in (False, True):
            snapshot = self.work / f"view-{mode}-{len(options)}.json"
            html = snapshot.with_suffix(".html")
            result = self.invoke(mode, "dossier", *options, source, snapshot)["result"]
            self.invoke(mode, "panel", snapshot, html, api=True)
            self.assertIn(result["revision"].encode(), html.read_bytes())
            views.append((snapshot.read_bytes(), html.read_bytes()))
        self.assertEqual(*views)

    @unittest.skipUnless(os.name == "posix", "Local cases check POSIX ownership")
    def test_case_continuity(self):
        root = str(self.work / "owner")
        user = self.invoke(True, "onboard", "create", root, "--no-cv")["result"]
        pins = [root, user["workspace"], user["profile"], user["revision"]]
        self.assertEqual(self.both("case", "list", *pins)["cases"], [])
        rows = []
        label = self.work / "label.txt"
        label.write_text("private-canary", encoding="utf-8")
        label.chmod(0o600)
        for mode, key in ((False, "1" * 32), (True, "2" * 32)):
            row = self.invoke(mode, "case", "create", *pins, key, "--name-file", label)["result"]
            args = [*pins, key, row["revision"], "0"]
            path = self.work / key
            self.invoke(not mode, "case", "resume", *args, path, api=True)
            doc = json.loads(path.read_bytes())
            doc.update(findings={"lead": key}, queue=["p"] if mode else [],
                       cursors={"p": "page two"} if mode else {})
            path.write_text(json.dumps(doc))
            saved = self.invoke(mode, "case", "save", *args, path)["result"]
            rows.append(saved)
            self.both("case", "save", *args, path, error="conflict")
        self.assertEqual(self.both("case", "list", *pins)["cases"], rows)
        views = []
        for mode in (False, True):
            snapshot = self.work / f"portfolio-{mode}.json"
            html = snapshot.with_suffix(".html")
            result = self.invoke(mode, "case", "portfolio", *pins, snapshot)["result"]
            self.assertEqual(result["universities"], 2)
            self.invoke(mode, "panel", snapshot, html, api=True)
            views.append(html.read_bytes())
            self.assertIn(b"private-canary", views[-1])
            self.assertNotIn(b"page two", views[-1])
        self.assertEqual(*views)
        for row in rows:
            outputs = []
            for mode in (False, True):
                path = self.work / (row["institution"] + str(mode))
                self.invoke(mode, "case", "resume", *pins, row["institution"], row["revision"], "0", path)
                outputs.append(path.read_bytes())
            self.assertEqual(*outputs)
            state = json.loads(outputs[0])
            self.assertEqual(state["findings"]["lead"], row["institution"])
            self.assertEqual(state["cursors"], {"p": "page two"} if row == rows[1] else {})
            self.assertEqual(len(state["history"]), 2)

    @unittest.skipUnless(os.name == "posix", "Local settings check POSIX ownership")
    def test_provider(self):
        root = str(self.work / "owner")
        user = self.invoke(True, "onboard", "create", root, "--no-cv")["result"]
        args = [root, user["workspace"], "local-b", "openalex"]
        selected = self.invoke(False, "connections", *args, "select", "alpha", "works",
                               "--expected", "new")["result"]
        grant = self.invoke(True, "connections", *args, "authorize", "--consent", selected["account"],
                            "--expected", selected["revision"], api=True)["result"]
        verified = self.invoke(False, "connections", *args, "verify", "works",
                               "--expected", grant["revision"])["result"]
        base = ["provider", *args, "works", "one"]
        self.assertEqual(self.both(*base, "status")["revision"], "new")
        attempt = [*base, "attempt", "--binding", verified["revision"], "--permit"]
        page = self.invoke(True, *attempt, "--expected", "new", "--cursor", "0", api=True)["result"]
        self.assertEqual(self.both(*base, "status"), page)
        retry = [*attempt, "--expected", page["revision"], "--cursor", "1"]
        failed = self.invoke(False, *retry, "--simulate", "timeout", error="timeout")["result"]
        self.assertEqual(self.both(*base, "status")["pending"], [1, 2])
        self.invoke(True, *retry, error="conflict")
        resumed = self.invoke(True, *attempt, "--expected", failed["revision"], "--cursor", "1")["result"]
        self.assertEqual(self.both(*base, "status"), resumed)
        self.assertEqual(resumed["remaining"], 1)
        for mode in (False, True):
            output = self.work / f"health-{mode}.json"
            self.invoke(mode, "health", *args[:3], output)
            health = json.loads(output.read_bytes())
            self.assertEqual(health["services"][2]["allowance"], "insufficient")
            self.invoke(not mode, "panel", output, output.with_suffix(".html"))

    @unittest.skipUnless(os.name == "posix", "Local settings check POSIX ownership")
    def test_connections(self):
        root = str(self.work / "owner")
        user = self.invoke(True, "onboard", "create", root, "--no-cv")["result"]
        args = ["connections", root, user["workspace"], "dot-cloud", "native"]
        self.assertFalse(self.both(*args, "status")["authorized"])
        selected = self.invoke(False, *args, "select", "beta", "search", "--expected", "new")["result"]
        self.assertEqual(self.both(*args, "status"), selected)
        self.assertEqual(selected["selected"], "beta")
        grant = self.invoke(True, *args, "authorize", "--consent", selected["account"],
                            "--expected", selected["revision"], api=True)["result"]
        checked = self.invoke(False, *args, "verify", "search", "--expected", grant["revision"])["result"]
        self.assertTrue(checked["verified"])
        self.assertEqual(self.both(*args, "status"), checked)
        denied = self.invoke(True, *args, "verify", "search", "--expected", checked["revision"],
                             "--simulate", "revoked", error="revoked")["result"]
        self.assertFalse(denied["authorized"])
        self.assertEqual(self.both(*args, "status"), denied)
        self.both(*args, "select", "private-canary", "search", "--expected", "new", error="usage")
        self.invoke(True, "setup", "config.json")
        self.invoke(False, "panel", "panel.json", "report.html")
        self.invoke(True, "profile", "--root", str(Path(root) / "profiles"), "export",
                    user["profile"], "review", "--expected", user["revision"], "review.html")
        for path in [*self.package.rglob("*"), *Path(root).glob(".synthetic-*"),
                     *self.work.glob("*.html"), *self.work.glob("aois/*.json")]:
            if path.is_file():
                for marker in (b"fixture-credential-do-not-copy", self.canary, b"private-canary"):
                    self.assertNotIn(marker, path.read_bytes())

    @unittest.skipUnless(os.name == "posix", "Guided setup checks POSIX ownership")
    def test_guided_onboarding(self):
        source = self.work / "summary.txt"
        source.write_text("private-canary", encoding="utf-8")
        source.chmod(0o644)

        def observed(packaged, *args, api=False):
            result = self.invoke(packaged, *args, api=api)["result"]
            visible = result.pop("pdf_reader")
            if packaged:
                self.assertFalse(visible)
            return result

        for mode in (False, True):
            root = self.work / str(mode)
            start = ["onboard", "create", str(root)]
            args = ["--source", str(source)] if mode else ["--no-cv"]
            created = observed(mode, *start, *args)
            self.assertEqual(created["sources"], int(mode))
            self.assertFalse(created["approved"])
            self.assertFalse(created["automation"]["checks"])
            self.assertFalse(created["automation"]["notifications"])
            self.assertFalse(created["automation"]["reminders"])
            self.both(*start, *args, error="exists")
            reopen = ["onboard", "reopen", str(root), created["workspace"]]
            self.assertEqual(observed(not mode, *reopen, created["revision"]), created)
            self.assertEqual(observed(True, *reopen, api=True), created)
            profile = ["profile", "--root", str(root / "profiles")]
            updated = self.invoke(not mode, *profile, "intake", "--id", created["profile"],
                                  "--expected", created["revision"], "--source", str(source))["result"]
            self.both(*reopen, created["revision"], error="conflict")
            current = observed(True, *reopen, updated["revision"])
            self.assertEqual(current, observed(False, *reopen, updated["revision"]))
            self.assertEqual(current["profile"], created["profile"])
            self.assertEqual(current["revision"], updated["revision"])
            self.assertTrue((root / "profiles" / created["profile"] / (created["revision"] + ".json")).exists())
        self.invoke(True, "onboard", "create", str(self.package / "new"), "--no-cv", error="permission")

    @unittest.skipUnless(os.name == "posix", "Guided setup checks POSIX ownership")
    def test_damaged_checkout_rejected_before_intake(self):
        checkout = self.work / "checkout"
        checkout.mkdir(mode=0o700)
        subprocess.run(["git", "init", "-q", str(checkout)], check=True)
        head = checkout / ".git/HEAD"
        saved = head.with_name("saved-head")
        summary = self.work / "summary.txt"
        summary.write_text("private-canary", encoding="utf-8")
        summary.chmod(0o600)
        target = checkout / "workspace"
        head.rename(saved)
        try:
            self.both("onboard", "create", str(target), "--source", str(summary), error="permission")
            self.assertFalse(target.exists())
            summary.rename(checkout / summary.name)
            self.both("onboard", "create", str(self.work / "external"),
                      "--source", str(checkout / summary.name), error="permission")
            self.assertFalse((self.work / "external").exists())
            (checkout / summary.name).rename(summary)
        finally:
            saved.rename(head)
        self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"], cwd=checkout), b"")

    def test_legacy_text_errors(self):
        store = ["store", "--root", "cases"]
        case = self.invoke(False, *store, "new", "graph.json")["result"]
        stale = [*store, "save", case["institution"], "graph.json", "--expected", "0" * 64]
        for mode in (False, True):
            for args, message, code in (
                (stale, "AOIS storage: Stale revision. Read the current manifest before retrying.", "conflict"),
                (["handoff", "--root", "cases", "status", "bad"], "AOIS handoff: Use a full generated ID.", "storage"),
                (["validate", "bad.json"], "Invalid research graph (schema).", "invalid_graph"),
            ):
                with self.subTest(packaged=mode, command=args[0]):
                    self.invoke(mode, *args, text_error=message)
                    self.assertEqual(self.invoke(mode, *args, error=code),
                                     self.invoke(mode, *args, error=code, api=True))

    def test_resources_settings_and_python(self):
        manual = self.invoke(False, "resources")["result"]
        packaged = self.invoke(True, "resources")["result"]
        self.assertEqual(packaged.pop("plugin_version"), plugin.VERSION)
        self.assertIsNone(manual.pop("plugin_version"))
        self.assertEqual(manual, packaged)
        self.assertEqual(packaged["source_sha"], self.sha)
        self.assertEqual(packaged["versions"]["policy"], "2.1")
        for name, digest in packaged["sha256"].items():
            self.assertEqual(digest, sha256((self.repo / name).read_bytes()).hexdigest())
        args = ["sources", "--offline", "--country", "no"]
        expected = aois.operate(args)
        expected.pop("mode")
        for packaged in (False, True):
            for api in (False, True):
                self.assertEqual(expected, self.invoke(packaged, *args, api=api))
                self.invoke(packaged, "private-canary", api=api, error="usage")
        self.assertEqual(self.both("setup", "config.json"), self.both("status"))
        self.assertFalse(any(self.both("status")["automation"].values()))
        bad = config()
        bad["automation"]["checks"] = True
        (self.work / "bad.json").write_text(json.dumps(bad))
        self.both("setup", "bad.json", error="invalid_input")
        self.both("status")
        plugin.verify(self.package, self.sha, self.trusted)

    def test_private_diagnostics(self):
        # The synthetic manual fixture has a placeholder AGENTS.md. Check only common probes.
        settings = self.work / "aois/aois.private.json"
        settings.parent.mkdir()
        settings.write_text("private-canary")
        for mode in (False, True):
            result = self.invoke(mode, "doctor", "--offline", "--surface", "local-a",
                                 "--private-root", "reports", error="readiness")["result"]
            self.assertIn("config", result["issues"])
            raw = (self.work / "reports" / result["run_id"] / "report.json").read_text()
            self.assertNotIn("private-canary", raw)
            self.assertNotIn(str(self.root), raw)
            report = json.loads(raw)
            self.assertEqual(report["head"], self.sha)
            statuses = {row["operation"]: row["status"] for row in report["rows"]
                        if row["surface"] == "local-a"}
            self.assertEqual(statuses["repository"], "not-applicable" if mode else "passed")
            self.assertEqual(statuses["restore"], "passed")
            self.assertEqual(statuses["config"], "failed")
            self.assertEqual(statuses["drive-save"], "not-tested")

    def test_planning_validation_and_views(self):
        self.assertTrue(self.both("validate", "graph.json")["valid"])
        self.both("validate", "bad.json", error="invalid_graph")
        self.both("panel", "bad.json", "refused.html", error="invalid_input")
        self.assertFalse((self.work / "refused.html").exists())
        start = ["plan", "--offline", "start", "--country", "no", "--budget", "2",
                 "--institution", "private-canary", "terms.json"]
        for args, output in ((["panel", "panel.json"], "view.html"),
                             (["expand", "terms.json"], "terms-out.json"),
                             (["sources", "--offline", "--country", "no", "--output"], "ledger.json"),
                             (start, "plan.json")):
            with self.subTest(output=output):
                result = self.invoke(False, *args, output)
                self.assertEqual(result, self.invoke(True, *args, "second-" + output))
                original = (self.work / output).read_bytes()
                self.assertEqual(original, (self.work / ("second-" + output)).read_bytes())
                self.both(*args, output, error="exists")
                self.assertEqual(original, (self.work / output).read_bytes())
        self.assertEqual(result["result"]["requests"], 0)
        resume = ["plan", "--offline", "resume", "plan.json", "--budget", "3", "--expected"]
        self.both(*resume, "0" * 64, "refused.json", error="conflict")
        self.assertFalse((self.work / "refused.json").exists())
        rev = result["result"]["revision"]
        self.assertEqual(self.invoke(False, *resume, rev, "more.json"),
                         self.invoke(True, *resume, rev, "more2.json"))
        self.assertEqual((self.work / "more.json").read_bytes(), (self.work / "more2.json").read_bytes())

    def test_profile_review_and_stale_export(self):
        (self.work / "summary.txt").write_text("private-canary")
        args = ["profile", "--root", "profiles"]
        profile = self.invoke(True, *args, "intake", "--source", "summary.txt", api=True)["result"]
        key, rev = profile["profile"], profile["revision"]
        self.assertEqual(profile, self.both(*args, "status", key))
        self.assertEqual(profile["approved"], 0)
        export = [*args, "export", key, "review", "--expected"]
        self.both(*export, "0" * 64, "bad.html", error="conflict")
        self.assertFalse((self.work / "bad.html").exists())
        self.assertEqual(self.invoke(False, *export, rev, "first.html"),
                         self.invoke(True, *export, rev, "second.html"))
        self.assertEqual((self.work / "first.html").read_bytes(), (self.work / "second.html").read_bytes())
        self.both(*args, "decide", key, "--expected", rev, "--approve", "private-canary",
                  error="invalid_input")
        self.assertEqual(profile, self.both(*args, "status", key))

    def test_checkpoint_recovery_and_frozen_writer(self):
        store = ["store", "--root", "a"]
        saved = self.invoke(False, *store, "new", "graph.json")["result"]
        key, rev = saved["institution"], saved["revision"]
        self.assertEqual(saved, self.both(*store, "status", key))
        backup = [*store, "backup", key, "--revision", rev]
        self.assertEqual(self.invoke(True, *backup, "copy"), self.invoke(False, *backup, "copy2"))
        self.assertEqual(sha256((self.work / "copy").read_bytes()).hexdigest(), rev)
        self.assertEqual((self.work / "copy").read_bytes(), (self.work / "copy2").read_bytes())
        restore = [*store, "restore", key, "--expected", rev, "--revision", rev]
        self.both(*restore, "bad.json", error="storage")
        self.assertEqual(saved, self.both(*store, "status", key))
        restored = self.invoke(True, *restore, "copy")["result"]
        self.assertNotEqual(restored, saved)
        self.both(*restore, "copy", error="conflict")
        self.assertEqual(restored, self.both(*store, "status", key))
        rev = restored["revision"]
        src, dest = ["handoff", "--root", "a"], ["handoff", "--root", "b"]
        endpoint = self.both(*dest, "endpoint")["endpoint"]
        prepare = [*src, "prepare", "--key", key, "--expected", rev, "--to", endpoint]
        digest = self.invoke(True, *prepare, "bundle")["result"]["bundle_sha256"]
        self.assertEqual(self.both(*dest, "verify", "bundle", "--sha256", digest)["checkpoints"], 2)
        release = [*src, "release", "bundle", "--sha256", digest, "--receipt"]
        for mode, root in ((False, self.repo), (True, self.package)):
            self.invoke(mode, *release, root / "receipt", error="permission")
        self.both(*release, "copy", error="exists")
        self.both(*release, "a/receipt", error="storage")
        self.assertEqual(sha256((self.work / "copy").read_bytes()).hexdigest(), saved["revision"])
        self.assertEqual(self.both(*src, "status", key)["mode"], "active")
        proof = self.invoke(False, *release, "receipt")["result"]["receipt_sha256"]
        self.both(*store, "save", key, "--expected", rev, "graph.json", error="conflict")
        self.assertEqual(self.both(*src, "status", key)["mode"], "frozen")
        accepted = self.both(*dest, "accept", "bundle", "--sha256", digest, "--receipt", "receipt",
                             "--receipt-sha", proof, "--expected", "new")
        self.assertEqual(accepted["revision"], rev)
        self.assertEqual(self.both(*dest, "status", key)["mode"], "active")

    def test_permissions_and_redaction(self):
        self.both("sources", "--offline", "--country", "private-canary", error="usage")
        self.both("validate", "private-canary", error="missing")
        self.both("panel", "panel.json", self.repo / "private-canary.html", error="permission")
        if os.name == "posix":
            public = self.work / "public"
            public.mkdir()
            public.chmod(0o755)
            self.both("store", "--root", public, "init", error="storage")
            self.assertFalse(list(public.iterdir()))
        for mode, root in ((False, self.repo), (True, self.package)):
            target = root / "private-canary.html"
            self.invoke(mode, "panel", "panel.json", target, error="permission")
            self.assertFalse(target.exists())
            self.invoke(mode, "store", "--root", root / "bad", "init", error="permission")
            self.assertFalse((root / "bad").exists())
        plugin.verify(self.package, self.sha, self.trusted)

    def test_linked_output_and_git_boundary(self):
        target = self.work / "unexpected.html"
        link = self.work / "linked.html"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.both("panel", "panel.json", link, error="permission")
        self.assertFalse(target.exists())
        link.unlink()
        link.symlink_to(self.repo, target_is_directory=True)
        self.both("store", "--root", link / "unexpected", "init", error="permission")
        self.assertFalse((self.repo / "unexpected").exists())

    def test_corrupt_package_fails_before_writes(self):
        record = self.package / plugin.RECORD
        old = record.read_bytes()
        args = ["store", "--root", "never-created", "init"]
        for key in ("source_sha", "version"):
            data = json.loads(old)
            data[key] = "private-canary"
            record.write_bytes(plugin.encoded(data))
            self.invoke(True, *args, error="resources")
        record.write_bytes(old)
        for name in ("config/defaults.json", "panel/index.html", "scripts/operations.py"):
            path = self.skill / name
            original = path.read_bytes()
            path.write_bytes(b"private-canary")
            self.invoke(True, *args, error="resources")
            # A matching edit of the untrusted inventory must also fail.
            data = json.loads(old)
            data["sha256"][plugin.SKILL + name] = sha256(path.read_bytes()).hexdigest()
            record.write_bytes(plugin.encoded(data))
            self.invoke(True, *args, error="resources")
            path.write_bytes(original)
            record.write_bytes(old)
        self.assertFalse((self.work / "never-created").exists())
        plugin.verify(self.package, self.sha, self.trusted)
