"""Offline checks for the pilot controller's private summary audit."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmark import pilot


class LivePilotTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.rows = {
            "A": self.summary("A", "completed"),
            "B": self.summary("B", "partial"),
            "C": self.summary("C", "untested"),
        }
        self.paths = {arm: self.save(arm, summary) for arm, summary in self.rows.items()}

    def summary(self, arm, status):
        row = dict.fromkeys(pilot.LIMITS, 0)
        row.update(arm=arm, status=status, schema_version=1,
                   coverage=dict.fromkeys(pilot.CRITERIA, "untested"))
        if status != "untested":
            row.update(requests=4, pages=3, retries=1, elapsed_seconds=70)
            row["coverage"].update(map="covered", people="missing")
        return row

    def save(self, name, summary):
        path = self.root / (name + ".json")
        path.write_text(json.dumps(summary), encoding="utf-8")
        path.chmod(0o600)
        return path

    def command(self, *args, arms=None):
        paths = self.paths.values() if arms is None else arms
        return subprocess.run(
            [sys.executable, "-B", str(Path(pilot.__file__).resolve()), *map(str, paths), *map(str, args)],
            capture_output=True, text=True, check=False,
        )

    def test_partial_untested_and_write_once(self):
        out = self.root / "audit.json"
        reverse = list(reversed(self.paths.values()))
        result = self.command("--output", out, arms=reverse)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report, json.loads(out.read_bytes()))
        self.assertEqual(report["arms"]["A"]["coverage"]["people"], "missing")
        self.assertEqual(report["arms"]["B"]["status"], "partial")
        self.assertEqual(report["arms"]["C"]["status"], "untested")
        self.assertEqual(self.command("--output", out).returncode, 1)
        self.assertEqual(report, json.loads(out.read_bytes()))

    def test_performance_signed_deltas_and_checkpoint_parity(self):
        self.save("B", self.rows["B"] | {"requests": 6, "pages": 2, "elapsed_seconds": 65})
        self.save("C", self.summary("C", "completed") | {"retries": 3})
        checkpoints = []
        for arm, count in zip("ABC", (2, 2, 3)):
            snapshot = self.summary(arm, "partial")
            snapshot.update(requests=count, pages=2, elapsed_seconds=30, retries=2 if arm == "C" else 0)
            path = self.save("checkpoint-" + arm, snapshot)
            checkpoints.extend(["--checkpoint", path, sha256(path.read_bytes()).hexdigest()])
        out = self.root / "performance.json"
        result = self.command("--performance", *checkpoints, "--output", out,
                              arms=reversed(self.paths.values()))
        self.assertEqual(result.returncode, 2, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report, json.loads(out.read_bytes()))
        self.assertEqual(report["schema"], "aois-pilot-performance/1")
        self.assertEqual(report["arms"]["C"]["budget_violations"], ["retries"])
        self.assertEqual(report["checkpoint_requests"], {"A": 2, "B": 2, "C": 3})
        first, second = report["comparisons"]["B-A"], report["comparisons"]["C-B"]
        self.assertEqual(first["checkpoint_parity"], "equal-request-counts")
        self.assertEqual(second["checkpoint_parity"], "unequal")
        self.assertEqual(first["usage_delta"], {
            "requests": 2, "pages": -1, "elapsed_seconds": -5, "retries": 0, "metered_or_paid_requests": 0,
        })
        self.assertEqual(second["usage_delta"]["requests"], -2)
        self.assertEqual(second["usage_delta"]["retries"], 2)
        self.assertIn("verified_recall", report["unavailable_from_declarations"])
        self.assertIn("Incremental benefit undetermined", report["conclusion"])
        self.assertEqual(self.command("--performance", "--output", out).returncode, 1)

    def test_performance_keeps_untested_unknown_and_missing_checkpoint_visible(self):
        result = self.command("--performance")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["arms"]["B"]["status"], "partial")
        self.assertEqual(report["arms"]["B"]["coverage"]["people"], "missing")
        self.assertEqual(report["comparisons"]["B-A"]["checkpoint_parity"], "missing")
        self.assertEqual(report["comparisons"]["B-A"]["usage_delta"]["pages"], 0)
        self.assertEqual(report["comparisons"]["C-B"]["checkpoint_parity"], "untested")
        self.assertEqual(report["comparisons"]["C-B"]["usage_delta"], dict.fromkeys(pilot.LIMITS))
        self.assertIsNone(report["checkpoint_requests"]["A"])
        self.assertNotIn("comparisons", json.loads(self.command().stdout))

    def test_equal_ceilings_pass_and_violation_is_reported(self):
        self.rows["B"].update(pilot.LIMITS)
        self.save("B", self.rows["B"])
        self.assertEqual(self.command().returncode, 0)
        self.rows["B"].update(requests=41, pages=31, retries=3,
                              elapsed_seconds=1801, metered_or_paid_requests=1)
        self.save("B", self.rows["B"])
        result = self.command()
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(set(json.loads(result.stdout)["arms"]["B"]["budget_violations"]),
                         set(pilot.LIMITS))

    def test_pinned_checkpoint_rejects_mutation_and_decreasing_usage(self):
        checkpoint = self.summary("A", "partial")
        path = self.save("checkpoint", checkpoint)
        pin = sha256(path.read_bytes()).hexdigest()
        result = self.command("--checkpoint", path, pin)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["arms"]["A"]["checkpoint"],
                         "pinned-counters-consistent")
        self.assertEqual(self.command("--checkpoint", path, pin,
                                      "--checkpoint", path, pin).returncode, 1)
        checkpoint["pages"] += 1
        self.save("checkpoint", checkpoint)
        self.assertEqual(self.command("--checkpoint", path, pin).returncode, 1)
        new_pin = sha256(path.read_bytes()).hexdigest()
        self.assertEqual(self.command("--checkpoint", path, new_pin).returncode, 1)

    def test_checkpoint_subcounters_fit_the_additional_requests(self):
        for counter in pilot.REQUEST_SUBCOUNTERS:
            with self.subTest(counter=counter):
                checkpoint = self.summary("A", "partial")
                checkpoint.update(requests=6, **{counter: 0})
                path = self.save("checkpoint", checkpoint)
                pin = sha256(path.read_bytes()).hexdigest()
                final = self.rows["A"] | {"requests": 7, counter: 2}
                self.save("A", final)
                self.assertEqual(self.command("--checkpoint", path, pin).returncode, 1)

    def test_warns_when_supplied_checkpoints_have_unequal_request_counts(self):
        first = self.summary("A", "partial") | {"requests": 3}
        second = self.summary("B", "partial") | {"requests": 3}
        a = self.save("checkpoint-a", first)
        b = self.save("checkpoint-b", second)
        pin_a = sha256(a.read_bytes()).hexdigest()
        result = self.command("--checkpoint", a, pin_a, "--checkpoint", b,
                              sha256(b.read_bytes()).hexdigest())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["warnings"], [])

        second["requests"] += 1
        self.save("checkpoint-b", second)
        result = self.command("--checkpoint", a, pin_a, "--checkpoint", b,
                              sha256(b.read_bytes()).hexdigest())
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["warnings"], ["unequal-checkpoint-request-counts"])
        self.assertEqual(report["arms"]["A"]["checkpoint"], "pinned-counters-consistent")
        self.assertEqual(report["arms"]["B"]["checkpoint"], "pinned-counters-consistent")

    def test_rejects_inconsistent_or_disclosing_summaries(self):
        private_marker = "PRIVATE-MARKER"
        for arm, change in (
            ("A", {"target": private_marker}),
            ("A", {"coverage": self.rows["A"]["coverage"] | {"map": private_marker}}),
            ("A", {"requests": True}),
            ("A", {"pages": 5}),
            ("B", {"retries": 5}),
            ("C", {"pages": 1}),
            ("C", {"coverage": self.rows["C"]["coverage"] | {"map": "covered"}}),
        ):
            with self.subTest(arm=arm, keys=list(change)):
                self.save(arm, self.rows[arm] | change)
                result = self.command()
                self.assertEqual(result.returncode, 1)
                self.assertNotIn(private_marker, result.stdout + result.stderr)
                self.save(arm, self.rows[arm])
        original = self.paths["A"].read_text(encoding="utf-8")
        self.paths["A"].write_text(original[:-1] + ', "arm":"A"}', encoding="utf-8")
        self.assertEqual(self.command().returncode, 1)

    def test_rejects_duplicates_and_git_paths(self):
        self.assertEqual(self.command(arms=[self.paths["A"], self.paths["A"],
                                            self.paths["C"]]).returncode, 1)
        git_root = self.root / "repository"
        git_root.mkdir(mode=0o700)
        (git_root / ".git").write_text("gitdir: fictional", encoding="utf-8")
        rejected = git_root / "audit.json"
        self.assertEqual(self.command("--output", rejected).returncode, 1)
        self.assertFalse(rejected.exists())


if __name__ == "__main__":
    unittest.main()
