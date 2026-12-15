from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import uuid

from scripts import aois, records, storage

EXAMPLE = aois.ROOT / "tests/fixtures/research-example.json"


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.graph = self.data["records"]

    def reject(self, key, **values):
        sample = deepcopy(self.data)
        sample["records"][key].update(values)
        with self.assertRaises(records.Invalid):
            records.validate(sample)

    def test_complete_example(self):
        records.validate(self.data)
        self.assertEqual(set(records.FIELDS), {r["kind"] for r in self.graph.values()})

    def test_references(self):
        self.reject("role", person="missing")
        self.reject("role", person="project")
        self.reject("paper", authors=["person1", "person1"])
        self.reject("lab", parent="lab")
        self.reject("visit", source="call")
        self.reject("source", url="javascript:invalid")

    def test_time(self):
        self.reject("cycle", start="2027-02-01")
        self.reject("cycle", end="2026-12-10")
        self.reject("cycle", rolling=1)
        self.reject("past", occurred="2027-01-01")
        self.reject("role", end="2023-02-29")
        self.reject("visit", first_seen="2026-12-15")
        self.reject("opening", verified="2026-12-13")

    def test_deadline(self):
        self.graph["opening"].update(predicate="deadline", value="2027-01-31")
        records.validate(self.data)
        self.reject("opening", value="2027-02-29")
        self.assertIsNone(self.graph["opening"]["timezone"])

    def test_authority(self):
        for authority in ("other", "archive", "scholarly"):
            self.reject("source", authority=authority)
        self.reject("visit", depth="snippet")
        self.reject("opening", supports=["bio"])
        self.reject("opening", subject="award")
        self.reject("opening", subject="past")
        self.reject("opening", route="masters")
        self.reject("opening", supports=[])
        self.reject("opening", refutes=["ad"])

    def test_disputed(self):
        self.graph["counter"] = dict(self.graph["ad"], passage="Call closed.")
        self.graph["opening"].update(status="disputed", refutes=["counter"])
        records.validate(self.data)
        self.reject("opening", status="verified")

    def test_unknown(self):
        self.reject("unknown", value="not-accepting")
        self.reject("unknown", confidence="high")
        self.reject("available", route=None)
        self.reject("available", effective=None)
        self.reject("fund", amount=0)
        self.reject("branch", status="checked")
        self.reject("branch", gap=None)

    def test_same_name_and_undo(self):
        self.assertEqual(self.graph["person1"], self.graph["person2"])
        self.reject("decision", basis="email")
        self.reject("decision", other="person1")
        self.graph["undo"] = dict(self.graph["decision"], action="undo", previous="decision")
        records.validate(self.data)
        self.reject("undo", previous="undo")
        self.assertEqual(self.graph["paper"]["authors"], ["person1"])

    def test_checkpoint_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = storage.Store(Path(tmp) / "private")
            key = uuid.uuid4().hex
            rev = store.save(key, "new", self.data)
            for change in ({"profile": "other"}, {"profile_version": "v2"}):
                bad = deepcopy(self.data)
                bad["records"]["run1"].update(change)
                with self.assertRaises(records.Invalid):
                    store.save(key, rev, bad)
            with self.assertRaises(records.Invalid):
                store.save(key, rev, {})
            self.assertEqual(store.head(key), rev)
            backup = Path(tmp) / "copy.json"
            store.backup(key, rev, backup)
            updated = deepcopy(self.data)
            updated["records"]["run1"]["queue"] = []
            later = store.save(key, rev, updated)
            store.restore(key, later, rev, backup)
            self.assertEqual(store.read(key)["state"], self.data)

    def test_restore_cannot_switch_profile(self):
        changed = deepcopy(self.data)
        changed["records"]["run1"]["profile"] = "other"
        with self.assertRaises(records.Invalid):
            records.check_transition(changed, self.data, restoring=True)

    def test_history_preserved(self):
        for key in ["person2", "decision", "bio"]:
            sample = deepcopy(self.data)
            del sample["records"][key]
            with self.assertRaises(records.Invalid):
                records.check_transition(sample, self.data)
        sample = deepcopy(self.data)
        sample["records"]["ad"]["passage"] = "rewritten"
        with self.assertRaises(records.Invalid):
            records.check_transition(sample, self.data)

    def test_boundaries(self):
        with self.assertRaises(ValueError):
            aois.report(self.data)
        with self.assertRaises(ValueError):
            aois.create(aois.ROOT / "forbidden.json", json.dumps(self.data))
        self.reject("person1", cv="private")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duplicate.json"
            path.write_text('{"records":{}, "records":{}}')
            with self.assertRaises(ValueError):
                aois.load(path)
