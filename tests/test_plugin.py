"""Synthetic packaging checks. No plugin registration, real configuration or network."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from scripts import build_plugin as plugin
from test_aois import config


class PluginTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "source"
        self.out = self.root / "private build"
        self.package = self.out / plugin.PLUGIN
        self.zip = self.out / (plugin.NAME + ".zip")
        for name in (plugin.SOURCE, *plugin.ASSETS, ".gitignore"):
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(plugin.ROOT / name, target)
        self.canary = b"synthetic-do-not-ship-458"
        for name in ("config/extra.json", "tests/fixtures/answers.json", "scripts/local.py",
                     ".agents/skills/aois/notes.txt", "panel/settings.json", "AGENTS.md"):
            (self.repo / name).write_bytes(self.canary)
        for key, value in (("GIT_CONFIG_GLOBAL", os.devnull), ("GIT_CONFIG_NOSYSTEM", "1")):
            env = patch.dict(os.environ, {key: value})
            env.start()
            self.addCleanup(env.stop)
        root = patch.object(plugin, "ROOT", self.repo)
        root.start()
        self.addCleanup(root.stop)
        plugin.git("init", "--quiet")
        self.commit()
        for name in (".env", "config.local.json", "runs/result.json", "private/aois.private.json",
                     "profiles/input.pdf", "config/credentials.json", "applications/state.json"):
            path = self.repo / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(self.canary)

    def commit(self):
        plugin.git("add", "-A")
        plugin.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                   "commit", "-qm", "Synthetic resources")
        self.sha = plugin.git("rev-parse", "HEAD").decode().strip()

    def build(self):
        result = plugin.build(self.out, self.sha)
        self.trusted = result["inventory_sha256"]
        return result

    def test_reproducible_isolated_marketplace_and_single_source(self):
        first = self.build()
        other = self.root / "second"
        self.assertEqual(first, plugin.build(other, self.sha))
        self.assertEqual(self.zip.read_bytes(), (other / self.zip.name).read_bytes())
        self.assertEqual(first["zip_sha256"], sha256(self.zip.read_bytes()).hexdigest())
        marketplace = json.loads((self.out / plugin.MARKET).read_bytes())
        entry, = marketplace["plugins"]
        self.assertEqual(entry["source"]["source"], "local")
        self.assertEqual(self.out / "marketplace" / entry["source"]["path"], self.package)
        self.assertEqual(entry["name"], "aois")
        manifest = json.loads((self.package / "plugin.json").read_bytes())
        self.assertEqual(manifest["name"], "aois")
        self.assertEqual(manifest["version"], first["version"])
        skill = self.package / manifest["skills"] / "aois" / "SKILL.md"
        text = skill.read_text(encoding="utf-8")
        self.assertIn(self.sha, text)
        self.assertIn(first["version"], text)
        self.assertIn("pdftotext", text)
        self.assertIn("View sample", text)
        authored = (self.repo / plugin.SOURCE).read_text(encoding="utf-8")
        self.assertIn("AGENTS.md", authored)
        self.assertTrue(text.endswith(authored.split("<!-- /manual-only -->")[1]))
        self.assertNotIn("AGENTS.md", text)
        self.assertNotIn("checkout", text)
        self.assertNotIn(".agents/", text)
        with ZipFile(self.zip) as archive:
            names = archive.namelist()
            self.assertEqual(names, sorted(set(names)))
            self.assertEqual(len(names), first["files_verified"])
            self.assertEqual([x for x in names if x.endswith("SKILL.md")], ["skills/aois/SKILL.md"])
            for name in names:
                self.assertNotRegex(name, r"(^|/)(\.|private/|profiles/|runs/|answers|AGENTS|test_)")
                self.assertNotIn(self.canary, archive.read(name))
                self.assertNotIn(str(self.root).encode(), archive.read(name))
                self.assertTrue(stat.S_ISREG(archive.getinfo(name).external_attr >> 16))
            self.assertEqual(json.loads(archive.read("skills/aois/config/defaults.json"))["plan"], "2.1")

    def test_extracted_cli_and_diagnostics_without_git(self):
        self.build()
        extracted = self.root / "extracted"
        with ZipFile(self.zip) as archive:
            archive.extractall(extracted)
        skill = extracted / "skills/aois"
        empty = self.root / "empty"
        empty.mkdir()
        local = self.root / "synthetic"
        settings = local / "aois/aois.private.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps(config()), encoding="utf-8")
        env = dict(PATH=str(empty), HOME=str(local), APPDATA=str(local), XDG_CONFIG_HOME=str(local),
                   PYTHONNOUSERSITE="1")
        if "SYSTEMROOT" in os.environ:
            env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]

        def cli(*args):
            result = subprocess.run([sys.executable, "-B", str(skill / "scripts/aois.py"), *args],
                                    cwd=empty, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            return result.stdout

        self.assertIn("20", cli("sources", "--offline", "--country", "no"))
        self.assertIn("2.1", cli("status"))
        cli("doctor", "--offline", "--surface", "local-a", "--private-root", str(local))
        report, = local.glob("i01-*/report.json")
        data = json.loads(report.read_bytes())
        self.assertEqual(data["head"], self.sha)
        rows = {r["operation"]: r["status"] for r in data["rows"] if r["surface"] == "local-a"}
        self.assertEqual(rows["skill-file"], "passed")
        self.assertEqual(rows["skill-auto"], "not-tested")
        self.assertEqual(rows["repository"], "not-applicable")
        self.assertEqual(rows["instructions-file"], "not-applicable")
        self.assertEqual(rows["browser-discovery"], "blocked")
        plugin.verify(extracted, self.sha, self.trusted)

    def test_unpinned_dirty_or_missing_source(self):
        for bad in ("HEAD", self.sha[:8], "0" * 40):
            with self.assertRaisesRegex(ValueError, "SHA"):
                plugin.build(self.out, bad)
        extra = self.repo / "untracked"
        extra.touch()
        with self.assertRaisesRegex(ValueError, "Dirty"):
            self.build()
        extra.unlink()
        (self.repo / "scripts/aois.py").unlink()
        with self.assertRaisesRegex(ValueError, "Dirty"):
            self.build()
        plugin.git("add", "-u")
        with self.assertRaisesRegex(ValueError, "Dirty"):
            self.build()
        self.commit()
        with self.assertRaisesRegex(ValueError, "scripts/aois.py"):
            self.build()
        self.assertFalse(self.out.exists())

    def test_refuse_output_collision_traversal_and_checkout(self):
        for path in (self.root, self.repo / "out", self.root / "a/../out", self.root / "missing/out"):
            with self.assertRaises(ValueError):
                plugin.build(path, self.sha)
        self.build()
        with self.assertRaisesRegex(ValueError, "fresh"):
            self.build()

    def test_refuse_links(self):
        redirect = self.root / "redirect"
        try:
            redirect.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "Symlink"):
            plugin.build(redirect / "out", self.sha)
        self.build()
        asset = self.package / "skills/aois/panel/index.html"
        src = self.repo / "panel/index.html"
        asset.unlink()
        asset.symlink_to(src)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            plugin.verify(self.package, self.sha, self.trusted)
        src.unlink()
        src.symlink_to(self.repo / ".env")
        self.commit()
        with self.assertRaisesRegex(ValueError, "symlink|Symlink"):
            plugin.build(self.root / "linked", self.sha)

    def test_corruption_omission_addition_and_inventory_substitution(self):
        self.build()
        with self.assertRaisesRegex(ValueError, "revision"):
            plugin.verify(self.package, "f" * 40, self.trusted)
        for name, message in (("skills/aois/panel/index.html", "mismatch"),
                              ("skills/aois/scripts/sources.py", "Missing"),
                              ("rogue.json", "Unexpected"), (plugin.RECORD, "digest")):
            file = self.package / name
            old = file.read_bytes() if file.exists() else None
            if message == "Missing":
                file.unlink()
            else:
                file.write_bytes(self.canary)
            with self.assertRaisesRegex(ValueError, message):
                plugin.verify(self.package, self.sha, self.trusted)
            if old is None:
                file.unlink()
            else:
                file.write_bytes(old)
        plugin.verify(self.package, self.sha, self.trusted)

    def test_archive_paths_and_types(self):
        self.build()
        for name in ("../escape", "/absolute", "C:\\outside", "skills/aois/SKILL.md"):
            with ZipFile(self.zip, "w") as archive:
                entry = ZipInfo(name)
                entry.external_attr = (stat.S_IFLNK if name.startswith("skills") else stat.S_IFREG) << 16
                archive.writestr(entry, b"target")
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                plugin.verify(self.zip, self.sha, self.trusted)
        self.assertFalse((self.root / "escape").exists())

    def test_unresolved_references_and_sensitive_content(self):
        for raw in (b"[file](../../secret)", b"Read docs/missing.md", b"git clone some-repo",
                    b"/home/fixture/private", b"C:\\Users\\fixture\\store",
                    b'{"api_key": "syntheticcredential"}', b"Bearer syntheticcredential"):
            with self.assertRaises(ValueError):
                plugin.portable("docs/runbooks/workspace.md", raw, self.sha)
