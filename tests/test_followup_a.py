"""Synthetic-only I17.1 rehearsal against a frozen packaged I16 export."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from benchmark import followup_a as work
import test_pilot_a as fixture


class FollowUp(fixture.test_investigation.Rehearsal, fixture.test_plugin.PluginFixture):
    cli = fixture.PilotA.cli
    call = fixture.PilotA.call
    freeze = fixture.PilotA.freeze

    def test_operator(self):
        self.build()
        self.reference = fixture.save(self.root / "key.json", fixture.key())
        descriptor = self.freeze("first", True)
        case = fixture.save(self.root / "descriptor.json", descriptor)
        plain = work.prepare(case)
        self.assertIn("box", plain["projection"]["quarantined"])
        self.assertIn("usage_unknown", plain["budget"]["blockers"])
        queue = plain["queue"]
        self.assertEqual(len(queue["planned"]), 12)
        self.assertEqual({row["channel"] for row in queue["planned"]}, set(work.PASSES) | {"source_review"})
        self.assertEqual({row["language"] for row in queue["planned"]}, {"en", "nb", "nn"})
        self.assertTrue(queue["source_gaps"])
        self.assertGreater(len({row.get("unit") for row in queue["planned"] if "unit" in row}), 1)
        self.assertTrue(queue["source_gaps"][0]["observations"])
        self.assertTrue(queue["deferred"])
        all_tasks = queue["planned"] + queue["deferred"]
        self.assertEqual(len(all_tasks), 12 * sum(v["kind"] == "unit" for v in plain["projection"]["leads"].values())
                         + len(queue["source_gaps"]))
        self.assertTrue(queue["pending_work"])
        alternate = fixture.save(self.root / "alternate.json", self.freeze("second", False))
        self.assertTrue(queue == work.prepare(alternate)["queue"])
        snapshot = work.pilot.original(case)[2]
        snapshot["sources"]["languages"].pop("nn")
        snapshot["branches"]["unfinished"] = ["hidden"]
        smaller = work.follow_up(snapshot, 2)
        self.assertEqual(len(smaller["planned"]), 2)
        pairs = [(r["unit"], r["language"], r["channel"]) for r in smaller["planned"] + smaller["deferred"]
                 if "unit" in r]
        self.assertEqual(pairs[0][0], "hidden")
        self.assertEqual(len(pairs), len(set(pairs)))
        for unit in snapshot["inventory"]["unit"]:
            self.assertEqual(sum(row[0] == unit for row in pairs), 8)
        for limit in (False, 0, 41):
            with self.assertRaises(ValueError):
                work.follow_up(snapshot, limit)
        usage = fixture.ledger(descriptor["input_sha256"])
        usage["provenance"]["prior_observations"] = len(work.pilot.original(case)[2]["sources"]["observations"])
        log = fixture.save(self.root / "actions.json", usage)
        review = fixture.save(self.root / "review.json", fixture.verdict(case[1], self.reference[1]))
        outcome = work.pilot.assess(case, alternate_case=alternate, usage_pair=log,
                                    review_pair=review, reference_pair=self.reference)
        audit = fixture.save(self.root / "report.json", outcome)
        raw = fixture.save(self.root / "extracts.json", {"read": {"Table 1": "Past call.\nClosed."}})
        row = dict(schema="aois-decisions-a/1", case_sha256=case[1], excerpts_sha256=raw[1],
                   evidence={"box": [dict(locator="Table 1", excerpt="Past call.", subjects=["job"])]})
        decisions = fixture.save(self.root / "decision.json", row)
        output = self.root / "proposal.json"
        command = [sys.executable, "-B", str(Path(work.__file__)), "--case", *case, "--excerpts", *raw,
                   "--decisions", *decisions, "--usage", *log, "--audit", *audit, "--review", *review,
                   "--reserve-seconds", "300", "--output", str(output)]
        run = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (2, "blocked\n", ""))
        result = json.loads(output.read_bytes())
        self.assertEqual(result["queue"], queue)
        self.assertFalse(result["release_authorized"])
        self.assertEqual(result["projection"]["citations"]["box"][0]["excerpt"], "Past call.")
        self.assertEqual(result["budget"]["used"]["elapsed_seconds"], 86400)
        self.assertIn("elapsed_seconds", result["budget"]["blockers"])
        self.assertEqual(result["budget"]["review_seconds"], 45)
        self.assertFalse(result["budget"]["additional_work_allowed"])
        self.assertEqual(work.pilot.read(audit), outcome)
        pins = result["pins"]
        original = work.pilot.read(review)
        without_window = work.budget(descriptor, pins, outcome, usage, None, 300)
        self.assertEqual(without_window["used"]["elapsed_seconds"], 165)
        self.assertIn("review_window_unknown", without_window["blockers"])
        missing = dict(outcome, usage=dict(outcome["usage"], prior_results=None))
        self.assertIn("unreconciled_usage", work.budget(descriptor, pins, missing, usage, original, 300)["blockers"])
        for moment in ("2026-02-03T10:03:01Z", "2026-02-03T09:00:00Z", "9999-12-30T00:00:00Z"):
            with self.assertRaises(ValueError):
                work.budget(descriptor, pins, outcome, usage, dict(original, reviewed_at=moment), 300)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
        for key in ("case_sha256", "excerpts_sha256"):
            bad = fixture.save(self.root / "bad.json", dict(row, **{key: "0" * 64}))
            with self.assertRaises(ValueError):
                work.prepare(case, excerpts=raw, decisions=bad)
        with self.assertRaises(ValueError):
            work.prepare(case, audit=audit, usage=log, review=fixture.save(self.root / "wrong.json", {}))


class Controls(unittest.TestCase):
    def test_evidence(self):
        graph = fixture.test_research_audit.inputs()[0]["records"]
        originals = {"read": {"A": "Earlier intake. Closed.", "B": "Amount unknown."}}
        choice = dict(locator="A", excerpt="Earlier intake.", subjects=["job"])
        second = dict(locator="B", excerpt="Amount unknown.", subjects=["terms"])
        report = work.projection(graph, originals, {"box": [choice, second]})
        self.assertEqual(len(report["citations"]["box"]), 2)
        self.assertEqual(report["leads"]["job"]["state"], "uncertain")
        self.assertEqual(report["actionable"], [])
        self.assertTrue(report["semantic_review_required"])
        self.assertIn("open", report["held"])
        self.assertIn("prior", report["held"])
        self.assertNotIn(graph["box"]["passage"], json.dumps(report))
        self.assertIn("box", work.projection(graph, {}, {"box": []})["quarantined"])
        for bad in (dict(choice, excerpt="Earlier  intake."), dict(choice, excerpt=" "),
                    dict(choice, subjects=["lead"]), dict(choice, subjects=[]), dict(choice, locator="B"),
                    dict(choice, observation="other"), dict(choice, subjects=["job", "job"])):
            with self.subTest(bad=bad), self.assertRaises((ValueError, KeyError)):
                work.projection(graph, originals, {"box": [bad]})
        with self.assertRaises(KeyError):
            work.projection(graph, {"units-en": originals["read"]}, {"box": [choice]})
        with self.assertRaises(ValueError):
            work.projection(graph, originals, {"open": [choice]})

    def test_reserve_and_caps(self):
        limits = dict(work.pilot.LIMITS, spend_usd_micros=0)
        used = dict(limits, elapsed_seconds=1499)
        next_step = dict.fromkeys(limits, 0)
        next_step["elapsed_seconds"] = 1
        self.assertTrue(work.preflight(used, next_step, 300)["within_limits"])
        for counter in limits:
            step = dict(next_step)
            step[counter] += 1
            self.assertFalse(work.preflight(used, step, 300)["within_limits"])
        for bad in (-1, 0, True, 1.5):
            with self.assertRaises(ValueError):
                work.preflight(used, next_step, bad)
        self.assertFalse(work.preflight(used, next_step, None)["within_limits"])
        self.assertFalse(work.preflight({}, next_step, 300)["within_limits"])
