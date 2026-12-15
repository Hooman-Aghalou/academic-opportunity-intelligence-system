import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

from scripts import storage as s
from scripts.aois import ROOT


class StorageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.store = s.Store(self.base / "store")
        self.key = uuid.uuid4().hex
        self.state = {"queue": ["نمونه"], "cursor": 42}
        self.rev = self.store.save(self.key, "new", self.state)
        self.file = self.base / "backup.json"

    def test_roundtrip(self):
        old = self.store.read(self.key)
        new = self.store.save(self.key, self.rev, {"cursor": 43})
        current = self.store.read(self.key)
        self.assertEqual(self.store.head(self.key), new)
        self.assertEqual(current["parent"], self.rev)
        self.assertEqual(old["state"], self.state)
        self.assertEqual(old, self.store.read(self.key, self.rev))
        for key in ("profile", "institution", "run"):
            self.assertEqual(old[key], current[key])
        self.assertNotEqual(old["save_id"], current["save_id"])

    def test_stale(self):
        new = self.store.save(self.key, self.rev, {})
        for old in ("new", self.rev):
            with self.assertRaises(s.StorageError):
                self.store.save(self.key, old, self.state)
        self.assertEqual(self.store.head(self.key), new)

    def test_interruption(self):
        with patch.object(s.os, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                self.store.save(self.key, self.rev, {"cursor": 45})
        self.assertEqual(self.store.read(self.key)["state"], self.state)
        self.store.save(self.key, self.rev, {"cursor": 46})

    def test_writer_competition(self):
        path = self.store.folder(self.key)
        inp = self.base / "case.json"
        inp.write_text("{}")
        cmd = [sys.executable, "-B", str(ROOT / "scripts/aois.py"), "store",
               "--root", str(self.store.root), "save", self.key, str(inp), "--expected", self.rev]
        with s.writer(path):
            os.utime(path / "writer.lock", (1, 1))
            result = subprocess.run(cmd, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"Writer lock unavailable", result.stdout)
            self.store.save(uuid.uuid4().hex, "new", {})
        subprocess.run(cmd, check=True, capture_output=True, timeout=10)

    def test_backup_and_recovery(self):
        self.store.backup(self.key, self.rev, self.file)
        with self.assertRaises(FileExistsError):
            self.store.backup(self.key, self.rev, self.file)
        later = self.store.save(self.key, self.rev, {})
        with self.assertRaises(s.StorageError):
            self.store.restore(self.key, self.rev, self.rev, self.file)
        restored = self.store.restore(self.key, later, self.rev, self.file)
        self.assertNotEqual(restored, self.rev)
        self.assertEqual(self.store.read(self.key)["restored_from"], self.rev)
        self.assertEqual(self.store.read(self.key)["parent"], later)
        self.assertEqual(self.store.read(self.key)["state"], self.state)
        empty = s.Store(self.base / "fresh")
        empty.restore(self.key, "new", self.rev, self.file)
        self.assertEqual(empty.read(self.key)["state"], self.state)

    def test_corruption(self):
        self.store.backup(self.key, self.rev, self.file)
        with self.assertRaises(s.StorageError):
            self.store.restore(uuid.uuid4().hex, "new", self.rev, self.file)
        self.file.write_bytes(self.file.read_bytes()[:-1])
        with self.assertRaises(s.StorageError):
            self.store.restore(self.key, self.rev, self.rev, self.file)
        checkpoint = self.store.folder(self.key) / (self.rev + ".json")
        checkpoint.write_bytes(b"damaged")
        with self.assertRaises(s.StorageError):
            self.store.save(self.key, self.rev, {})
        self.assertEqual(self.store.head(self.key), self.rev)

    def test_invalid_inputs(self):
        for key in ("../escape", "", "BAD", "/tmp"):
            with self.assertRaises(s.StorageError):
                self.store.head(key)
        for obj in ([], {"value": float("nan")}):
            with self.assertRaises(ValueError):
                self.store.save(self.key, self.rev, obj)
        with self.assertRaises(ValueError):
            s.Store(ROOT / "inside")
        with self.assertRaises(ValueError):
            self.store.backup(self.key, self.rev, ROOT / "inside.json")
        with self.assertRaises(ValueError):
            self.store.backup(self.key, self.rev, self.store.root / "backup.json")

    def test_symlinks(self):
        link = self.base / "alias"
        try:
            link.symlink_to(ROOT, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):
            s.Store(link / "new")
        key = uuid.uuid4().hex
        (self.store.root / key).symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.store.save(key, "new", {})
        lock = self.store.folder(self.key) / "writer.lock"
        lock.unlink()
        lock.symlink_to(self.base / "unrelated")
        with self.assertRaises(ValueError):
            self.store.save(self.key, self.rev, {})
        self.assertFalse((self.base / "unrelated").exists())

    def test_missing_manifest_is_not_new(self):
        self.store.backup(self.key, self.rev, self.file)
        (self.store.folder(self.key) / "manifest.json").unlink()
        with self.assertRaises(s.StorageError):
            self.store.restore(self.key, "new", self.rev, self.file)
        self.assertEqual(self.store.read(self.key, self.rev)["state"], self.state)

    def test_manifest_validation(self):
        path = self.store.folder(self.key) / "manifest.json"
        path.write_text('{"revision":"../other"}')
        with self.assertRaises(s.StorageError):
            self.store.head(self.key)

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_private_modes(self):
        for path in self.store.root.rglob("*"):
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.store.root.chmod(0o755)
        with self.assertRaises(s.StorageError):
            s.Store(self.store.root)
