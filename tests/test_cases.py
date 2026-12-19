"""Synthetic local cases and interrupted publication. No external services."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from scripts import aois, profiles, storage


@unittest.skipUnless(os.name == "posix", "Guided local workspaces require POSIX")
class Cases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.root = self.parent / "owner"
        source = self.parent / "summary.txt"
        source.write_text("fictional skill")
        source.chmod(0o600)
        self.user = self.call("onboard", "create", self.root, "--source", source)
        self.pins = self.identity(self.root, self.user)
        self.store = storage.Store(self.root / "storage")
        self.key = "1" * 32
        self.file = self.parent / "export.json"
        self.label = self.parent / "label.txt"
        self.label.write_text("Canary University\n", encoding="utf-8")
        self.label.chmod(0o600)

    def identity(self, root, user):
        return [root, user["workspace"], user["profile"], user["revision"]]

    def call(self, *args, error=None):
        reply = aois.operate(list(map(str, args)))
        for secret in ("fictional", str(self.parent), "Canary"):
            self.assertNotIn(secret, json.dumps(reply))
        self.assertEqual(reply["error"], {"code": error} if error else None, reply)
        return reply["result"]

    def case(self, step, *args, **opts):
        return self.call("case", step, *self.pins, *args, **opts)

    def create(self, **opts):
        return self.case("create", self.key, "--name-file", self.label, **opts)

    def edit(self, row):
        self.file.unlink(missing_ok=True)
        self.case("resume", self.key, row["revision"], row["epoch"], self.file)
        return json.loads(self.file.read_text())

    def save(self, row, data, **opts):
        self.file.write_text(json.dumps(data))
        return self.case("save", self.key, row["revision"], row["epoch"], self.file, **opts)

    def test_portfolio_projection(self):
        empty = self.parent / "empty.json"
        self.case("portfolio", empty)
        self.assertEqual(aois.load(empty)["universities"], [])
        self.case("portfolio", empty, error="exists")
        self.case("portfolio", self.root / "output.json", error="permission")
        self.call("case", "portfolio", *self.pins[:-1], "0" * 64, self.file, error="conflict")
        row = self.create()
        proposal = self.edit(row)
        proposal.update(findings={"x": "=1</script><img> نمونه"}, queue=["Canary"],
                        cursors={"Canary": "hidden page"})
        saved = self.save(row, proposal)
        out = self.parent / "portfolio.json"
        result = self.case("portfolio", out)
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        doc = aois.load(out)
        self.assertEqual(result["revision"], doc["revision"])
        case, = doc["universities"]
        self.assertEqual(case["revision"], saved["revision"])
        self.assertEqual(case["queue"], ["Canary"])
        html = aois.report(doc)
        self.assertNotIn("</script><img>", html)
        self.assertNotIn("hidden page", html)
        for invalid in (dict(doc, universities=[case, case]), dict(doc, facts=[]),
                        dict(doc, universities=[dict(case, revisions=True)]),
                        dict(doc, universities=[dict(case, queue=["a", "a"])]),
                        dict(doc, universities=[dict(case, findings=[dict(case["findings"][0], url="x")])])):
            with self.assertRaises(ValueError):
                aois.report(invalid)

    def test_history_approval_stale_and_reassessment(self):
        store = storage.Store(self.root / "profiles")
        key = self.user["profile"]
        self.call("profile", "--root", store.root, "intake", error="conflict")
        proposal = profiles.project(profiles.read(store, key, self.pins[-1]), self.pins[-1], "template")
        proposal["content"]["facts"]["skill"] = dict(
            kind="skill", value="fictional skill", dates=None, status=None, basis="self_reported",
            evidence=[dict(document="d1", number=1, quote="fictional skill")], terms=[])
        self.pins[-1] = profiles.propose(store, key, self.pins[-1], proposal)
        row = self.create()
        self.assertNotEqual(row["store_profile"], key)
        data = self.edit(row)
        update = {"f": dict(text="fictional review", facts=["skill"])}
        data.update(findings={"f": "fictional lead"}, updates=update)
        self.save(row, data, error="invalid_input")
        self.pins[-1] = profiles.decide(store, key, self.pins[-1], ["skill"], [])
        self.save(row, data, error="conflict")
        data = self.edit(row)
        data.update(findings={"f": "fictional lead"}, updates=update)
        saved = self.save(row, data)
        self.assertEqual((saved["stale"], saved["assessments"]), (0, 1))
        old = self.edit(saved)
        self.pins[-1] = profiles.decide(store, key, self.pins[-1], [], ["skill"])
        self.assertEqual(self.case("list")["cases"][0]["stale"], 1)
        path = self.parent / "stale.json"
        self.case("portfolio", path)
        raw = path.read_text()
        self.assertTrue(json.loads(raw)["universities"][0]["findings"][0]["stale"])
        for secret in ("fictional review", "skill", "assessments", self.user["workspace"]):
            self.assertNotIn(secret, raw)
        data = self.edit(saved)
        self.assertEqual(data["stale"], ["f"])
        data["updates"] = update
        self.save(saved, data, error="invalid_input")
        data.update(updates={}, queue=["page"], cursors={"page": "p2"})
        queued = self.save(saved, data)
        self.assertEqual(queued["stale"], 1)
        data = self.edit(queued)
        for field in ("findings", "assessments"):
            self.assertEqual(data[field], old[field])
            self.save(queued, dict(data, **{field: {}}), error="conflict")
        self.assertEqual(len(data["history"]), 3)
        self.pins[-1] = profiles.decide(store, key, self.pins[-1], ["skill"], [])
        data = self.edit(queued)
        self.assertEqual(data["stale"], ["f"])
        data["updates"] = update
        self.assertEqual(self.save(queued, data)["stale"], 0)
        self.assertEqual(self.store.read(self.key, saved["revision"])["state"]["assessments"],
                         old["assessments"])

    def test_users_conflicts_and_history(self):
        row = self.create()
        self.create(error="conflict")
        data = self.edit(row)
        self.save(row, dict(data, cursors={"missing": "p2"}), error="invalid_input")
        self.save(row, dict(data, pins=dict(data["pins"], run="2" * 32)), error="conflict")
        for i in (1, 2, 3):
            pins = self.pins.copy()
            pins[i] = "0" * len(pins[i])
            self.call("case", "list", *pins, error="conflict")
        other = self.parent / "other"
        user = self.call("onboard", "create", other, "--no-cv")
        pins = self.identity(other, user)
        self.assertEqual(self.call("case", "list", *pins)["cases"], [])
        self.call("case", "list", other, *self.pins[1:], error="conflict")
        shutil.copytree(self.store.folder(self.key), other / "storage" / self.key)
        self.call("case", "list", *pins, error="conflict")
        with storage.writer(self.root / "profiles" / self.pins[2]):
            self.save(row, data, error="storage")
        with storage.writer(self.store.folder(self.key)):
            self.save(row, data, error="storage")
        current = self.save(row, data)
        self.save(row, data, error="conflict")
        self.case("resume", self.key, current["revision"], 1, self.file, error="conflict")
        with self.assertRaises(storage.RevisionConflict):
            self.store.save(self.key, current["revision"], {})
        first = self.store.folder(self.key) / (row["revision"] + ".json")
        first.write_bytes(b"corrupt")
        self.case("list", error="storage")

    def test_private_label(self):
        self.case("create", self.key, "Canary University", error="usage")
        self.label.chmod(0o644)
        self.create(error="permission")
        self.label.chmod(0o600)
        alias = self.parent / "alias"
        alias.symlink_to(self.label)
        self.case("create", self.key, "--name-file", alias, error="permission")
        for text in ("", " ", "Canary\nUniversity"):
            self.label.write_text(text)
            self.create(error="invalid_input")
        self.assertEqual(self.case("list")["cases"], [])

    def test_legacy_schema_collision_in_history(self):
        row = self.create()
        self.file.write_text('{"schema":"aois-casebook/1"}')
        generic = self.call("store", "--root", self.store.root, "new", self.file)
        self.assertEqual(self.case("list")["cases"], [row])
        self.file.write_text("{}")
        self.call("store", "--root", self.store.root, "save", generic["institution"], self.file,
                  "--expected", generic["revision"])
        self.assertEqual(self.case("list")["cases"], [row])

    def test_mixed_workspace(self):
        row = self.create()
        path = Path(__file__).parent / "fixtures/research-example.json"
        for key, state in (("4" * 32, json.loads(path.read_bytes())), ("5" * 32, {"name": "private"})):
            revision = self.store.save(key, "new", state)
            self.case("resume", key, revision, 0, self.file, error="invalid_input")
        self.assertEqual(self.case("list", "--output", self.file)["cases"], [row])
        self.assertEqual(json.loads(self.file.read_text())["names"], {self.key: "Canary University"})
        with self.assertRaises(storage.RevisionConflict):
            self.store.save("7" * 32, "new", self.store.read(self.key)["state"])
        self.assertEqual(self.case("list")["cases"], [row])
        (self.store.root / ".git").mkdir()
        self.case("create", "6" * 32, "--name-file", self.label, error="permission")
        self.assertFalse(self.store.folder("6" * 32).exists())

    def test_unpublished_legacy_attempts(self):
        row = self.create()
        self.file.write_text('{"schema":"aois-research/1","records":{}}')
        self.call("store", "--root", self.store.root, "new", self.file, error="invalid_graph")
        key = "9" * 32
        self.file.write_text("{}")
        self.call("store", "--root", self.store.root, "save", key, self.file,
                  "--expected", "0" * 64, error="conflict")
        self.assertEqual(self.case("list")["cases"], [row])
        (self.store.folder(self.key) / "manifest.json").unlink()
        self.case("list", error="missing")

    def test_authority(self):
        row = self.create()
        data = self.edit(row)
        transfer = dict(owner="3" * 32, chain=["0" * 64], files=[], metadata={})
        storage.publish(self.store.folder(self.key), row["revision"], transfer)
        frozen, = self.case("list")["cases"]
        self.assertFalse(frozen["writable"])
        self.save(row, data, error="conflict")
        self.save(frozen, self.edit(frozen), error="conflict")
        transfer.update(owner=self.pins[1], chain=["0" * 64, "1" * 64])
        storage.publish(self.store.folder(self.key), row["revision"], transfer)
        self.save(row, data, error="conflict")

    def test_interrupted_publication(self):
        with patch.object(storage, "publish", side_effect=OSError):
            self.create(error="unavailable")
        self.assertEqual(self.case("list")["cases"], [])
        row = self.create()
        data = self.edit(row)
        data.update(queue=["page"], cursors={"page": "p2"})
        with patch.object(storage, "publish", side_effect=OSError):
            self.save(row, data, error="unavailable")
        self.assertEqual(self.case("list")["cases"], [row])
        publish = storage.publish

        def interrupted(*args):
            publish(*args)
            raise OSError

        with patch.object(storage, "publish", interrupted):
            self.save(row, data, error="unavailable")
        current, = self.case("list")["cases"]
        self.assertEqual((current["revisions"], current["pending"]), (2, 1))
        self.assertEqual(self.edit(current)["cursors"], {"page": "p2"})
        self.save(row, data, error="conflict")
