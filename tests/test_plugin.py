"""Synthetic packaging checks. No plugin registration, real configuration or network."""
from hashlib import sha256
import json
import os
import re
import shlex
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


class PluginFixture(unittest.TestCase):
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


class PluginTests(PluginFixture):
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
                if name != ".codex-plugin/plugin.json":
                    self.assertNotRegex(name, r"(^|/)(\.|private/|profiles/|runs/|answers|AGENTS|test_)")
                self.assertNotIn(self.canary, archive.read(name))
                self.assertNotIn(str(self.root).encode(), archive.read(name))
                self.assertTrue(stat.S_ISREG(archive.getinfo(name).external_attr >> 16))
            self.assertEqual(json.loads(archive.read("skills/aois/config/defaults.json"))["plan"], "2.1")

    def cli(self, *args, root=None, env=None, denied=False, documented=False):
        home = self.root / "isolated"
        home.mkdir(exist_ok=True)
        settings = dict(PATH=str(home), HOME=str(home), USERPROFILE=str(home), APPDATA=str(home),
                        XDG_CONFIG_HOME=str(home), PYTHONNOUSERSITE="1")
        if "SYSTEMROOT" in os.environ:
            settings["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        settings.update(env or {})
        resource = root or self.package / plugin.SKILL
        command = list(args) if documented else ["-B", resource / "scripts/aois.py", *args]
        result = subprocess.run([sys.executable, *command], cwd=resource if documented else home,
                                env=settings, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1 if denied else 0, result.stderr + result.stdout)
        return result.stdout.strip()

    def test_packaged_private_destinations(self):
        self.build()
        root = self.package
        outside = self.root / "outside"
        outside.mkdir()
        fixtures = self.repo / "tests/fixtures"
        snapshot = outside / "sample.json"
        shutil.copyfile(fixtures / "readiness/aois-i01-r1.json", snapshot)
        interests = outside / "interests.json"
        shutil.copyfile(fixtures / "interests-example.json", interests)
        graph = outside / "graph.json"
        shutil.copyfile(fixtures / "research-example.json", graph)
        source = outside / "summary.txt"
        source.write_bytes(self.canary)
        setup = outside / "config.json"
        setup.write_text(json.dumps(config()), encoding="utf-8")

        self.cli("setup", setup, env={"APPDATA": str(root), "XDG_CONFIG_HOME": str(root)}, denied=True)
        self.cli("setup", setup)
        self.cli("profile", "--root", root / "skills/profiles", "intake", "--source", source, denied=True)
        self.cli("profile", "intake", env={"HOME": str(root), "USERPROFILE": str(root)}, denied=True)
        self.cli("store", "--root", root, "init", denied=True)
        self.cli("store", "init", env={"AOIS_PRIVATE_ROOT": str(root / "storage")}, denied=True)
        self.cli("handoff", "--root", root / "skills", "endpoint", denied=True)
        self.cli("doctor", "--offline", "--surface", "local-a", "--private-root", root, denied=True)

        person = self.cli("profile", "intake", "--source", source)
        profile = dict(field.split("=") for field in person.split())
        saved = self.cli("store", "new", graph)
        case = dict(field.split("=") for field in saved.split())
        key, rev = case["institution"], case["revision"]
        for name, args in (
            ("sample.html", ["panel", snapshot]),
            ("review.html", ["profile", "export", profile["profile"], "review", "--expected", profile["revision"]]),
            ("export.json", ["store", "export", key]),
            ("backup.json", ["store", "backup", key, "--revision", rev]),
            ("ledger.json", ["sources", "--offline", "--country", "no", "--output"]),
            ("expanded.json", ["expand", interests]),
            ("plan.json", ["plan", "--offline", "start", "--country", "no",
                           "--institution", "Example University", "--budget", "1", interests]),
        ):
            with self.subTest(name=name):
                self.cli(*args, root / name, denied=True)
                self.cli(*args, outside / name)
                self.assertTrue((outside / name).is_file())

        prepare = ["handoff", "prepare", "--key", key, "--expected", rev, "--to", "a" * 32]
        self.cli(*prepare, root / "bundle.json", denied=True)
        self.assertFalse(list((self.root / "isolated").rglob("*.release")))
        bundle = outside / "bundle.json"
        digest = self.cli(*prepare, bundle)
        extract = ["handoff", "extract", bundle, "--sha256", digest, "--output"]
        self.cli(*extract, root / "extracted", denied=True)
        self.cli(*extract, outside / "extracted")
        release = ["handoff", "release", bundle, "--sha256", digest, "--receipt"]
        self.cli(*release, root / "receipt.json", denied=True)
        self.assertTrue(self.cli("handoff", "status", key).startswith("active "))
        self.cli(*release, outside / "receipt.json")
        plugin.verify(root, self.sha, self.trusted)

    def test_private_guard_survives_metadata_damage(self):
        self.build()
        record = self.package / plugin.RECORD
        manifest = self.package / "plugin.json"
        setup = self.root / "settings.json"
        setup.write_text(json.dumps(config()), encoding="utf-8")
        for damaged in (True, False):
            for path in (record, manifest):
                if damaged:
                    path.write_bytes(b"corrupt")
                else:
                    path.unlink()
            self.cli("store", "--root", self.package / "skills/aois/../../bad", "init", denied=True)
            self.cli("profile", "--root", self.package / "skills/profiles", "intake", denied=True)
            self.cli("setup", setup, denied=True,
                     env={"APPDATA": str(self.package), "XDG_CONFIG_HOME": str(self.package)})
            self.assertFalse((self.package / "aois").exists())
            self.assertFalse((self.package / "bad").exists())
            self.assertFalse((self.package / "skills/profiles").exists())

    def test_resolved_private_paths(self):
        self.build()
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.package, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        setup = self.root / "settings.json"
        setup.write_text(json.dumps(config()), encoding="utf-8")
        self.cli("setup", setup, env={"APPDATA": str(alias), "XDG_CONFIG_HOME": str(alias)}, denied=True)
        self.cli("store", "--root", alias / "new", "init", denied=True)
        self.cli("sources", "--offline", "--country", "no", "--output", alias / "out.json", denied=True)
        plugin.verify(self.package, self.sha, self.trusted)

    def test_bundled_examples_preserve_verification(self):
        self.build()
        skill = self.package / plugin.SKILL
        for path in skill.rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?:python3?|py -3) (?!-B )scripts/aois\.py", path)
        home = self.root / "isolated"
        sample = home / "AOIS-private/portfolio-r1.json"
        sample.parent.mkdir(parents=True)
        shutil.copyfile(skill / "tests/fixtures/readiness/aois-i01-r1.json", sample)
        for book, action in (("private-storage", "store init"), ("handoff", "handoff endpoint"),
                             ("workspace", "panel")):
            text = (skill / f"docs/runbooks/{book}.md").read_text(encoding="utf-8")
            command = re.search(r"python3 [^`\n]*scripts/aois\.py " + action + r"[^`\n]*", text)
            self.assertIsNotNone(command, book)
            args = shlex.split(command.group())
            self.assertEqual(args[:2], ["python3", "-B"])
            self.cli(*(str(home / a[2:]) if a.startswith("~/") else a for a in args[1:]), documented=True)
            plugin.verify(self.package, self.sha, self.trusted)
        self.assertTrue(sample.with_suffix(".html").is_file())
        # Direct script use without -B also leaves the tree intact.
        self.cli("scripts/aois.py", "store", "init", documented=True)
        plugin.verify(self.package, self.sha, self.trusted)
        (skill / "scripts/__pycache__").mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            plugin.verify(self.package, self.sha, self.trusted)

    def test_manual_checkout_named_like_packaged_skill(self):
        (self.repo / "AGENTS.md").write_text("# AOIS repository instructions", encoding="utf-8")
        self.commit()
        manual = self.root / "manual/skills/aois"
        manual.parent.mkdir(parents=True)
        self.repo.rename(manual)
        settings = self.root / "isolated/aois/aois.private.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps(config()), encoding="utf-8")
        reports = manual.parent / "reports"
        self.cli("doctor", "--offline", "--surface", "local-a", "--private-root", reports,
                 root=manual, env={"PATH": str(Path(shutil.which("git")).parent)})
        report, = reports.glob("i01-*/report.json")
        data = json.loads(report.read_bytes())
        self.assertEqual(data["head"], self.sha)
        states = {row["operation"]: row["status"] for row in data["rows"] if row["surface"] == "local-a"}
        for operation in ("repository", "instructions-file", "skill-file"):
            self.assertEqual(states[operation], "passed")

    def test_extracted_cli_and_diagnostics_without_git(self):
        self.build()
        extracted = self.root / "extracted"
        with ZipFile(self.zip) as archive:
            archive.extractall(extracted)
        skill = extracted / "skills/aois"
        local = self.root / "isolated"
        settings = local / "aois/aois.private.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps(config()), encoding="utf-8")
        self.assertIn("20", self.cli("sources", "--offline", "--country", "no", root=skill))
        self.assertIn("2.1", self.cli("status", root=skill))
        self.cli("doctor", "--offline", "--surface", "local-a", "--private-root", local, root=skill)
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

    def test_native_manifest_and_hidden_files(self):
        self.build()
        name = ".codex-plugin/plugin.json"
        native = self.package / name
        portable = (self.package / "plugin.json").read_bytes()
        self.assertEqual(native.read_bytes(), portable)
        manifest = json.loads(portable)
        self.assertEqual((manifest["category"], manifest["interface"]["category"]),
                         ("Productivity", "Productivity"))
        with ZipFile(self.zip) as archive:
            self.assertEqual(archive.read(name), portable)
            hashes = json.loads(archive.read(plugin.RECORD))["sha256"]
            self.assertEqual(hashes[name], sha256(portable).hexdigest())
        native.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            plugin.verify(self.package, self.sha, self.trusted)
        self.cli("--json", "resources", denied=True)
        native.write_bytes(plugin.encoded(dict(manifest, version="local")))
        with self.assertRaisesRegex(ValueError, "mismatch"):
            plugin.verify(self.package, self.sha, self.trusted)
        self.cli("--json", "resources", denied=True)
        native.write_bytes(portable)
        for rogue in (native.parent / "extra.json", self.package / ".hidden"):
            rogue.touch()
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                plugin.verify(self.package, self.sha, self.trusted)
            rogue.unlink()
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
        for raw in (b"", b"PACKAGED = False\nPACKAGED = False"):
            with self.assertRaisesRegex(ValueError, "package mode flag"):
                plugin.portable("scripts/aois.py", raw, self.sha)
        for raw in (b"[file](../../secret)", b"Read docs/missing.md", b"git clone some-repo",
                    b"/home/fixture/private", b"C:\\Users\\fixture\\store",
                    b'{"api_key": "syntheticcredential"}', b"Bearer syntheticcredential"):
            with self.assertRaises(ValueError):
                plugin.portable("docs/runbooks/workspace.md", raw, self.sha)
