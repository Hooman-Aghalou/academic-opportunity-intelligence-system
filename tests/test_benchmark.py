"""I09.1 benchmark contract tests using a tiny invented audit key in temporary storage."""
import csv
import json
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmark"
sys.path.insert(0, str(ROOT / "scripts"))
import build_plugin

sys.path.insert(0, str(BENCH))
from run import coverage, digest, input_hashes, load, settings, usage
from score import ratio


def finding(identity, kind, classification, *citations, eligible=True):
    return {"id": identity, "kind": kind, "classification": classification, "eligible": eligible,
            "evidence": citations}


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory(prefix="aois-benchmark-test-")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name).resolve()
        cls.originals = cls.root / "originals"
        cls.report = cls.root / "report"
        cls.key = cls.root / "reviewer.json"
        # Deliberately incomplete unit-test data. The independently compiled benchmark key is separate.
        cls.key.write_text(json.dumps({
            "schema": "aois-benchmark-reference/1", "as_of": "2031-10-15",
            "corpus_sha256": input_hashes()["corpus.json"],
            "findings": [
                finding("test-p1", "person", "person", ("sensing", 0), ("joint", 1)),
                finding("test-p2", "person", "person", ("living", 0), ("theses", 0)),
                finding("test-previous", "opportunity", "history", ("jobs-1", 1), ("jobs-2", 2)),
            ],
        }), encoding="utf-8")
        cls.pin = digest(cls.key)
        cls.command("rehearse", cls.originals, "--reference-sha256", cls.pin, check=True)
        cls.before_score = cls.tree_digests(cls.originals)
        cls.scoring(cls.originals, cls.key, cls.report, "--reviewer-minutes", "4", check=True)

    @classmethod
    def command(cls, *arguments, check=False):
        return subprocess.run([sys.executable, "-B", str(BENCH / "run.py"), *(str(arg) for arg in arguments)],
                              check=check, capture_output=True, text=True)

    @classmethod
    def scoring(cls, run, key, output, *arguments, pin=None, check=False):
        return cls.command("score", run, key, output, "--reference-sha256", pin or cls.pin,
                           *arguments, check=check)

    @staticmethod
    def tree_digests(path):
        return {p.relative_to(path): digest(p) for p in path.rglob("*") if p.is_file()}

    def test_isolation_rotation_and_recovery_preserve_every_original(self):
        manifest = load(self.originals / "run.json")
        self.assertEqual([r["arm"] for r in manifest["runs"]], list("ABCBCACAB"))
        self.assertEqual(len(set(r["token"] for r in manifest["runs"])), 9)
        self.assertEqual(len(set(r["nonce"] for r in manifest["runs"])), 9)
        for row in manifest["runs"]:
            folder = self.originals / "blind" / row["token"]
            self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
            checkpoint = load(folder / "checkpoint.json")
            original = load(folder / "original.json")
            self.assertNotIn("arm", checkpoint)
            self.assertNotIn("arm", original)
            self.assertNotIn("nonce", checkpoint)
            self.assertNotIn("nonce", original)
            self.assertNotIn("reference_sha256", original)
            self.assertEqual(original["scenario_commitment"], checkpoint["scenario_commitment"])
            self.assertEqual(len(checkpoint["events"]), 3)
            self.assertEqual(original["events"][:3], checkpoint["events"])
            self.assertEqual(original["resumed_from_sha256"], row["checkpoint_sha256"])
            self.assertGreater(len(original["events"]), 3)
            self.assertTrue(original["coverage"]["pending_pages"])
        self.assertEqual(self.tree_digests(self.originals), self.before_score)
        self.assertEqual(
            self.command("rehearse", self.originals, "--reference-sha256", self.pin).returncode, 1,
        )
        self.assertEqual(self.tree_digests(self.originals), self.before_score)

    def test_blind_scoring_deduplicates_reports_blockers_and_leaves_empty_denominator(self):
        results = load(self.report / "aggregate.json")
        a, b, c = (results["arms"][arm]["counts"] for arm in "ABC")
        self.assertEqual([a["people_verified"], b["people_verified"], c["people_verified"]], [3, 0, 6])
        self.assertEqual([a["people_eligible"], b["people_eligible"], c["people_eligible"]], [6, 6, 6])
        self.assertEqual(b["false_merges"], 3)
        self.assertEqual(a["stale_as_open"], 3)
        self.assertGreaterEqual(a["false_open"], 6)
        self.assertEqual(c["history_verified"], 3)
        self.assertEqual(c["failed_pages"], 3)
        self.assertEqual(c["retries"], 3)
        self.assertEqual(c["requests"], 33)
        self.assertEqual(c["recovery_passes"], 3)
        self.assertEqual(c["incremental_usd"], 0)
        self.assertEqual(results["deltas"]["C-B"]["counts"]["people_verified"], 6)
        self.assertIsNone(results["arms"]["C"]["recall"]["current"])
        self.assertIsNone(results["deltas"]["C-B"]["recall_percentage_points"]["current"])
        self.assertIsNone(ratio(0, 0))
        self.assertIn("false_merges", results["release_blockers_triggered_in_rehearsal"])
        self.assertIn("false_open", results["release_blockers_triggered_in_rehearsal"])
        self.assertEqual(results["reviewer_minutes_total"], 4)
        self.assertTrue(all(value["actual_status"] == "untested" for value in results["arms"].values()))

    def test_outside_reference_is_separate_from_frozen_recall(self):
        addendum = self.root / "outside.json"
        addendum.write_text(json.dumps({
            "schema": "aois-benchmark-addendum/1", "as_of": "2031-10-15",
            "corpus_sha256": input_hashes()["corpus.json"],
            "findings": [finding("outside-one", "opportunity", "current", ("notice", 0), ("notice", 1),
                                 eligible=False)],
        }), encoding="utf-8")
        output = self.root / "with-addendum"
        self.scoring(self.originals, self.key, output, "--addendum", addendum,
                     "--addendum-sha256", digest(addendum), check=True)
        result = load(output / "aggregate.json")["arms"]["C"]
        self.assertEqual(result["counts"]["verified_outside_reference"], 3)
        self.assertEqual(result["counts"]["current_eligible"], 0)
        self.assertIsNone(result["recall"]["current"])
        self.assertIn("outside-one", (output / "private-audit.json").read_text(encoding="utf-8"))
        for suffix in ("json", "html", "csv"):
            self.assertNotIn("outside-one", (output / f"aggregate.{suffix}").read_text(encoding="utf-8"))

    def test_rejects_wrong_pins_changed_originals_and_writes_inside_run(self):
        self.assertEqual(self.scoring(self.originals, self.key, self.root / "wrong-pin", pin="0" * 64).returncode, 1)
        self.assertEqual(self.scoring(self.originals, self.key, self.originals / "nested").returncode, 1)
        copied = copytree(self.originals, self.root / "changed")
        raw = next(copied.glob("blind/*/original.json"))
        raw.write_bytes(raw.read_bytes() + b"\n")
        rejected = self.root / "rejected"
        self.assertEqual(self.scoring(copied, self.key, rejected).returncode, 1)
        self.assertFalse(rejected.exists())
        self.assertEqual(self.tree_digests(self.originals), self.before_score)

    @staticmethod
    def archive_path(run, row, filename="original.json"):
        return run / "blind" / row["token"] / filename

    @staticmethod
    def rewrite(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")
        return digest(path)

    def test_resume_rejects_rehashed_controller_with_other_scenario(self):
        copied = copytree(self.originals, self.root / "resume-swap")
        row = load(copied / "run.json")["runs"][1]
        original = self.archive_path(copied, row)
        original.unlink()
        sidecar = copied / ".resume.json"
        control = {key: row[key] for key in ("arm", "token", "nonce", "checkpoint_sha256")}
        wrong_pin = self.rewrite(sidecar, {**control, "arm": "C"})
        self.assertEqual(self.command("_resume", original.parent, sidecar, wrong_pin).returncode, 1)
        self.assertFalse(original.exists())
        self.command("_resume", original.parent, sidecar, self.rewrite(sidecar, control), check=True)
        self.assertEqual(load(original)["usage"]["requests"], 8)

    def test_score_detects_rehashed_scenario_swap_after_blind_checkpoint_check(self):
        copied = copytree(self.originals, self.root / "swapped-archive")
        manifest_path = copied / "run.json"
        manifest = load(manifest_path)
        arm_b, arm_c = manifest["runs"][1:3]
        original_path = self.archive_path(copied, arm_b)
        original = load(original_path)
        replacement = load(self.archive_path(copied, arm_c))
        for field in ("events", "usage", "coverage", "stop_reason"):
            original[field] = replacement[field]
        arm_b["original_sha256"] = self.rewrite(original_path, original)
        self.rewrite(manifest_path, manifest)
        output = self.root / "swapped-report"
        self.scoring(copied, self.key, output, check=True)
        audit = load(output / "private-audit.json")
        blind = audit["blind_results"][arm_b["token"]]
        self.assertTrue(blind["preserved_checkpoint"])
        self.assertNotIn("scenario_matches", blind)
        self.assertFalse(audit["run_attribution"][1]["scenario_matches"])
        summary = load(output / "aggregate.json")
        self.assertEqual(summary["arms"]["B"]["counts"]["recovery_passes"], 2)
        self.assertIn("failed_recovery", summary["release_blockers_triggered_in_rehearsal"])

    def test_rehashed_overrun_and_missing_evidence_remain_blockers(self):
        copied = copytree(self.originals, self.root / "lost-and-overrun")
        manifest_path = copied / "run.json"
        manifest = load(manifest_path)
        row = manifest["runs"][2]
        original_path = self.archive_path(copied, row)
        original = load(original_path)
        corpus, brief, _ = settings()
        page = corpus["pages"]["theses"]
        original["events"].append({"page": "theses", "status": page["status"], "passages": page["passages"]})
        original["usage"] = usage(original["events"], brief)
        original["coverage"] = coverage(original["events"], corpus)
        del original["claims"][0]
        row["original_sha256"] = self.rewrite(original_path, original)
        self.rewrite(manifest_path, manifest)
        output = self.root / "lost-and-overrun-report"
        self.scoring(copied, self.key, output, check=True)
        summary = load(output / "aggregate.json")
        self.assertEqual(summary["arms"]["C"]["counts"]["lost_evidence"], 1)
        self.assertGreater(summary["arms"]["C"]["counts"]["budget_violations"], 0)
        self.assertTrue({"lost_evidence", "budget_violations", "failed_recovery"}
                        <= set(summary["release_blockers_triggered_in_rehearsal"]))

    def test_full_subjects_accept_reordered_names_and_reject_date_labels(self):
        copied = copytree(self.originals, self.root / "changed-labels")
        manifest_path = copied / "run.json"
        manifest = load(manifest_path)
        row = manifest["runs"][2]
        original_path = self.archive_path(copied, row)
        original = load(original_path)
        for candidate in original["claims"]:
            if candidate["candidate"] == "doctoral":
                candidate["label"] = "2031"
            if candidate["candidate"] == "new-person":
                candidate["label"] = "Fern, Elio"
        row["original_sha256"] = self.rewrite(original_path, original)
        self.rewrite(manifest_path, manifest)
        addendum = self.root / "subjects-addendum.json"
        addition_pin = self.rewrite(addendum, {
            "schema": "aois-benchmark-addendum/1", "as_of": "2031-10-15",
            "corpus_sha256": input_hashes()["corpus.json"],
            "findings": [
                finding("test-elio", "person", "person", ("sensing-2", 0), eligible=False),
                finding("test-phd", "opportunity", "current", ("jobs-1", 0), eligible=False),
            ],
        })
        output = self.root / "labels-report"
        self.scoring(copied, self.key, output, "--addendum", addendum,
                     "--addendum-sha256", addition_pin, check=True)
        blind = load(output / "private-audit.json")["blind_results"][row["token"]]
        self.assertEqual(blind["counts"]["wrong_identities"], 1)
        self.assertEqual(blind["counts"]["false_open"], 3)  # Date label plus two calls absent from the test key.
        self.assertEqual(blind["outside_reference"], ["test-elio"])
        self.assertEqual(load(output / "aggregate.json")["arms"]["C"]["counts"]["verified_outside_reference"], 5)

    def test_aggregate_rejects_rehashed_archives_with_untrusted_categories(self):
        for field, nested in (("stop_reason", None), ("coverage", "coverage_status"), ("usage", "requests")):
            with self.subTest(field=field):
                copied = copytree(self.originals, self.root / f"canary-{field}")
                manifest_path = copied / "run.json"
                manifest = load(manifest_path)
                row = manifest["runs"][0]
                original_path = self.archive_path(copied, row)
                original = load(original_path)
                target, key = (original[field], nested) if nested else (original, field)
                canary = "PRIVATE CANARY FOR RELEASE"
                target[key] = canary
                row["original_sha256"] = self.rewrite(original_path, original)
                self.rewrite(manifest_path, manifest)
                output = self.root / f"canary-report-{field}"
                result = self.scoring(copied, self.key, output)
                self.assertEqual(result.returncode, 1)
                self.assertNotIn(canary, result.stderr + result.stdout)
                self.assertFalse(output.exists())

    def test_aggregate_excludes_labels_references_and_evidence(self):
        audit_path = self.report / "private-audit.json"
        self.assertEqual(audit_path.stat().st_mode & 0o777, 0o600)
        audit = load(audit_path)
        self.assertTrue(any(result["unmatched_references"] for result in audit["blind_results"].values()))
        self.assertTrue(all("coverage" in result for result in audit["blind_results"].values()))
        for suffix in ("json", "html", "csv"):
            body = (self.report / f"aggregate.{suffix}").read_text(encoding="utf-8")
            for value in ("test-p1", "test-previous", "Marin Vale", "jobs-1", self.pin):
                self.assertNotIn(value, body)
        html = (self.report / "aggregate.html").read_text(encoding="utf-8")
        self.assertNotIn("https://", html)
        self.assertIn("All real comparison arms are untested", html)

    def test_standalone_csv_discloses_simulation_untested_arms_and_security_scope(self):
        with (self.report / "aggregate.csv").open(encoding="utf-8", newline="") as stream:
            rows = {row["Metric"]: row for row in csv.DictReader(stream)}
        self.assertEqual(rows["Evidence type"]["Study total"], "Scripted simulation")
        self.assertEqual([rows["Actual comparison status"][arm] for arm in "ABC"], ["untested"] * 3)
        outcome = rows["Release blockers triggered in rehearsal"]["Study total"]
        self.assertIn("false_merges", outcome)
        self.assertIn("false_open", outcome)
        for suffix in ("json", "html", "csv"):
            self.assertIn("Security scanning and real participant audits were outside the rehearsal scope.",
                          (self.report / f"aggregate.{suffix}").read_text(encoding="utf-8"))

    def test_benchmark_assets_are_excluded_from_plugin_allowlist(self):
        self.assertFalse(any("benchmark" in asset for asset in build_plugin.ASSETS))


if __name__ == "__main__":
    unittest.main()
