"""Synthetic checks of the I09.2 offline decision and privacy boundaries."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from benchmark import readiness as readiness_cli

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "benchmark" / "readiness.py"
FAMILIES = json.loads((ROOT / "config" / "sources" / "registry.json").read_text())["families"]
DATE = "2026-01-02T12:00:00Z"
EARLY = "2026-01-02T10:00:00Z"
CHECKED = "2026-01-02T11:00:00Z"
EXPIRY = "2026-01-02T13:00:00Z"
PRIOR_CONSENT = "2026-01-02T08:00:00Z"
PRIOR_OBSERVATION = "2026-01-02T09:00:00Z"
PRIOR_EXPIRY = "2026-01-02T09:30:00Z"


def proof(ref, checked=CHECKED, expires=EXPIRY):
    return {"reference": ref, "checked": checked, "expires": expires}


def route(operation, **changes):
    row = {
        "provider": "native", "operation": operation, "client": "local-a",
        "client_ref": "private-client-12", "scope_ref": "private-scope",
        "account_ref": "private-account", "requirement": "required", "decision": "selected",
        "decision_ref": None, "basis": "actual", "state": "verified", "evidence": proof("route-" + operation),
        "consent_ref": "preflight-proof", "terms_ref": "route-terms", "cost": "zero",
        "top_up": "not-applicable", "allowance_ref": None, "planned_units": 0, "gap_ref": None,
    } | changes
    binding = readiness_cli.route_binding(row)
    return row | {"consent_binding": binding, "observation_binding": binding}


def metered_route(operation="works", **changes):
    row = route(operation, **({
        "provider": "openalex", "requirement": "optional", "planned_units": 4,
        "allowance_ref": "pool", "top_up": "disabled", "consent_ref": "earlier-" + operation,
        "evidence": proof("metered-" + operation, PRIOR_OBSERVATION),
        "prior_consent": proof("earlier-" + operation, PRIOR_CONSENT, PRIOR_EXPIRY),
    } | changes))
    row["reconfirmation"] = proof("zero-use-" + operation) | {
        "binding": row["consent_binding"], "consent_ref": "preflight-proof",
        "metered_requests": 0, "metered_units": 0,
    }
    return row


def allowance(**changes):
    return {"reference": "pool", "provider": "openalex", "account_ref": "private-account", "unit": "request",
            "remaining": 26, "reserved": 2, "reset_at": EXPIRY, "evidence": proof("allowance"),
            "shared_budget_ref": "shared-queue"} | changes


def source(family, **changes):
    return {
        "family": family, "language": "en", "scope_ref": "private-scope", "target_ref": "private-target",
        "route": 1, "requirement": "required", "basis": "actual", "state": "verified",
        "evidence": proof("source-proof"), "terms_ref": "source-terms", "gap_ref": None,
    } | changes


def record():
    # These fixtures model the syntax of an actual attestation without observing any actual service.
    return {
        "schema": readiness_cli.SCHEMA, "client": "local-a", "client_ref": "private-client-12",
        "preflight": proof("preflight-proof", EARLY),
        "usage": {"incremental_spend_usd": 0, "metered_requests": 0, "metered_units": 0,
                  "paid_actions": 0, "pilot_started": False},
        "target": {"state": "agreed", "reference": "private-target", "agreement": proof("target-proof", EARLY),
                   "scope_ref": "private-scope", "country_pack": "available", "manual_plan_ref": None,
                   "languages": ["en"], "pilot_limits": {"agreement": proof("cap-proof"),
                       "scope_ref": "private-scope", "incremental_spend_usd": 0,
                       "requests": 40, "credits": 0, "pages": 20, "retries": 2, "elapsed_seconds": 100}},
        "routes": [route("search"), route("inspect")],
        "sources": [source(family) for family in ("structure", "directory", "employment", "repository")],
        "allowances": [],
    }


def assess(data):
    return readiness_cli.assess(data, moment=datetime.fromisoformat(DATE.replace("Z", "+00:00")),
                                families=FAMILIES)


class LiveReadinessTests(unittest.TestCase):
    def test_verified_native_routes_can_reach_separate_review(self):
        result = assess(record())
        self.assertEqual(result["status"], "ready-for-separate-review")
        self.assertEqual(result["blockers"], [])
        self.assertFalse(result["pilot_authorized"])
        self.assertFalse(result["validator_performed_live_operations"])
        self.assertTrue(all(row["status"] == "verified" for row in result["sources"]))

    def test_preflight_remains_useful_with_an_unapproved_or_deferred_target(self):
        for state in ("unapproved", "deferred"):
            data = record()
            data["target"].update(state=state, reference=None, agreement=None, pilot_limits=None)
            data["sources"] = []
            result = assess(data)
            self.assertEqual(result["status"], "blocked")
            self.assertIn("target-agreement-missing", result["blockers"])
            self.assertIn("pilot-ceilings-missing", result["blockers"])
            self.assertTrue(all(row["status"] == "verified" for row in result["routes"]))
            self.assertFalse(result["pilot_authorized"])

    def test_no_evidence_is_valid_input_and_blocks(self):
        data = record()
        data.update(client_ref=None, preflight=None, routes=[], sources=[])
        data["target"].update(state="deferred", reference=None, agreement=None, scope_ref=None,
                              languages=[], country_pack="unknown", pilot_limits=None)
        data["usage"] = dict.fromkeys(data["usage"])
        result = assess(data)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("preflight-zero-use-unverified-or-exceeded", result["blockers"])
        self.assertIn("client-revision-unknown", result["blockers"])
        self.assertIn("preflight-missing-evidence", result["blockers"])

    def test_agreed_target_and_zero_spend_do_not_supply_pilot_ceilings(self):
        data = record()
        data["target"]["pilot_limits"] = None
        result = assess(data)
        self.assertEqual(result["target_state"], "agreed")
        self.assertEqual(result["blockers"], ["pilot-ceilings-missing"])
        self.assertFalse(result["pilot_authorized"])

    def test_nonzero_or_unknown_counters_and_pilot_started_block(self):
        for key, value in (("incremental_spend_usd", 1), ("metered_requests", 1), ("metered_units", 1),
                           ("paid_actions", 1), ("metered_requests", None), ("pilot_started", True)):
            with self.subTest(key=key, value=value):
                data = record()
                data["usage"][key] = value
                self.assertIn("preflight-zero-use-unverified-or-exceeded", assess(data)["blockers"])

    def test_pilot_ceilings_must_be_zero_cost_known_scoped_and_agreed(self):
        for key, value, issue in (
            ("incremental_spend_usd", 1, "pilot-ceilings-not-zero-cost"),
            ("elapsed_seconds", 0, "pilot-ceilings-incomplete"),
            ("retries", None, "pilot-ceilings-incomplete"),
            ("scope_ref", "changed", "pilot-ceilings-scope-mismatch"),
            ("agreement", None, "missing-evidence"),
        ):
            with self.subTest(key=key):
                data = record()
                data["target"]["pilot_limits"][key] = value
                self.assertIn(issue, assess(data)["blockers"])

    def test_no_pack_can_use_reviewed_manual_plan_and_keep_language_gap(self):
        data = record()
        data["target"].update(country_pack="absent", languages=["en", "fi", "sv"])
        data["sources"].append(source("directory", language="fi"))
        data["sources"].append(source("directory", language="sv", requirement="optional", basis="unknown",
                                      state="language-gap", evidence=None, terms_ref=None, gap_ref="swedish-gap"))
        result = assess(data)
        self.assertIn("country-source-plan-missing", result["blockers"])
        self.assertIn("required-language-coverage-unverified", result["blockers"])
        self.assertIn("source-language-gap", result["sources"][-1]["issues"])
        self.assertTrue(result["sources"][-1]["gap_recorded"])
        data["target"]["manual_plan_ref"] = "manual-scope-review"
        data["sources"][-1] = source("directory", language="sv")
        self.assertEqual(assess(data)["status"], "ready-for-separate-review")

    def test_missing_benchmark_channel_does_not_pass(self):
        data = record()
        data["sources"] = data["sources"][:1]
        self.assertIn("benchmark-source-channels-unverified", assess(data)["blockers"])

    def test_visibility_simulation_and_metadata_are_separate(self):
        data = record()
        data["routes"][0].update(state="visible")
        data["routes"][1].update(basis="simulated")
        data["routes"].append(route("metadata", provider="firecrawl"))
        result = assess(data)
        self.assertIn("operation-visible", result["routes"][0]["issues"])
        self.assertIn("operation-simulated", result["routes"][1]["issues"])
        self.assertIn("operation-outside-pilot-source-scope", result["routes"][2]["issues"])
        self.assertIn("native-search-or-inspection-unverified", result["blockers"])

    def test_source_basis_and_terms_have_separate_checks(self):
        data = record()
        data["sources"][1].update(basis="simulated", terms_ref=None)
        del data["sources"][2]["basis"]
        self.assertIn("source-simulated", assess(data)["sources"][1]["issues"])
        self.assertIn("source-terms-missing", assess(data)["sources"][1]["issues"])
        self.assertIn("source-unknown", assess(data)["sources"][2]["issues"])

    def test_unverified_client_scope_account_cost_top_up_and_consent(self):
        for change, issue in (
            ({"client": "dot-cloud"}, "client-binding-missing-or-mismatched"),
            ({"client_ref": "other-revision"}, "client-binding-missing-or-mismatched"),
            ({"scope_ref": "other-scope"}, "operation-scope-missing-or-mismatched"),
            ({"account_ref": None}, "native-account-unverified"),
            ({"terms_ref": None}, "operation-terms-missing"),
            ({"cost": "unknown"}, "cost-unknown"),
            ({"top_up": "enabled"}, "top-up-unverified"),
            ({"consent_ref": "different-proof"}, "operation-consent-missing-or-mismatched"),
        ):
            with self.subTest(change=change):
                data = record()
                data["routes"][0].update(change)
                self.assertIn(issue, assess(data)["routes"][0]["issues"])
        data = record()
        data["routes"][0] = route("search", account_ref=None, account_mode="anonymous")
        self.assertEqual(assess(data)["status"], "ready-for-separate-review")

    def test_verified_source_requires_exact_target_scope_and_inspection(self):
        data = record()
        data["sources"][0].update(target_ref="mismatched-target", scope_ref="mismatched-scope", route=0)
        result = assess(data)
        self.assertIn("source-target-missing-or-mismatched", result["sources"][0]["issues"])
        self.assertIn("source-scope-missing-or-mismatched", result["sources"][0]["issues"])
        self.assertIn("source-route-does-not-inspect", result["sources"][0]["issues"])
        self.assertIn("required-source-unverified", result["blockers"])

    def test_future_expired_and_preapproval_observations_block(self):
        data = record()
        data["routes"][0]["evidence"] = proof("future", EXPIRY, "2026-01-02T15:00:00Z")
        data["routes"][1]["evidence"] = proof("before-consent", "2026-01-02T09:00:00Z")
        data["sources"][0]["evidence"] = proof("expired", EARLY, DATE)
        data["sources"][1]["evidence"] = proof("early", "2026-01-02T09:00:00Z")
        result = assess(data)
        self.assertIn("future-evidence", result["routes"][0]["issues"])
        self.assertIn("evidence-before-approval", result["routes"][1]["issues"])
        self.assertIn("expired-evidence", result["sources"][0]["issues"])
        self.assertIn("source-evidence-before-target-agreement", result["sources"][1]["issues"])
        data = record()
        data["preflight"]["expires"] = DATE
        result = assess(data)
        self.assertTrue(all(row["status"] == "blocked" for row in result["routes"]))
        self.assertIn("preflight-expired-evidence", result["routes"][0]["issues"])

    def test_optional_route_needs_an_explicit_exclusion_or_downgrade(self):
        for decision in ("excluded", "downgraded"):
            data = record()
            optional = route("works", provider="openalex", requirement="optional", decision=decision,
                             state="untested", basis="unknown", cost="unknown", evidence=None, gap_ref="gap")
            data["routes"].append(optional)
            self.assertIn("route-exclusion-or-downgrade-unapproved", assess(data)["blockers"])
            optional["decision_ref"] = "owner-decision"
            report = assess(data)
            self.assertEqual(report["status"], "ready-for-separate-review")
            self.assertEqual(report["routes"][-1]["status"], decision)
            optional["requirement"] = "required"
            self.assertIn("route-exclusion-or-downgrade-unapproved", assess(data)["blockers"])

    def test_metered_allowances_share_remaining_balance_and_need_reset_proof(self):
        data = record()
        data["routes"] += [metered_route(operation) for operation in ("works", "institutions")]
        pool = allowance()
        self.assertIn("allowance-missing", assess(data)["routes"][2]["issues"])
        data["allowances"] = [pool]
        self.assertEqual(assess(data)["status"], "ready-for-separate-review")
        for change, issue in (
            ({"reserved": 3}, "shared-allowance-insufficient"),
            ({"remaining": 0}, "shared-allowance-insufficient"),
            ({"remaining": None}, "shared-allowance-unverified"),
            ({"shared_budget_ref": None}, "shared-allowance-unverified"),
            ({"account_ref": "other"}, "allowance-scope-mismatch"),
            ({"unit": "credit"}, "allowance-scope-mismatch"),
            ({"reset_at": None}, "allowance-reset-unknown"),
            ({"reset_at": DATE}, "allowance-reset-passed"),
            ({"evidence": proof("seen", EARLY, DATE)}, "expired-evidence"),
        ):
            with self.subTest(change=change):
                data["allowances"][0] = pool | change
                self.assertIn(issue, assess(data)["routes"][2]["issues"])
        data["allowances"][0] = pool
        data["routes"][2]["top_up"] = "unknown"
        self.assertIn("metered-account-or-top-up-unverified", assess(data)["routes"][2]["issues"])
        data["allowances"].append(pool | {"reference": "second-pool"})
        with self.assertRaises(ValueError):
            assess(data)

    def test_independent_consent_and_observation_bindings_reject_account_replay(self):
        for key, altered in (("account_ref", "other-account"), ("account_mode", "anonymous"),
                             ("operation", "inspect"), ("client", "local-b"), ("client_ref", "other-build"),
                             ("scope_ref", "other-scope")):
            with self.subTest(key=key):
                data = record()
                candidate = data["routes"][0]
                candidate[key] = altered
                if key == "operation":
                    data["routes"].pop()
                    for row in data["sources"]:
                        row["route"] = None
                issues = assess(data)["routes"][0]["issues"]
                self.assertIn("operation-consent-binding-missing-or-mismatched", issues)
                self.assertIn("operation-observation-binding-missing-or-mismatched", issues)
        data = record()
        candidate = data["routes"][0]
        candidate["account_ref"] = "other-account"
        candidate["consent_binding"] = readiness_cli.route_binding(candidate)
        self.assertIn("operation-observation-binding-missing-or-mismatched", assess(data)["routes"][0]["issues"])
        del data["routes"][1]["observation_binding"]
        self.assertIn("operation-observation-binding-missing-or-mismatched", assess(data)["routes"][1]["issues"])

    def test_decisions_and_observation_require_distinct_proofs(self):
        data = record()
        data["target"]["agreement"] = deepcopy(data["preflight"])
        self.assertIn("decision-proof-reused", assess(data)["blockers"])
        data = record()
        data["target"]["pilot_limits"]["agreement"] = deepcopy(data["target"]["agreement"])
        self.assertIn("decision-proof-reused", assess(data)["blockers"])
        data = record()
        data["routes"][0]["evidence"]["reference"] = data["preflight"]["reference"]
        self.assertIn("decision-or-observation-proof-reused", assess(data)["routes"][0]["issues"])

    def test_metered_operation_must_predate_preflight_and_fit_earlier_authority(self):
        data = record()
        data["routes"].append(metered_route())
        data["allowances"] = [allowance()]
        self.assertEqual(assess(data)["status"], "ready-for-separate-review")
        original = deepcopy(data["routes"][2])
        for change, issue in (
            ({"prior_consent": None}, "metered-prior-consent-unverified"),
            ({"prior_consent": proof("earlier-works", PRIOR_OBSERVATION, PRIOR_EXPIRY),
              "evidence": proof("old", PRIOR_CONSENT)}, "metered-observation-outside-prior-consent-or-during-preflight"),
            ({"evidence": proof("boundary", PRIOR_EXPIRY)}, "metered-observation-outside-prior-consent-or-during-preflight"),
            ({"evidence": proof("during-preflight", EARLY)}, "metered-observation-outside-prior-consent-or-during-preflight"),
            ({"evidence": proof("expired", PRIOR_OBSERVATION, DATE)}, "expired-evidence"),
            ({"reconfirmation": None}, "metered-zero-use-reconfirmation-unverified"),
            ({"reconfirmation": original["reconfirmation"] | {"binding": "0" * 64}},
             "metered-zero-use-reconfirmation-unverified"),
            ({"reconfirmation": original["reconfirmation"] | {"checked": PRIOR_OBSERVATION}},
             "metered-zero-use-reconfirmation-unverified"),
            ({"reconfirmation": original["reconfirmation"] | {"metered_units": 1}},
             "metered-zero-use-reconfirmation-unverified"),
            ({"reconfirmation": original["reconfirmation"] | {"reference": "metered-works"}},
             "decision-or-observation-proof-reused"),
        ):
            with self.subTest(change=change):
                data["routes"][2] = original | change
                self.assertIn(issue, assess(data)["routes"][2]["issues"])

    def test_new_source_retrieval_cannot_be_credited_as_prior_metered_evidence(self):
        data = record()
        data["routes"].append(metered_route())
        data["allowances"] = [allowance()]
        data["sources"].append(source("scholarly", route=2, evidence=proof("old-source", PRIOR_OBSERVATION)))
        self.assertEqual(assess(data)["sources"][-1]["status"], "verified")
        data["sources"][-1]["evidence"] = proof("retrieved-during-preflight")
        self.assertIn("metered-source-outside-prior-consent-or-during-preflight",
                      assess(data)["sources"][-1]["issues"])

    def test_request_and_credit_ceiling_apply_per_arm_independently_of_quota(self):
        data = record()
        data["routes"].append(metered_route(planned_units=9))
        data["allowances"] = [allowance(remaining=100)]
        limits = data["target"]["pilot_limits"]
        limits["requests"] = 1
        self.assertIn("pilot-planned-requests-exceed-ceiling", assess(data)["blockers"])
        limits["requests"] = 9
        self.assertEqual(assess(data)["status"], "ready-for-separate-review")
        data["routes"].append(metered_route("map", provider="firecrawl", planned_units=4, planned_requests=2,
                                            allowance_ref="firecrawl-pool"))
        data["allowances"].append(allowance(reference="firecrawl-pool", provider="firecrawl", unit="credit"))
        limits["credits"] = 3
        result = assess(data)
        self.assertIn("pilot-planned-credits-exceed-ceiling", result["blockers"])
        self.assertIn("pilot-planned-requests-exceed-ceiling", result["blockers"])
        limits.update(credits=4, requests=11)
        self.assertEqual(assess(data)["status"], "ready-for-separate-review")
        del data["routes"][-1]["planned_requests"]
        self.assertIn("metered-request-bound-missing", assess(data)["blockers"])
        del limits["credits"]
        self.assertIn("pilot-ceilings-incomplete", assess(data)["blockers"])

    def test_bad_types_and_duplicate_scope_are_rejected(self):
        for change in ({"routes": "text"}, {"client_ref": "https://example.invalid/?secret=fixture"},
                       {"usage": {"pilot_started": "false"}}, {"schema": "unknown-version"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                assess(record() | change)
        data = record()
        data["routes"].append(deepcopy(data["routes"][0]))
        with self.assertRaises(ValueError):
            assess(data)
        data = record()
        data["usage"]["metered_requests"] = False
        with self.assertRaises(ValueError):
            assess(data)


class ReadinessCLITests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.input = self.root / "neutral-input.json"
        self.input.touch(mode=0o600)

    def command(self, *args):
        return subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)],
                              capture_output=True, text=True, env=os.environ | {"HOME": str(self.root)})

    def store(self, data):
        self.input.write_text(json.dumps(data), encoding="utf-8")

    def test_blocked_writes_immutable_sanitized_report_beside_private_input(self):
        self.store(record() | {"preflight": None})
        output = self.root / "neutral-report.json"
        result = self.command(self.input, "--output", output)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "blocked")
        saved = output.read_bytes()
        self.assertEqual(len(json.loads(saved)["input_sha256"]), 64)
        if os.name == "posix":
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        for ref in ("private-client-12", "private-account", "private-target", "private-scope",
                    "source-proof", str(self.root), "input_sha256"):
            self.assertNotIn(ref, result.stdout + result.stderr)
        self.assertEqual(self.command(self.input, "--output", output).returncode, 1)
        self.assertEqual(output.read_bytes(), saved)
        self.assertNotIn(str(self.input), self.command(self.input, "--output", self.input).stderr)

    def test_current_native_record_can_reach_separate_review_through_cli(self):
        data = record()
        moment = datetime.now(timezone.utc).replace(microsecond=0)
        checked = (moment - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
        expires = (moment + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        dated = [data["preflight"], data["target"]["agreement"], data["target"]["pilot_limits"]["agreement"]]
        dated += [row["evidence"] for row in data["routes"] + data["sources"]]
        for entry in dated:
            entry.update(checked=checked, expires=expires)
        self.store(data)
        result = self.command(self.input)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "ready-for-separate-review")
        self.assertFalse(report["pilot_authorized"])

    def test_invalid_json_and_bad_arguments_do_not_echo(self):
        self.input.write_text('{"token":"untrusted-payload","token":1}', encoding="utf-8")
        result = self.command(self.input)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("untrusted-payload", result.stderr)
        self.assertEqual(result.stdout, "")
        result = self.command(self.input, "--untrusted-payload")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("untrusted-payload", result.stderr)

    def test_rejects_checkout_plugin_redirected_and_shared_input_paths(self):
        self.store(record())
        self.assertEqual(self.command(ROOT / "benchmark" / "brief.json").returncode, 1)
        clone = self.root / "clone"
        clone.mkdir(mode=0o700)
        (clone / ".git").write_text("gitdir: fixture")
        inside_git = clone / "candidate.json"
        inside_git.touch(mode=0o600)
        self.assertEqual(self.command(inside_git).returncode, 1)
        marker = self.root / "fixture-plugin" / ".codex-plugin"
        marker.mkdir(parents=True, mode=0o700)
        (marker / "plugin.json").touch()
        self.assertEqual(self.command(self.input, "--output", marker / "output.json").returncode, 1)
        if os.name == "posix":
            link = self.root / "fixture-link.json"
            link.symlink_to(self.input)
            self.assertEqual(self.command(link).returncode, 1)
            self.input.chmod(0o644)
            self.assertEqual(self.command(self.input).returncode, 1)
