from copy import deepcopy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import aois, planner as p, profiles, sources, vocabulary as v


def result(key, **overrides):
    row = dict(task=key, cursor=None, status="done", next=None, observed="2026-01-02",
               reference="observation-1", results=["lead-1", "lead-2"], gap=None)
    row.update(overrides)
    return row


class PlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request = json.loads((aois.ROOT / "tests/fixtures/interests-example.json").read_bytes())
        cls.plan = p.start("Example University", cls.request, 4)

    def test_inventory(self):
        plan = self.plan
        tasks = plan["tasks"]
        expansion = plan["expansion"]
        queries = {q["id"]: q for q in expansion["queries"]}
        self.assertEqual({q["id"] for q in queries.values() if q["status"] != "review"},
                         {t["reason"] for t in tasks if t["family"] == "text"})
        for t in tasks:
            if t["family"] == "text":
                self.assertEqual(t["query"], queries[t["reason"]]["text"])
            if t["review"]:
                self.assertIsNone(t["query"])
            else:
                self.assertLessEqual(len(t["query"]), 120)
                self.assertLessEqual(len(t["query"].split()), 12)
        works = {t["query"] for t in tasks if t["source"] == "works"}
        self.assertTrue({"AI agents", "computer vision", "remote sensing", "télédétection"} <= works)
        self.assertNotIn("estuarine soundscapes", works)
        self.assertIn("unmapped", {r["issue"] for r in expansion["review"]})
        self.assertTrue({"nb", "nn"} <= set(expansion["request"]["languages"]))
        self.assertEqual(len(tasks), len(plan["progress"]["frontier"]) + len(plan["review_tasks"]))
        self.assertEqual(plan["requests"], 0)
        self.assertFalse(plan["live_authorized"])

    def test_coverage(self):
        tasks = self.plan["tasks"]
        registry, pack = sources.catalog()
        self.assertEqual({(s, lang) for s in pack["sources"] for lang in pack["languages"]},
                         {(t["source"], t["language"]) for t in tasks if t["family"] == "institution"})
        self.assertTrue({"past", "works", "projects", "theses", "hr"} <=
                        {t["source"] for t in tasks if t["reason"] == "all_periods"})
        planned = {(t["source"], t["language"], t["query"], t["reason"]) for t in tasks}
        for name, route in pack["routes"].items():
            for lang, words in route["terms"].items():
                for word in words:
                    for source in route["sources"]:
                        self.assertIn((source, lang, word, name), planned)
        self.assertEqual(set(self.plan["route_checks"]), sources.ROUTES)

    def test_topic_filters_and_unmapped_directions(self):
        req = dict(self.request, include_all=False, seeds=self.request["seeds"][:1])
        bindings = dict(institution="Example", affiliation=dict(id="I123", reference="fixture"),
                        topics=dict(vision=[dict(id="T12", reference="fixture"),
                                            dict(id="T13", reference="fixture")]))
        plan = p.start("Example", req, 0, bindings)
        self.assertTrue(plan["expansion"]["frontier"])
        self.assertTrue(plan["progress"]["exhausted"])
        topics = [t for t in plan["tasks"] if t["family"] == "topic"]
        self.assertEqual({"T12", "T13"}, {t["query"] for t in topics if not t["review"]})
        self.assertTrue(all(t["institution_filter"] == "I123" for t in topics))
        self.assertEqual(set(plan["expansion"]["paths"]), {t["reason"] for t in topics})
        unresolved = p.start("Example", req, 0, dict(bindings, affiliation=None))
        self.assertTrue(all(t["review"] for t in unresolved["tasks"] if t["family"] == "topic"))
        self.assertRaises(ValueError, p.start, "Wrong", req, 0, bindings)
        bindings["topics"]["vision"][0]["id"] = "unverified name"
        self.assertRaises(ValueError, p.start, "Example", req, 0, bindings)

    def test_profile_isolation_and_route_selection(self):
        doc = dict(profile="a"*32, content=dict(facts={}, interests=[],
                   preferences=dict(as_of="2026-01-01", regions={}, start_window=None,
                                    funding="any_support", routes=["masters"])))
        scope = profiles.project(doc, "b"*64, "scope")
        plan = p.start("Example", scope, 1)
        self.assertEqual(set(plan["route_checks"]), {"masters"})
        self.assertTrue(any(t["source"] == "staff" for t in plan["tasks"]))
        self.assertTrue(all("a"*32 not in (t["query"] or "") for t in plan["tasks"]))
        other = p.start("Example", dict(scope, profile="c"*32), 1)
        self.assertNotEqual(plan["tasks"][0]["id"], other["tasks"][0]["id"])
        scope["route_terms_en"]["masters"].append("Injected")
        self.assertRaises(ValueError, p.start, "Example", scope, 1)
        self.assertRaises(ValueError, p.start, "Example", dict(scope, live_authorized=True), 1)

    def test_page_budget_and_retry(self):
        plan = dict(tasks=[dict(id="q", review=None)])
        def batch(rows, retry=False):
            return dict(results=rows, retry=["q"] if retry else [], budget=3)
        history = [batch([]), batch([result("q", status="partial", next="p2")])]
        self.assertRaises(ValueError, p.replay, plan, history + [history[1]])
        self.assertRaises(ValueError, p.replay, plan, history + [
            batch([result("q", cursor="p2", status="partial", next="p2")])])
        history.append(batch([result("q", cursor="p2", status="blocked", gap="offline", results=[])]))
        self.assertEqual(p.replay(plan, history)["blocked"], {"q": "p2"})
        last = result("q", cursor="p2")
        self.assertRaises(ValueError, p.replay, plan, history + [batch([last], True)])
        history.append(batch([], True))
        self.assertEqual(p.replay(plan, history)["preview"], [dict(task="q", cursor="p2")])
        state = p.replay(plan, history + [batch([last])])
        self.assertEqual(state["used"], 3)
        self.assertFalse(state["frontier"])
        self.assertEqual(state["batches"][1]["results"][0]["results"], ["lead-1", "lead-2"])

    def test_private_pack_and_long_phrase(self):
        pack = v.technical()
        phrase = "extra " * 13 + "word"
        pack["concepts"]["vision"]["aliases"].append(phrase)
        req = dict(self.request, include_all=False, seeds=self.request["seeds"][:1])
        plan = p.start("Example", req, 0, pack=pack)
        self.assertIn(phrase, [q["text"] for q in plan["expansion"]["queries"]
                               if q["status"] == "review"])
        self.assertFalse(any(t["query"] == phrase for t in plan["tasks"]))
        restored = p.resume(json.loads(json.dumps(plan, sort_keys=True)), v.digest(plan), 1)
        self.assertEqual(restored["tasks"], plan["tasks"])
        self.assertEqual(len(restored["progress"]["preview"]), 1)

    def test_empty_stays_unresolved(self):
        task = self.plan["progress"]["preview"][0]["task"]
        row = result(task, status="empty", results=[], gap="Check alternate spelling")
        rev = v.digest(self.plan)
        saved = p.resume(self.plan, rev, submission=dict(revision=rev, results=[row], retry=[]))
        self.assertIn(task, saved["progress"]["blocked"])
        self.assertEqual(saved["coverage"], "partial")
        self.assertEqual(saved["progress"]["used"], 1)

    def test_bad_receipts(self):
        plan = dict(tasks=[dict(id=k, review=None) for k in ("a", "b", "c")])
        for rows in ([result("c")], [result("a")]*2, [result("a", next="x")],
                     [result("a", status="empty", results=[])], [result("a", observed="yesterday")]):
            self.assertRaises(ValueError, p.replay, plan, [dict(results=[], retry=[], budget=2),
                                                         dict(results=rows, retry=[], budget=4)])
        for budget in (-1, True, 2.5):
            self.assertRaises(ValueError, p.replay, plan, [dict(results=[], retry=[], budget=budget)])

    def test_resume_and_integrity(self):
        plan = self.plan
        revision = v.digest(plan)
        preview = plan["progress"]["preview"]
        rows = [result(t["task"]) for t in preview]
        submission = dict(revision=revision, results=rows, retry=[])
        saved = p.resume(plan, revision, submission=submission)
        self.assertTrue(saved["progress"]["exhausted"])
        self.assertEqual(saved["progress"]["frontier"], plan["progress"]["frontier"][4:])
        self.assertRaises(ValueError, p.resume, saved, revision)
        self.assertRaises(ValueError, p.resume, saved, v.digest(saved), 8, submission)
        more = p.resume(saved, v.digest(saved), 6)
        self.assertEqual(more["progress"]["preview"], plan["progress"]["frontier"][4:6])
        self.assertEqual(more["coverage"], "partial")
        damaged = deepcopy(saved)
        damaged["tasks"].pop()
        self.assertRaises(ValueError, p.resume, damaged, v.digest(damaged))

    def test_offline_cli(self):
        with tempfile.TemporaryDirectory() as folder, patch("socket.socket", side_effect=AssertionError):
            src, dst = Path(folder)/"input.json", Path(folder)/"test.aois-plan.json"
            src.write_text(json.dumps(self.request))
            args = ["aois", "plan", "--offline", "start", "--institution", "Example University",
                    "--country", "no", "--budget", "4", str(src), str(dst)]
            with patch("sys.argv", args), redirect_stdout(io.StringIO()):
                aois.main()
                self.assertEqual(aois.load(dst), self.plan)
                self.assertRaises(FileExistsError, aois.main)
                args[-1] = str(aois.ROOT / "forbidden.aois-plan.json")
                self.assertRaises(ValueError, aois.main)
