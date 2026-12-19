"""I11.7 with an extracted, pinned synthetic build and no checkout available to the worker."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from zipfile import ZipFile

from test_plugin import PluginFixture


@unittest.skipUnless(os.name == "posix", "Local private workspaces require POSIX")
class Walkthrough(PluginFixture):
    def setUp(self):
        super().setUp()
        self.build()
        self.tree = self.root / "portable"
        with ZipFile(self.zip) as archive:
            self.assertFalse(any("walkthrough" in name for name in archive.namelist()))
            archive.extractall(self.tree)
        self.repo.rename(self.root / "source-unavailable")
        for script in ("walkthrough.py", "build_plugin.py"):
            shutil.copyfile(Path(__file__).resolve().parents[1] / "scripts" / script,
                            self.root / script)
        self.output = self.root / "retained"
        self.home = self.root / "isolated"
        self.home.mkdir()

    def invoke(self, *args, fail=False):
        command = [sys.executable, "-B", "walkthrough.py", self.tree, "--revision", self.sha,
                   "--inventory-sha256", self.trusted, *args]
        result = subprocess.run(command, cwd=self.root, env=dict(HOME=str(self.home), PATH=""),
                                capture_output=True, text=True)
        if fail:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_fresh_reopen_and_integrity(self):
        first = self.invoke("--output", self.output)
        self.assertEqual((first["revision"], first["inventory_sha256"]), (self.sha, self.trusted))
        self.assertEqual(first["fresh_process"], "passed")
        self.assertEqual(first["chat_activation"], "not-tested")
        self.assertFalse(first["live_access"])
        self.assertEqual([(c["pending"], c["stale"], c["revisions"]) for c in first["cases"]],
                         [(1, 1, 2), (0, 0, 2)])
        self.assertEqual(first["services"]["drive"], "visible")
        self.assertEqual(first["services"]["firecrawl"], "revoked")
        self.assertEqual(first["services"]["openalex"], "signed-out")
        self.assertEqual(len(set(first["dossiers"].values())), 2)
        self.invoke("--output", self.output, fail=True)
        self.invoke("--resume", self.output, fail=True)
        self.invoke("--resume", self.output, "--proof-sha256", "0" * 64, fail=True)
        resume = ["--resume", self.output, "--proof-sha256", first["proof_sha256"]]
        self.tree.rename(self.root / "old")
        with ZipFile(self.zip) as archive:
            archive.extractall(self.tree)
        again = self.invoke(*resume)
        for key in ("proof_sha256", "portfolio", "cases", "dossiers", "services"):
            self.assertEqual(first[key], again[key])
        (self.output / "portfolio.json").write_text("{}")
        self.invoke(*resume, fail=True)
        self.assertEqual((self.output / "portfolio.json").read_text(), "{}")

    def test_package_rejected_before_setup(self):
        self.invoke("--output", self.tree / "inside", fail=True)
        self.assertFalse((self.tree / "inside").exists())
        self.invoke("--revision", "0" * 40, "--output", self.output, fail=True)
        self.invoke("--inventory-sha256", "0" * 64, "--output", self.output, fail=True)
        (self.tree / "skills/aois/scripts/aois.py").write_text("raise SystemExit(0)")
        self.invoke("--output", self.output, fail=True)
        self.assertFalse(self.output.exists())
