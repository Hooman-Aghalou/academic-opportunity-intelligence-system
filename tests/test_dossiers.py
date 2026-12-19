"""Offline, synthetic I08.2 checks."""
from copy import deepcopy
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import aois, dossiers, records


class Dossiers(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((aois.ROOT / "tests/fixtures/research-example.json").read_bytes())
        self.graph = self.data["records"]
        self.graph["run1"].update(profile="privateID", queue=["privateQ"], scope="privateScope")
        self.graph["branch"]["cursor"] = "privateCursor"
        self.graph["person1"]["name"] = '=نمونه</script><img src=x>'

    def test_closed_projection_and_stable_links(self):
        self.graph["constructor"] = dict(self.graph["role"], end="2026-01-01")
        self.graph["0"] = dict(self.graph["person2"])
        snap = dossiers.project(self.data)
        rows = {row["id"]: row for row in snap["findings"]}
        self.assertEqual(set(rows), {"constructor", "0", "role", "lab", "person1", "person2",
                                     "programme", "call", "cycle"})
        self.assertEqual(rows["constructor"]["person"], "person1")
        self.assertIsNone(rows["role"]["end"])
        self.assertEqual(rows["call"]["contacts"], ["person1"])
        html = aois.report(snap)
        for secret in ("privateID", "privateQ", "privateScope", "privateCursor", "example.org/lab",
                       "</script><img", "Mapping grant", "aois-research/1"):
            self.assertNotIn(secret, html)
        self.assertIn(snap["revision"], html)
        self.graph["run1"]["queue"] = []
        self.data["records"] = dict(reversed(self.graph.items()))
        self.assertEqual(snap, dossiers.project(self.data))
        self.graph["person1"]["name"] = self.graph["person2"]["name"]
        renamed = dossiers.project(self.data)
        self.assertNotEqual(snap["revision"], renamed["revision"])
        self.assertEqual(list(rows), [r["id"] for r in renamed["findings"]])
        self.graph["ad"]["observation"] = "missing"
        with self.assertRaises(records.Invalid):
            dossiers.project(self.data)

    def test_projection_revalidation(self):
        snap = dossiers.project(self.data)
        snap["name"] += "!"
        with self.assertRaises(records.Invalid):
            aois.report(snap)
        for key, change in (("lab", dict(parent="lab")), ("role", dict(person="lab")),
                            ("role", dict(end="2020-01-01")), ("person1", dict(id="uni")),
                            ("cycle", dict(rolling=1)), ("call", dict(contacts=["unknown"])),
                            ("call", dict(contacts=["person1"]*2)), ("person1", dict(profile="x"))):
            bad = deepcopy(snap)
            next(row for row in bad["findings"] if row["id"] == key).update(change)
            del bad["revision"]
            bad["revision"] = dossiers.revision(bad)
            with self.assertRaises(records.Invalid):
                aois.report(bad)

    @unittest.skipUnless(os.name == "posix", "Owner-only POSIX files")
    def test_private_files(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            graph = root / "graph.json"
            graph.write_text(json.dumps(self.data))
            graph.chmod(0o600)
            out = root / "view.json"
            link = root / "linked.json"
            link.symlink_to(graph)
            for source, target in ((link, out), (graph, link), (graph, out.with_suffix(".html")),
                                   (graph, aois.ROOT / "blocked.json")):
                self.assertFalse(aois.operate(["dossier", str(source), str(target)])["ok"])
            self.assertFalse(out.exists())
            args = ["dossier", str(graph), str(out)]
            graph.chmod(0o644)
            self.assertFalse(aois.operate(args)["ok"])
            graph.chmod(0o600)
            self.assertTrue(aois.operate(args)["ok"])
            self.assertEqual(out.stat().st_mode & 0o777, 0o600)
            self.assertEqual(aois.operate(args)["error"]["code"], "exists")
            shared = root / "shared"
            shared.mkdir()
            shared.chmod(0o755)
            self.assertFalse(aois.operate(["panel", str(out), str(shared / "out.html")])["ok"])
