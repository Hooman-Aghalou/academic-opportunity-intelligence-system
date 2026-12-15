import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import aois, readiness as rd
from test_aois import config


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.settings = self.root / "settings.json"
        self.settings.write_text(json.dumps(config()), encoding="utf-8")
        location = patch.object(rd, "location", return_value=self.settings)
        location.start()
        self.addCleanup(location.stop)

    def invoke(self, surface="local-a"):
        output = io.StringIO()
        folder = self.root / "outputs"
        with patch("sys.argv", ["aois", "doctor", "--offline", "--surface", surface,
                                "--private-root", str(folder)]), contextlib.redirect_stdout(output):
            code = aois.main()
        path, = folder.glob("i01-*/report.json")
        raw = path.read_text(encoding="utf-8")
        self.assertNotIn(str(self.root), raw + output.getvalue())
        self.assertNotIn("synthetic_root", raw + output.getvalue())
        return code, json.loads(raw), output.getvalue()

    def test_offline_matrix(self):
        with patch("socket.socket", side_effect=AssertionError), \
                patch("socket.getaddrinfo", side_effect=AssertionError), \
                patch("subprocess.run") as git:
            git.return_value.stdout = b"a" * 40 + b"\n"
            code, result, _ = self.invoke("local-b")
            git.assert_called_once()
            self.assertEqual(git.call_args.args[0], ["git", "-C", str(rd.ROOT),
                                                      "rev-parse", "--verify", "HEAD"])
        self.assertEqual(code, 0)
        self.assertEqual(result["head"], "a" * 40)
        self.assertEqual(len(result["rows"]), 4 * len(rd.FOLLOW_UP))
        for row in result["rows"]:
            self.assertIn(row["status"], rd.STATES)
            if row["surface"] != "local-b" or row["operation"] in (
                    "drive-save", "search-fetch", "openalex", "scheduler-list",
                    "instructions-auto", "skill-auto", "manual-load", "browser-render"):
                self.assertIn(row["status"], ("not-tested", "not-applicable"))
                self.assertIsNone(row["observed_utc"])
            if row["status"] in ("failed", "blocked", "not-tested"):
                self.assertTrue(row["next_action"])

    def test_unknown_revision_and_missing_browser(self):
        with patch("subprocess.run", side_effect=FileNotFoundError), \
                patch("shutil.which", return_value=None):
            code, result, _ = self.invoke()
        self.assertEqual(code, 1)
        self.assertEqual(result["head"], "unknown")
        blocked = {r["operation"] for r in result["rows"] if r["status"] == "blocked"}
        self.assertEqual(blocked, {"repository", "browser-discovery"})

    def test_malformed_config_and_redaction(self):
        self.settings.write_text("invalid SECRET_FOR_TEST_ONLY")
        with patch.object(rd, "read_revision", side_effect=OSError("SECRET_FOR_TEST_ONLY")):
            code, result, output = self.invoke()
        self.assertEqual(code, 1)
        self.assertNotIn("SECRET_FOR_TEST_ONLY", json.dumps(result) + output)
        self.assertIn("config", output)
        self.assertIn("repository", output)

    def test_missing_and_wrong_config(self):
        self.settings.unlink()
        self.assertEqual(rd.observe(rd.configuration)[0], "blocked")
        self.settings.write_text(json.dumps(dict(config(), drive=[])))
        self.assertEqual(rd.observe(rd.configuration)[0], "failed")

    def test_missing_resources(self):
        with patch.object(rd, "ROOT", self.root):
            with self.assertRaises(FileNotFoundError):
                rd.resource("AGENTS.md", ["AOIS"])
        with patch.object(rd, "FIXTURES", self.root):
            with self.assertRaises(FileNotFoundError):
                rd.verify_probe(self.root)

    def test_cannot_impersonate_web(self):
        with self.assertRaises(ValueError):
            rd.run("dot-cloud", self.root)

    def test_private_root_boundaries(self):
        for path in [rd.ROOT, rd.ROOT / "subdir", rd.ROOT / "a" / ".." / "b"]:
            with self.assertRaises(ValueError):
                rd.run("local-a", path)
        with self.assertRaises(ValueError):
            rd.run("local-a", Path(self.root.anchor))
        link = self.root / "link"
        try:
            link.symlink_to(rd.ROOT, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks not available")
        with self.assertRaises(ValueError):
            rd.run("local-a", link / "subdir")

    def test_probe_restore_and_refusal(self):
        rd.immutable_probe(self.root)
        rd.recover(self.root)
        for name in rd.PROBES[:2]:
            self.assertEqual((self.root / ("restored-" + name)).read_bytes(),
                             (rd.FIXTURES / name).read_bytes())
        with self.assertRaises(FileExistsError):
            rd.immutable_probe(self.root)
        rd.verify_probe(self.root)
        (self.root / rd.PROBES[1]).write_bytes(b"truncated")
        with self.assertRaises(ValueError):
            rd.verify_probe(self.root)
        with self.assertRaises(ValueError):
            rd.recover(self.root)

    def test_repeated_runs_preserve_evidence(self):
        with patch.object(rd, "read_revision", return_value="b" * 40), \
                contextlib.redirect_stdout(io.StringIO()):
            for _ in range(2):
                self.assertEqual(rd.run("local-a", self.root), 0)
        self.assertEqual(len(list(self.root.glob("i01-*/report.json"))), 2)

    def test_missing_runtime_or_sensitive_error(self):
        with patch.object(rd.sys, "version_info", (3, 9, 0)):
            self.assertEqual(rd.observe(rd.python_version)[0], "failed")
        for message in ("token=FAKE", "api_key=FAKE", "Bearer FAKE"):
            def unavailable():
                raise PermissionError(message)
            status, evidence = rd.observe(unavailable)
            self.assertEqual(status, "blocked")
            self.assertNotIn("FAKE", evidence)

    def test_manifest_cannot_select_outside_file(self):
        (self.root / "SHA256SUMS").write_text("a" * 64 + "  ../outside")
        with patch.object(rd, "FIXTURES", self.root):
            with self.assertRaises(ValueError):
                rd.manifest()


if __name__ == "__main__":
    unittest.main()
