"""Synthetic local onboarding. No real client settings or provider requests."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import aois, onboarding, storage


@unittest.skipUnless(os.name == "posix", "Guided setup checks POSIX ownership")
class Onboarding(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.root = self.parent / "private-canary"
        self.source = self.parent / "summary.txt"
        self.source.write_text("secret-canary", encoding="utf-8")
        self.source.chmod(0o644)

    def call(self, *args, error=None):
        reply = aois.operate(["onboard", *map(str, args)])
        for hidden in ("secret-canary", "private-canary", str(self.parent)):
            self.assertNotIn(hidden, json.dumps(reply))
        self.assertTrue(reply["next_steps"])
        if error:
            self.assertIsNone(reply["result"])
            self.assertEqual(reply["error"]["code"], error)
        else:
            self.assertTrue(reply["ok"], reply)
        return reply["result"]

    def start(self):
        return self.call("create", self.root, "--source", self.source)

    def test_concurrent_setup(self):
        with ThreadPoolExecutor(2) as pool:
            replies = list(pool.map(lambda _: aois.operate(
                ["onboard", "create", str(self.root), "--no-cv"]), range(2)))
        winner, = [r["result"] for r in replies if r["ok"]]
        self.assertEqual([r["error"]["code"] for r in replies if not r["ok"]], ["exists"])
        self.assertEqual(self.call("reopen", self.root), winner)

    def test_partial_and_uncertain_publication(self):
        with patch.object(aois, "create", side_effect=OSError):
            self.call("create", self.root, "--no-cv", error="unavailable")
        self.call("reopen", self.root, error="missing")
        self.call("create", self.root, "--no-cv", error="exists")
        self.assertEqual(len(list((self.root / "profiles").glob("*/manifest.json"))), 1)
        other = self.parent / "other"
        with patch.object(onboarding, "reopen", side_effect=OSError):
            self.call("create", other, "--no-cv", error="unavailable")
        self.assertEqual(self.call("reopen", other)["sources"], 0)

    def test_switched_and_ambiguous(self):
        one = self.start()
        other = self.parent / "other"
        two = self.call("create", other, "--no-cv")
        self.call("reopen", other, one["workspace"], error="conflict")
        self.call("reopen", self.root, one["workspace"], two["revision"], error="conflict")
        moved = self.parent / "moved"
        self.root.rename(moved)
        other.rename(self.root)
        self.call("reopen", self.root, error="conflict")
        self.call("reopen", moved, error="conflict")
        (self.root / "storage/.aois-endpoint").write_text(one["workspace"])
        self.call("reopen", self.root, error="conflict")
        self.root.rename(other)
        moved.rename(self.root)
        self.call("reopen", other, error="conflict")
        (self.root / "profiles/another").mkdir()
        self.call("reopen", self.root, error="conflict")

    def test_history_lock_and_permissions(self):
        result = self.start()
        folder = self.root / "profiles" / result["profile"]
        with storage.writer(folder):
            self.call("reopen", self.root, error="storage")
        for path in (self.root, folder.parent, folder, folder / "manifest.json",
                     self.root / ".aois-local", self.root / "storage/.aois-endpoint",
                     folder / "writer.lock", folder / (result["revision"] + ".json")):
            old = path.stat().st_mode
            path.chmod(old | 0o040)
            self.call("reopen", self.root, error="permission")
            path.chmod(old)
        with patch.object(os, "geteuid", return_value=999999):
            self.call("reopen", self.root, error="permission")
        self.assertEqual(self.call("reopen", self.root), result)
        (folder / "orphan.json").touch()
        self.call("reopen", self.root, error="conflict")
        (folder / "orphan.json").unlink()
        (folder / (result["revision"] + ".json")).write_bytes(b"secret-canary")
        self.call("reopen", self.root, error="invalid_input")

    def test_explicit_choice_and_unsafe_paths(self):
        self.call("create", self.root, error="usage")
        self.call("create", self.root, "--no-cv", "--source", self.source, error="usage")
        alias = self.parent / "alias"
        alias.symlink_to(self.parent)
        git = self.parent / "checkout/.git"
        git.mkdir(parents=True)
        (git / "HEAD").touch()
        for path in ("relative", self.parent / "../other", alias / "child", git / "child",
                     git.parent / "new", aois.ROOT / "child"):
            self.call("create", path, "--no-cv", error="permission")
        self.call("create", self.root, "--source", alias / self.source.name, error="permission")
        self.source.chmod(0o666)
        self.call("create", self.root, "--source", self.source, error="permission")
        self.source.chmod(0o400)
        self.assertEqual(self.start()["approved"], 0)
        self.assertEqual(self.source.read_text(), "secret-canary")

    def test_bad_input_then_cv(self):
        pdf = self.parent / "file.pdf"
        pdf.write_bytes(b"synthetic")
        pdf.chmod(0o600)
        with patch.dict(os.environ, PATH=str(self.parent)):
            self.call("create", self.root, "--source", pdf, error="pdf_reader")
        self.call("create", self.root, "--source", self.source, "--source", self.source,
                  error="invalid_input")
        self.assertFalse(self.root.exists())
        cv = self.parent / "file.docx"
        with ZipFile(cv, "w") as archive:
            archive.writestr("word/document.xml",
                             '<document xmlns="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                             '<body><p><t>secret-canary</t></p></body></document>')
        cv.chmod(0o600)
        result = self.call("create", self.root, "--source", cv)
        self.assertEqual((result["sources"], result["facts"], result["approved"]), (1, 0, 0))
