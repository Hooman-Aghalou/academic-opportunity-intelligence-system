"""Audit only fictional snapshots. The reference inventory is opened after both passes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from scripts import aois, opportunities, research_audit as audit, researchers, vocabulary
import test_opportunities
import test_plugin


def inputs():
    data, ledger, mapping, routes = test_opportunities.sample()
    graph = data["records"]
    for key in ("lead", "peer"):
        graph[key] = dict(kind="person", name="Fiction Kim")
        graph["cite-" + key] = dict(graph["box"], subjects=[key, "arts"], observation="units-en",
                                   passage="Member Fiction Kim listed under Art.", locator=key)
        mapping["reconciled"]["units-en"].append("cite-" + key)
        graph["link-" + key] = dict(kind="identity", person=key, other=None, external_id="fiction:dual",
            action="link", basis="identifier", reason="Listed ID", previous=None,
            decided="2026-01-15", evidence=["cite-" + key])
    graph["box"]["subjects"].append("prior")
    graph["prior"] = dict(kind="history", subject="job", event="Earlier round",
                          occurred="2024-08-03", evidence=["box"])
    return data, ledger, mapping, routes


def freeze(data, ledger, mapping, routes):
    mapping.update(graph_sha256=vocabulary.digest(data), ledger_sha256=vocabulary.digest(ledger))
    people = researchers.prepare(data, ledger, mapping)[0]
    fresh = opportunities.prepare(data, ledger, mapping)[0]
    routes.update({k: v for k, v in fresh.items() if k.endswith("_sha256")})
    return data, ledger, mapping, people, routes


def holdout(report):
    """External test-only reconciliation of stable IDs within one fixed case."""
    raw = Path(__file__).with_name("fixtures").joinpath("i15-holdout.json").read_bytes()
    if sha256(raw).hexdigest() != "aca34019be45f9c3b1491c7138b9999ff6668a5dc51d55dadf411174502c2123":
        raise ValueError
    key = json.loads(raw)
    context = report["context"]
    if (context["institution"], context["scope"], context["as_of"]) != (
            key["university"], key["scope"], key["as_of"]):
        raise ValueError
    results = {}
    for section, kind in (("units", "unit"), ("people", "person"), ("history", "history"),
                          ("opportunities", "opportunity")):
        required = set(key[section])
        observed = set(report["inventory"][kind])
        results[section] = dict(eligible=len(required), matched=len(required & observed),
                                missing=sorted(required - observed), extra=sorted(observed - required))
    decisions = {k: v["review"]["state"] for k, v in report["recruitment"]["calls"].items()}
    results["false_open"] = sorted(k for k, state in decisions.items()
                                   if state == "current_call" and k in key["opportunities"]
                                   and key["opportunities"][k] != state)
    return results


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.data, self.ledger, self.mapping, self.routes = inputs()
        self.graph = self.data["records"]

    def frozen(self):
        return freeze(self.data, self.ledger, self.mapping, self.routes)

    def test_inventory_and_dated_external_denominators(self):
        first = audit.audit(*self.frozen())
        self.graph["quiet"] = dict(kind="person", name="New researcher")
        second = audit.audit(*self.frozen(), baseline=first, pin=vocabulary.digest(first))
        result = holdout(first)
        self.assertEqual(result["people"], dict(eligible=3, matched=2, missing=["quiet"], extra=[]))
        self.assertEqual(result["units"]["missing"], ["institute"])
        self.assertEqual(result["history"]["missing"], ["legacy"])
        self.assertEqual(result["opportunities"]["missing"], ["lost"])
        self.assertEqual(result["false_open"], [])
        self.assertEqual(holdout(second)["people"]["matched"], 3)
        change = second["second_pass"]["changes"]["person"]
        self.assertEqual(change["additional"], ["quiet"])
        self.assertEqual(change["missing"], [])
        self.assertEqual(second["inventory"]["person"]["quiet"], self.graph["quiet"])
        self.assertEqual(second["counts"]["person"], 3)
        self.assertEqual(second["second_pass"]["new_snapshot_calls"], [])
        self.assertEqual(second["second_pass"]["new_evidence"], [])
        self.assertEqual(second["identity_reviews"][0]["people"], ["lead", "peer"])
        self.assertEqual(second["gaps"]["names"][0]["people"], ["lead", "peer"])
        self.assertEqual(second["gaps"]["branches"][0]["unit"], "arts")
        self.assertEqual(second["inventory"]["history"]["prior"]["occurred"], "2024-08-03")
        self.assertEqual(second["coverage"], "partial")
        second["context"]["as_of"] = "2026-02-02"
        with self.assertRaises(ValueError):
            holdout(second)

    def test_closure_and_independent_false_open_control(self):
        # The closed listing and its expected state are adjudicated separately.
        self.graph["lost"] = dict(self.graph["job"], title="Former intake")
        self.graph["notice"] = dict(self.graph["box"], subjects=["lost"], passage="Intake closed.")
        self.graph["closure"] = dict(self.graph["open"], subject="lost", value="closed", supports=["notice"])
        self.routes["calls"]["lost"] = dict(attachments="none", documents=[], processes={})
        self.routes["routes"]["doctoral"]["leads"].append("lost")
        result = audit.audit(*self.frozen())
        self.assertEqual(result["recruitment"]["states"]["historical"], 1)
        self.assertEqual(holdout(result)["false_open"], [])
        # Corrupt only a frozen copy to prove the external check can fail.
        result["recruitment"]["calls"]["lost"]["review"]["state"] = "current_call"
        self.assertEqual(holdout(result)["false_open"], ["lost"])

    def test_no_gain_for_repeat_and_bad_pins(self):
        args = self.frozen()
        first = audit.audit(*args)
        pin = vocabulary.digest(first)
        result = audit.audit(*args, baseline=first, pin=pin)["second_pass"]
        self.assertTrue(result["same_inputs"])
        altered = deepcopy(first)
        del altered["inventory"]["person"]["lead"]
        with self.assertRaises(ValueError):
            audit.audit(*args, baseline=altered, pin=vocabulary.digest(altered))
        self.graph["peer"]["name"] = "Corrected name"
        self.graph.pop("link-lead")
        delta = audit.audit(*self.frozen(), baseline=first, pin=pin)["second_pass"]["changes"]
        self.assertEqual(delta["identity"]["missing"], ["link-lead"])
        self.assertEqual(delta["person"]["changed"], ["peer"])
        self.assertTrue(all(not row["additional"] for row in result["changes"].values()))
        for kwargs in (dict(pin=pin), dict(baseline=first), dict(baseline=first, pin="0" * 64)):
            with self.assertRaises(ValueError):
                audit.audit(*args, **kwargs)
        self.graph["run1"]["profile_version"] = "v2"
        with self.assertRaises(ValueError):
            audit.audit(*self.frozen(), baseline=first, pin=pin)

    def test_comparison_rejects_re_pinned_boundary_change(self):
        first = audit.audit(*self.frozen())
        pin = vocabulary.digest(first)
        self.graph["additional"] = dict(kind="person", name="New lead")
        self.graph["branch"] = dict(self.graph["hidden"], name="Fresh cell")
        self.mapping["units"]["branch"] = deepcopy(self.mapping["units"]["hidden"])
        self.graph["p-units-en"]["subjects"].append("branch")
        self.graph["p-groups-en"]["subjects"].append("branch")
        allowed = audit.audit(*self.frozen(), baseline=first, pin=pin)
        self.assertEqual(allowed["second_pass"]["changes"]["unit"]["additional"], ["branch"])
        self.assertIn("branch", allowed["branches"]["unfinished"])
        self.mapping["boundary"]["reason"] = "One campus only"
        args = self.frozen()
        audit.audit(*args)
        with self.assertRaises(ValueError):
            audit.audit(*args, baseline=first, pin=pin)

    def test_time_scope_and_route_specific_availability(self):
        self.graph["future"] = dict(self.graph["open"], subject="terms", predicate="support",
                                    value="Guaranteed", effective="2030-07-07")
        self.graph["box"]["subjects"].append("lead")
        self.graph["old"] = dict(self.graph["open"], subject="lead", predicate="availability",
                                 value="accepting", effective="2025-01-01")
        self.graph["present"] = dict(self.graph["old"], route="masters", effective="2026-02-01")
        report = audit.audit(*self.frozen())
        claims = report["evidence"]["claims"]
        self.assertIn("future_effective", claims["future"]["issues"])
        self.assertIn("availability_not_current", claims["old"]["issues"])
        self.assertIn("review_availability", claims["present"]["issues"])
        self.assertEqual(report["gap_counts"]["claim_reviews"], 3)
        self.assertIn("prior", report["history_signals"])
        self.assertTrue(all(r["stated"] is None for r in report["availability"]))
        self.graph["present"]["route"] = "doctoral"
        self.graph["old"]["route"] = "masters"
        report = audit.audit(*self.frozen())
        self.assertEqual(report["evidence"]["claims"]["present"]["issues"], [])
        self.assertIn("old", report["evidence"]["needs_review"])
        self.assertEqual({row["route"]: row["stated"] for row in report["availability"]},
                         {"masters": None, "doctoral": "accepting"})

    def test_blocked_duplicate_endpoint_disqualifies_prior_open_support(self):
        self.ledger["instances"]["alias"] = dict(self.ledger["instances"]["hr"])
        visit = self.ledger["observations"][-1]
        self.ledger["observations"].append(dict(visit, instance="alias", pages=0, status="blocked",
                                                gap="Blocked", reference="failed", access_reference=None))
        result = audit.audit(*self.frozen())
        rows = [r for r in result["sources"]["checks"] if r["instance"] in ("hr", "alias")
                and r["language"] == "en"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all("reconcile_aliases" in r["issues"] for r in rows))
        self.assertEqual(result["sources"]["total"]["usable_on_snapshot"], 0)
        self.assertEqual(result["routes"]["doctoral"]["inspected"], 0)
        self.assertEqual(result["routes"]["doctoral"]["planned"], result["routes"]["doctoral"]["remaining"])
        self.assertEqual(result["recruitment"]["display_downgrades"], ["job"])
        self.assertIn("reconcile_aliases", result["evidence"]["citations"]["box"]["issues"])
        self.assertIn("review_reading", result["evidence"]["claims"]["open"]["issues"])

    def test_failed_delegation_is_retained_and_disqualifies_citation(self):
        url = "https://example.org/delegated"
        self.graph["ats"] = dict(self.graph["hr"], url=url, authority="delegated")
        self.graph["page"] = dict(self.graph["read"], source="ats", resolved=url)
        self.graph["ad"] = dict(self.graph["box"], observation="page")
        self.ledger["instances"]["ats"] = dict(source="ats", url=url, original="hr")
        self.ledger["access"]["ats"] = dict(self.ledger["access"]["hr"], instance="ats")
        self.ledger["observations"].append(dict(self.ledger["observations"][-1], instance="ats", reference="page",
                                                 access_reference="ats", delegation_reference="p-units-en"))
        self.routes["routes"]["doctoral"]["observations"].append("page")
        self.graph["open"]["supports"] = ["ad"]
        report = audit.audit(*self.frozen())
        self.assertEqual(report["sources"]["total"]["usable_on_snapshot"], 1)
        self.assertEqual(report["routes"]["doctoral"]["inspected"], 1)
        self.assertIn("review_delegation", report["evidence"]["citations"]["ad"]["issues"])
        self.assertIn("review_reading", report["evidence"]["claims"]["open"]["issues"])
        self.assertEqual(report["recruitment"]["blocked_open_ids"], ["job"])
        self.ledger["observations"][-1]["delegation_reference"] = "box"
        report = audit.audit(*self.frozen())
        self.assertEqual(report["sources"]["total"]["usable_on_snapshot"], 2)
        self.assertEqual(report["routes"]["doctoral"]["inspected"], 2)
        self.assertEqual(report["evidence"]["claims"]["open"]["issues"], [])

    def test_broken_pins_or_reference_labels_are_rejected(self):
        args = self.frozen()
        for index in (2, 3, 4):
            altered = deepcopy(args)
            altered[index]["graph_sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                audit.audit(*altered)
            altered = deepcopy(args)
            altered[index]["expected"] = ["guess"]
            with self.assertRaises(ValueError):
                audit.audit(*altered)
        self.graph["open"]["supports"] = []
        with self.assertRaises(ValueError):
            audit.audit(*self.frozen())

    def test_failed_checks_stay_in_denominator_and_dossier_is_reconciled(self):
        self.graph["check-hidden"].update(status="partial", gap="Page missing", cursor="next-page")
        self.graph["run1"]["queue"] = ["Inspect joint branch"]
        visit = self.ledger["observations"][-1]
        self.ledger["observations"].append(dict(visit, reference="failed", status="blocked", pages=0,
                                                gap="Removed"))
        result = audit.audit(*self.frozen())
        self.assertEqual(result["mapping"]["counts"]["inspected"], 1)
        self.assertEqual(result["mapping"]["counts"]["mapped"], 3)
        self.assertIn("next-page", [row.get("cursor") for row in result["gaps"]["mapping"]])
        self.assertEqual(result["gap_counts"]["queued"], 1)
        self.assertEqual(result["branches"]["unfinished"], ["hidden"])
        self.assertEqual(result["branches"]["required"], 2)
        total = result["sources"]["total"]
        self.assertGreater(total["planned"], total["attempted"])
        self.assertEqual(total["statuses"]["blocked"], 1)
        self.assertEqual(total["usable_on_snapshot"], 0)
        self.assertEqual(result["sources"]["failures"][0]["reference"], "failed")
        self.assertEqual(result["recruitment"]["display_downgrades"], ["job"])
        self.assertEqual(result["recruitment"]["blocked_open_ids"], ["job"])
        self.assertEqual(result["routes"]["doctoral"]["inspected"], 0)
        self.assertEqual(result["routes"]["doctoral"]["planned"], result["routes"]["doctoral"]["remaining"])
        self.assertIn("job", result["inventory"]["opportunity"])

    def test_route_gain_is_separate_from_inventory_and_failed_pages(self):
        visit = self.ledger["observations"][-1]
        visit.update(status="partial", cursor="safe-page2", gap="Page missing")
        first = audit.audit(*self.frozen())
        self.assertEqual(first["sources"]["cursors"][0]["cursor"], "safe-page2")
        self.assertEqual(first["recruitment"]["blocked_open_ids"], ["job"])
        self.assertEqual(first["evidence"]["claims"]["open"]["issues"], ["review_reading"])
        visit.update(status="inspected", cursor=None, gap=None)
        delta = audit.audit(*self.frozen(), baseline=first, pin=vocabulary.digest(first))["second_pass"]
        self.assertEqual(delta["changes"]["opportunity"]["additional"], [])
        self.assertEqual(delta["new_snapshot_calls"], ["job"])

    def test_superseded_failure_survives_and_discovery_is_independent(self):
        visit = self.ledger["observations"][-1]
        self.ledger["observations"].insert(-1, dict(visit, reference="failed", status="blocked", pages=0,
                                                   gap="Unavailable"))
        self.routes["routes"]["doctoral"]["observations"] = []
        result = audit.audit(*self.frozen())
        self.assertEqual(result["sources"]["attempts"]["blocked"], 1)
        self.assertEqual(result["sources"]["total"]["usable_on_snapshot"], 1)
        self.assertEqual(result["sources"]["failures"][0]["gap"], "Unavailable")
        self.assertEqual(result["routes"]["doctoral"]["remaining"], result["routes"]["doctoral"]["planned"])
        self.assertEqual(result["recruitment"]["display_downgrades"], ["job"])
        self.assertEqual(result["counts"]["person"], 2)
        self.assertEqual(len(result["routes"]), len(self.routes["routes"]))

    def test_missing_support_contradiction_and_normalized_aliases(self):
        self.graph["unknown"] = dict(self.graph["date"], status="unknown", value=None,
                                     confidence="unknown", supports=[], verified=None)
        self.graph["copy"] = dict(self.graph["hr"], url="https://EXAMPLE.org:443/calls#copy",
                                  lineage="Independent label")
        self.graph["other"] = dict(self.graph["read"], source="copy", resolved=self.graph["copy"]["url"])
        self.graph["against"] = dict(self.graph["box"], observation="other", passage="Cancelled.")
        self.graph["open"].update(status="disputed", refutes=["against"])
        self.graph["closed"] = dict(self.graph["open"], status="unverified", value="closed",
                                    supports=["against"], refutes=[])
        result = audit.audit(*self.frozen())
        facts = result["evidence"]
        self.assertEqual(facts["unsupported"], ["unknown"])
        self.assertEqual(facts["disputed"], ["open"])
        self.assertEqual(facts["conflicting_values"], [["closed", "open"]])
        self.assertIn("shared_origin", facts["claims"]["open"]["issues"])
        ref = facts["citations"]["against"]
        self.assertEqual(ref["first_seen"], self.graph["other"]["first_seen"])
        self.assertEqual(ref["resolved"], self.graph["copy"]["url"])
        self.assertEqual(ref["original"], self.graph["copy"]["url"])
        self.assertEqual(ref["passage"], "Cancelled.")
        self.assertEqual(result["recruitment"]["blocked_open_ids"], ["job"])


class AuditPackage(test_plugin.PluginFixture):
    cli = test_plugin.PluginTests.cli

    def test_private_cli_and_no_answer_key(self):
        self.build()
        with ZipFile(self.zip) as package:
            self.assertTrue(any(k.endswith("research-audit.md") for k in package.namelist()))
            for name in package.namelist():
                self.assertNotIn("holdout", name)
                self.assertNotIn(b"Woodland-IR-116", package.read(name))
        work = self.root / "isolated-review"
        work.mkdir(mode=0o700)
        args = ["--json", "audit", "--offline"]
        inputs_for_case = freeze(*inputs())
        for i, item in enumerate(inputs_for_case):
            path = work / str(i)
            aois.create(path, json.dumps(item))
            args.append(path)
        first = work / "one.json"
        second = work / "two.json"
        summary = self.cli(*args, first)
        self.assertNotIn(str(work), summary)
        self.assertNotIn("Fiction Kim", summary)
        self.assertEqual(aois.load(first), audit.audit(*inputs_for_case))
        self.cli(*args, first, denied=True)
        self.cli(*args, second, "--baseline", first, "--baseline-sha256", "0" * 64, denied=True)
        self.assertFalse(second.exists())
        self.cli(*args, second, "--baseline", first, "--baseline-sha256", json.loads(summary)["result"]["revision"])
        self.assertTrue(aois.load(second)["second_pass"]["same_inputs"])
        self.cli(*args, self.package / "audit.json", denied=True)
