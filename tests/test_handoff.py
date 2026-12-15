import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

from scripts import aois, handoff as h, storage as st


class HandoffTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a, self.b = (st.Store(self.root / label) for label in ("a", "b"))
        self.key = uuid.uuid4().hex
        self.data = json.loads((aois.ROOT / "tests/fixtures/research-example.json").read_bytes())
        self.first = self.a.save(self.key, "new", self.data)
        self.data["records"]["run1"]["queue"].append("未確認")
        self.rev = self.a.save(self.key, self.first, self.data)
        self.bundle = self.root / "example.json"
        self.proof = self.root / "proof.json"
        self.extra = self.root / "fixture.csv"
        self.extra.write_bytes(b"one,two\r\n")
        self.sha = h.prepare(self.a, self.key, self.rev, self.b.endpoint(), self.bundle,
                             [self.extra], {"field_version": "test", "country_version": None,
                                            "policy_version": "2.1", "budget": {"left": 0},
                                            "health": {"blocked": 1}})

    def transfer(self):
        code = h.release(self.a, self.bundle, self.sha, self.proof)
        return h.accept(self.b, self.bundle, self.sha, self.proof, code, "new")

    def test_roundtrip(self):
        self.assertEqual(self.transfer(), self.rev)
        self.assertEqual(self.b.read(self.key), self.a.read(self.key))
        self.assertEqual(self.b.read(self.key, self.first), self.a.read(self.key, self.first))
        self.data["records"]["run1"]["queue"].append("next")
        third = self.b.save(self.key, self.rev, self.data)
        path, receipt = self.root / "back", self.root / "return"
        sha = h.prepare(self.b, self.key, third, self.a.endpoint(), path)
        b = h.verified(path, sha)
        self.assertEqual(b["epoch"], 2)
        self.assertEqual(b["metadata"]["budget"], {"left": 0})
        self.assertEqual(len(b["history"]), 3)
        h.extract(b, self.root / "out")
        self.assertEqual(next((self.root / "out").glob("*.csv")).read_bytes(), self.extra.read_bytes())
        code = h.release(self.b, path, sha, receipt)
        with self.assertRaises(st.StorageError):
            h.accept(self.a, path, sha, receipt, code, self.first)
        h.accept(self.a, path, sha, receipt, code, self.rev)
        self.assertEqual(self.a.read(self.key)["state"], self.data)
        with self.assertRaises(st.StorageError):
            h.accept(self.b, self.bundle, self.sha, self.proof, st.digest(self.proof.read_bytes()), "new")

    def test_frozen_writes_and_retry(self):
        self.transfer()
        new_proof = self.root / "copy"
        code = h.release(self.a, self.bundle, self.sha, new_proof)
        self.assertEqual(h.accept(self.b, self.bundle, self.sha, new_proof, code, "new"), self.rev)
        with self.assertRaises(st.StorageError):
            self.a.save(self.key, self.rev, self.data)
        self.a.backup(self.key, self.first, self.root / "backup")
        with self.assertRaises(st.StorageError):
            self.a.restore(self.key, self.rev, self.first, self.root / "backup")
        with self.assertRaises(st.StorageError):
            h.prepare(self.a, self.key, self.rev, self.b.endpoint(), self.root / "another")

    def test_wrong_recipient(self):
        code = h.release(self.a, self.bundle, self.sha, self.proof)
        with self.assertRaises(st.StorageError):
            h.accept(st.Store(self.root / "c"), self.bundle, self.sha, self.proof, code, "new")

    def test_stale_before_release(self):
        self.a.save(self.key, self.rev, self.data)
        with self.assertRaises(st.StorageError):
            h.release(self.a, self.bundle, self.sha, self.proof)
        self.assertFalse(self.proof.exists())

    def test_no_proof(self):
        self.proof.write_text(st.encode({"schema": "aois-release/1", "epoch": 1,
                                         "bundle": self.sha, "nonce": "wrong"}), encoding="utf-8")
        with self.assertRaises(st.StorageError):
            h.accept(self.b, self.bundle, self.sha, self.proof, st.digest(self.proof.read_bytes()), "new")
        self.assertEqual(self.b.head(self.key), "new")

    def test_interrupted_import(self):
        code = h.release(self.a, self.bundle, self.sha, self.proof)
        with patch.object(st, "publish", side_effect=OSError):
            with self.assertRaises(OSError):
                h.accept(self.b, self.bundle, self.sha, self.proof, code, "new")
        self.assertFalse((self.b.folder(self.key) / "manifest.json").exists())
        self.assertEqual(h.accept(self.b, self.bundle, self.sha, self.proof, code, "new"), self.rev)

    def test_tampering(self):
        for key in ("schema", "workflow", "epoch", "history", "files"):
            obj = h.verified(self.bundle, self.sha)
            if key == "history":
                del obj[key][self.first]
            elif key == "files":
                next(iter(obj[key].values()))["bytes"] = "YQ=="
            else:
                obj[key] = "wrong"
            with self.assertRaises(ValueError):
                h.validate(obj)
        self.bundle.write_bytes(self.bundle.read_bytes()[:-1])
        with self.assertRaises(st.StorageError):
            h.release(self.a, self.bundle, self.sha, self.proof)

    def test_private_paths(self):
        with self.assertRaises(ValueError):
            h.prepare(self.a, self.key, self.rev, self.b.endpoint(), aois.ROOT / "bad.json")
        with self.assertRaises(ValueError):
            h.extract(h.verified(self.bundle, self.sha), aois.ROOT / "bad")
