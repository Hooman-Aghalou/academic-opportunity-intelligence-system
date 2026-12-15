from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

from scripts import aois, sources as s


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.registry, self.pack = s.catalog()
        self.ledger = s.blank(self.registry, self.pack)

    def audit(self):
        return s.audit(self.registry, self.pack, self.ledger)

    def instance(self, name, source, original=None):
        self.ledger["scope"] = "Example institution"
        self.ledger["instances"][name] = dict(source=source, original=original,
                                              url=f"https://example.org/{name}")

    def record(self, name, **updates):
        row = dict(instance=name, language="en", observed="2026-01-02", provider="native",
                   status="inspected", pages=1, filters=[], gap=None, cursor=None,
                   reference="example-observation", years=None, delegation_reference=None,
                   access_reference=name)
        row.update(updates)
        self.ledger["observations"].append(row)
        self.ledger["access"][name] = dict(instance=name, provider="native", surface="local-a",
                                           checked="2026-01-02", valid_through="2026-01-02",
                                           reference="example-check", terms_reference="example-terms",
                                           free_units=1, unit="request", incremental_spend_usd=0,
                                           gap_review=None)
        return row

    def row(self, name):
        return next(r for r in self.audit()["rows"] if r["instance"] == name and r["language"] == "en")

    def test_initial_scope_no_target(self):
        result = self.audit()
        self.assertEqual(result["counts"], {"uninspected": 60})
        self.assertEqual((result["unresolved"], result["requests"]), (60, 0))
        self.assertFalse(result["live_authorized"])
        self.assertIsNone(self.ledger["scope"])
        self.assertEqual(self.pack["country"], "NO")
        self.assertEqual(set(self.pack["routes"]), s.ROUTES)
        for group in self.pack["routes"].values():
            self.assertEqual(set(group["terms"]), {"nb", "nn", "en"})
        self.assertIn("masteroppgåve", self.pack["routes"]["masters"]["terms"]["nn"])
        self.assertIn("jobbnorge", self.pack["routes"]["research"]["sources"])
        self.assertEqual({k for row in result["rows"] for k in row["routes"]}, s.ROUTES)
        directory = next(row for row in result["rows"] if row["source"] == "staff")
        self.assertIn("people", directory["channels"])
        self.assertEqual(directory["routes"], [])
        self.assertTrue({"projects", "nva", "theses", "staff", "past"} <= self.pack["sources"].keys())

    def test_registry_rejects_bad_config(self):
        cases = [
            (self.registry["policy"], "live", True),
            (self.registry["policy"], "incremental_spend_usd", 1),
            (self.registry["providers"]["apify"], "mode", "primary"),
            (self.registry["providers"]["native"], "readiness", ["invented"]),
            (self.registry["families"]["mirror"], "authority", "issuer"),
            (self.pack["sources"]["nva"], "candidate_hosts", ["https://bad.example/api"]),
            (self.pack["sources"]["projects"], "verified_at", "2026-01-01"),
            (self.pack["routes"]["doctoral"], "sources", ["missing"]),
            (self.pack["routes"]["visiting"], "sources", ["exchange", "exchange"]),
            (self.pack["routes"]["funding"], "sources", ["projects"]),
            (self.pack["routes"]["teaching"]["terms"], "nb", [])]
        for target, key, value in cases:
            with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                s.validate(self.registry, self.pack)

    def test_lineage_and_delegation(self):
        self.instance("employer", "hr")
        self.instance("posting", "jobbnorge", "employer")
        self.instance("copy", "boards", "posting")
        self.instance("archive", "past", "copy")
        posting = self.record("posting")
        self.record("copy")
        self.record("archive")
        self.assertIn("delegation_unconfirmed", self.row("posting")["issues"])
        posting["delegation_reference"] = "employer-link"
        self.assertFalse(self.row("posting")["issues"])
        self.assertEqual(self.row("copy")["authority"], "mirror")
        self.assertEqual(self.row("copy")["lineage_root"], "employer")
        self.assertEqual(self.row("archive")["authority"], "historical")
        self.assertIn("period_unknown", self.row("archive")["issues"])
        self.ledger["instances"]["posting"]["original"] = "copy"
        with self.assertRaises(ValueError):
            self.audit()

    def test_cycle_and_missing_original(self):
        self.instance("a", "boards")
        self.instance("b", "boards", "a")
        self.assertIn("original_unresolved", self.row("b")["issues"])
        for link in ("b", "missing", "a"):
            self.ledger["instances"]["a"]["original"] = link
            with self.assertRaises(ValueError):
                self.audit()

    def test_partial_pages_and_retry(self):
        self.instance("arts", "staff")
        self.instance("engineering", "staff")
        first = self.record("arts", status="partial", gap="next page", cursor="page-2")
        self.assertEqual(self.row("arts")["cursor"], "page-2")
        self.record("arts", status="rate_limited", pages=0, gap="wait", access_reference=None)
        saved = deepcopy(self.ledger)
        self.assertEqual(self.row("arts")["attempts"], [0, 1])
        self.assertEqual(self.audit()["unresolved"], 63)
        self.assertEqual(saved, self.ledger)
        self.assertEqual(first["cursor"], "page-2")
        self.record("arts")
        self.assertEqual(self.audit()["unresolved"], 62)
        self.assertEqual(self.row("engineering")["status"], "uninspected")
        self.ledger["observations"][-1]["observed"] = "2026-01-01"
        with self.assertRaises(ValueError):
            self.audit()

    def test_empty_failures_and_gaps_are_visible(self):
        self.instance("project", "projects")
        observation = self.record("project")
        self.assertIn("period_unknown", self.row("project")["issues"])
        for status in s.STATES - {"inspected"}:
            observation.update(status=status, pages=0, gap="scope remains open")
            self.assertIn(status, self.row("project")["issues"])
        observation.update(status="budget_unknown", gap="limit unknown", access_reference=None)
        self.ledger["access"].clear()
        self.assertEqual(self.audit()["unresolved"], 60)

    def test_bad_observations(self):
        self.instance("dir", "staff")
        obs = self.record("dir")
        for bad in (dict(language="da"), dict(instance="missing"), dict(cursor="more"),
                    dict(pages=True), dict(pages=0), dict(gap="some remain"),
                    dict(access_reference=None), dict(status="blocked"), dict(status="open"),
                    dict(provider="unknown"), dict(observed="2026-02-31"),
                    dict(delegation_reference="anything")):
            with self.subTest(bad=bad), patch.dict(obs, bad), self.assertRaises(ValueError):
                self.audit()

    def test_limits_scope_and_provenance(self):
        self.instance("dir", "staff")
        self.instance("dir2", "staff")
        obs = self.record("dir")
        check = self.ledger["access"]["dir"]
        for bad in (dict(checked="2026-01-03"), dict(valid_through="2026-01-01"),
                    dict(surface="unknown"), dict(provider="firecrawl"), dict(instance="dir2"),
                    dict(free_units=None), dict(free_units=False), dict(incremental_spend_usd=1)):
            with self.subTest(bad=bad), patch.dict(check, bad), self.assertRaises(ValueError):
                self.audit()
        obs["provider"] = check["provider"] = "apify"
        with self.assertRaises(ValueError):
            self.audit()
        check["gap_review"] = "audited exception reference"
        self.assertFalse(self.audit()["live_authorized"])

    def test_pins_and_bad_urls(self):
        self.instance("directory", "staff")
        for url in ("javascript:void(0)", "https://name:secret@example.org", "https://bad port/",
                    "https://example.org:invalid/"):
            with patch.dict(self.ledger["instances"]["directory"], url=url), self.assertRaises(ValueError):
                self.audit()
        self.pack["version"] = "1.1.0"
        with self.assertRaises(ValueError):
            self.audit()

    def test_offline_cli_and_private_paths(self):
        def run(*extra):
            argv = ["aois", "sources", "--country", "no", "--offline", *map(str, extra)]
            with patch("sys.argv", argv), redirect_stdout(StringIO()) as log:
                aois.main()
            self.assertIn("0 requests", log.getvalue())
        with TemporaryDirectory() as tmp, patch("socket.socket", side_effect=AssertionError), \
                patch("socket.getaddrinfo", side_effect=AssertionError):
            ledger, out = Path(tmp) / "ledger.json", Path(tmp) / "audit.json"
            run("--output", ledger)
            run("--ledger", ledger, "--output", out)
            self.assertEqual(json.loads(out.read_bytes()), self.audit())
            with self.assertRaises(FileExistsError):
                run("--output", ledger)
            with self.assertRaises(ValueError):
                run("--output", aois.ROOT / "bad.json")
            with self.assertRaises(ValueError):
                run("--ledger", aois.ROOT / "config/defaults.json")
