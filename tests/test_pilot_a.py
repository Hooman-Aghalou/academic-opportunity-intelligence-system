"""Controller-only, fictional I17 evidence and two genuine packaged I16 runs."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from benchmark import pilot_a as pilot
from scripts import planner, storage, vocabulary
import test_investigation
import test_research_audit
import test_plugin


def save(path, data):
    path.write_text(storage.encode(data))
    path.chmod(0o600)
    return str(path), storage.digest(path.read_bytes())


def key():
    return dict(schema="aois-reference-a/1", institution="Example University", country="NO",
                scope="Satellite imagery", as_of="2026-02-01", sealed_at="2026-02-02T10:00:00Z",
                custodian="fictional-editor", method="Independent fictional staff and call register",
                items=[dict(id=k, kind=kind, stratum=stratum, language="en",
                            citation="Synthetic external archive page " + k, eligible=k != "excluded",
                            reason="Different campus" if k == "excluded" else "Within boundary")
                       for k, kind, stratum in (("arts", "unit", "current"), ("known", "person", "uncertain"),
                                                ("absent", "person", "current"), ("past", "history", "historical"),
                                                ("vacancy", "opportunity", "current"), ("excluded", "unit", "current"))])


def ledger(pin):
    page = dict(id="a1", type="page", source="fiction", language="en", outcome="failed",
                retry_of=None, metered=False, spend_usd_micros=0, seconds=2)
    return dict(schema="aois-actions-a/1", input_sha256=pin, started_at="2026-02-03T10:00:00Z",
                provenance=dict(prior_results=0, prior_observations=0), stopped_at="2026-02-03T10:02:00Z",
                actions=[page, dict(page, id="a2", outcome="ok", retry_of="a1"),
                         dict(page, id="a3", type="query", outcome="empty"),
                         dict(page, id="a4", type="local", outcome="ok")])


def verdict(case_pin, key_pin):
    return dict(schema="aois-review-a/1", case_sha256=case_pin, reference_sha256=key_pin,
                reviewer="fictional-reader", independent=True, blinded=True,
                reviewed_at="2026-02-04T10:00:00Z", review_seconds=45,
                matches={k: dict(record=record, evidence=[cite], verdict="verified", reason="Dated listing")
                         for k, record, cite in (("arts", "arts", "p-units-en"), ("known", "lead", "cite-lead"),
                                                 ("past", "prior", "box"), ("vacancy", "job", "box"))},
                errors={category: [] for category in pilot.ERRORS})


class PilotA(test_investigation.Rehearsal, test_plugin.PluginFixture):
    cli = test_plugin.PluginTests.cli

    def call(self, *args):
        return json.loads(self.cli("--json", *map(str, args)))["result"]

    def freeze(self, name, personal):
        home = self.root / name
        home.mkdir(mode=0o700)
        self.setup_case(home, self.sha, personal=personal)
        step = self.call(*self.args(2))
        result = self.call(*self.args(6, step["revision"]))
        report = self.folder / "report.json"
        return dict(schema="aois-pilot-case/1", kind="synthetic", bundle=str(self.path),
                    input_sha256=self.pin, report=str(report), report_sha256=storage.digest(report.read_bytes()),
                    checkpoint_sha256=result["revision"], reference_sha256=self.reference[1],
                    discovery_started_at="2026-02-03T10:00:00Z", frozen_at="2026-02-03T10:03:00Z")

    def republish(self, descriptor):
        self.path.write_text(storage.encode(self.bundle))
        self.pin = storage.digest(self.path.read_bytes())
        result = self.call(*self.args(6))
        report = self.case / "investigations" / self.pin / "report.json"
        return dict(descriptor, input_sha256=self.pin, report=str(report),
                    report_sha256=storage.digest(report.read_bytes()), checkpoint_sha256=result["revision"])

    def test_closed_call_against_current_key(self):
        self.build()
        self.reference = save(self.root / "key.json", key())
        main = self.freeze("closed", False)
        bundle = self.bundle
        bundle["graph"]["records"]["open"]["value"] = "closed"
        _, _, _, bundle["people"], bundle["routes"] = test_research_audit.freeze(
            bundle["graph"], bundle["ledger"], bundle["mapping"], bundle["routes"])
        case = save(self.root / "historical.json", self.republish(main))
        review = save(self.root / "checked.json", verdict(case[1], self.reference[1]))
        outcome = pilot.assess(case, reference_pair=self.reference, review_pair=review)
        self.assertEqual(outcome["blockers"]["contradicted_calls"]["job"]["actual"], "historical")
        self.assertEqual(outcome["reference"]["identities"]["vacancy"], "job")
        current = outcome["reference"]["scores"]["opportunity"]["strata"]["current"]
        self.assertEqual(current["recall"], 0)
        self.assertEqual(current["missing"], ["vacancy"])

    def test_planner_understatement(self):
        self.build()
        self.reference = save(self.root / "key.json", key())
        main = self.freeze("archive", False)
        scope = self.bundle["plan"]["inputs"]["scope"]
        plan = planner.start("Example University", scope, 41)
        results = [dict(task=item["task"], cursor=None, status="done", next=None,
                        observed="2026-02-01", reference="fixture", results=["item"], gap=None)
                   for item in plan["progress"]["preview"]]
        self.assertEqual(len(results), 41)
        pin = vocabulary.digest(plan)
        self.bundle["plan"] = planner.resume(plan, pin, submission=dict(revision=pin, results=results, retry=[]))
        main = self.republish(main)
        usage = ledger(self.pin)
        usage["actions"] = usage["actions"][-1:]
        output = pilot.assess(save(self.root / "case.json", main), usage_pair=save(self.root / "log.json", usage))
        self.assertEqual(output["blockers"]["ceilings"]["requests"], 40)
        self.assertEqual(output["usage"]["requests"], 41)
        self.assertEqual(output["usage"]["declared"]["requests"], 0)
        self.assertEqual(output["usage"]["pages"], 41)
        retry_plan = planner.start("Example University", scope, 4)
        first = retry_plan["progress"]["preview"][0]
        retry_plan["progress"]["batches"] += [dict(budget=4, retry=[first["task"]],
            results=[dict(first, status="blocked", next=None, gap="failed", results=[],
                          observed="2026-02-01", reference="fixture")]) for _ in range(4)]
        retry_plan["progress"]["used"] = 4
        self.assertEqual(pilot.attempts(retry_plan, [], usage["provenance"],
                                        pilot.timestamp(usage["started_at"]))[-1], 3)

    def test_reconciled_controller(self):
        self.build()
        reference = dict(key(), institution=key()["institution"] + " (ZIV)", sealed_at="2026-02-01T10:00:20Z")
        self.reference = save(self.root / "key.json", reference)
        main = self.freeze("shared", False)
        main["discovery_started_at"] = "2026-02-01T10:00:30Z"
        b = self.bundle
        visits = b["ledger"]["observations"]
        day = reference["as_of"]
        for obs in visits:
            obs["observed"] = day
            b["ledger"]["access"][obs["access_reference"]]["valid_through"] = day
            b["graph"]["records"][obs["reference"]]["retrieved"] = day
        visits[0]["pages"] = 4
        visits.append(dict(visits[-1], status="failed", pages=0, gap="Failed", reference="failed-open"))
        _, _, _, b["people"], b["routes"] = test_research_audit.freeze(
            b["graph"], b["ledger"], b["mapping"], b["routes"])
        case = save(self.root / "primary.json", self.republish(main))
        log = ledger(self.pin)
        log.update(started_at=day + "T10:00:00Z", stopped_at=day + "T10:02:00Z")
        first, page, query, local = log["actions"]
        log["actions"] = [query, first, page]
        groups = []
        for i, obs in enumerate(visits):
            ident = f"open-{i}"
            log["actions"].append(dict(page, id=ident, source=obs["instance"], language=obs["language"],
                                       retry_of=None, seconds=1, outcome="failed" if obs["status"] == "failed" else "ok"))
            groups.append([ident] * max(1, obs["pages"]))
        log["actions"].append(dict(local, seconds=45))
        usage = save(self.root / "usage.json", log)
        receipt = dict(institution=key()["institution"], aliases=["Fictional local name", "ZIV"],
                       scope=reference["scope"], as_of=reference["as_of"], commit=b["source_sha"],
                       start=int(pilot.timestamp(log["started_at"]).timestamp()), notes="Private note")
        brief = save(self.root / "brief.json", receipt)
        evidence = dict(schema="aois-reconciliation-a/1", case_sha256=case[1], usage_sha256=usage[1],
                        brief_sha256=brief[1],
                        controller="fictional-controller", basis="Synthetic ordered receipts and custody record",
                        custodian_actions=["a3", "a1", "a2"], observation_actions=groups, planner_actions=[])
        side = save(self.root / "split.json", evidence)
        output = self.root / "result.json"
        cmd = [sys.executable, "-B", str(pilot.ROOT / "benchmark/pilot_a.py"),
               "--case", *case, "--reference", *self.reference, "--usage", *usage, "--output", str(output)]
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
        self.assertFalse(output.exists())
        self.assertEqual(subprocess.run(cmd + ["--reconciliation", *side], capture_output=True).returncode, 1)
        status = subprocess.run(cmd + ["--reconciliation", *side, "--brief", *brief], capture_output=True)
        self.assertEqual(status.returncode, 2 if len(visits) + 5 > 30 else 0)
        report = json.loads(output.read_bytes())
        self.assertEqual(report["pins"]["reconciliation"], side[1])
        self.assertEqual(report["pins"]["brief"], brief[1])
        self.assertEqual(report["institution_resolution"], "exact_name_with_pinned_alias")
        self.assertNotIn(receipt["notes"], output.read_text())
        self.assertIn("review_unavailable", report["missing_evidence"])
        self.assertNotIn("earlier_snapshot_evidence", report["missing_evidence"])
        self.assertFalse(report["release_authorized"])
        stats = report["usage"]
        self.assertEqual(stats["requests"], len(visits) + 3)
        self.assertEqual(stats["pages"], len(visits) + 5)
        self.assertEqual(stats["declared"]["pages"], len(visits) + 2)
        self.assertEqual(stats["reconciliation"]["additional_page_slots"], 3)
        self.assertNotIn("underreported_usage", report["missing_evidence"])
        self.assertEqual(stats["elapsed_seconds"], 120)
        self.assertEqual(stats["retries"], 1)
        self.assertEqual(stats["reconciliation"]["custodian_pages"], 2)
        self.assertEqual(stats["source_requests"], len(visits))
        self.assertEqual(stats["outcomes"]["failed"], 2)
        self.assertEqual(stats["page_shortfall"] + stats["additional_attempts"], 0)

        data = dict(reference_pair=self.reference, usage_pair=usage, reconciliation_pair=side, brief_pair=brief)
        for override in (dict(brief_pair=None), dict(brief_pair=(brief[0], "0" * 64)), dict(reconciliation_pair=None),
                         dict(usage_pair=None), dict(reference_pair=None), dict(reconciliation_pair=(side[0], "0"*64))):
            with self.assertRaises(ValueError):
                pilot.assess(case, **(data | override))
        for change in (dict(brief_sha256="0" * 64), dict(case_sha256="0"*64), dict(usage_sha256="0"*64), dict(custodian_actions=["a1"]),
                       dict(custodian_actions=["a3", "a1", "a2", "open-0"]),
                       dict(observation_actions=groups[:-1]), dict(observation_actions=[["a2"]*4] + groups[1:]),
                       dict(observation_actions=[["open-0"]] + groups[1:])):
            with self.assertRaises((ValueError, KeyError)):
                pilot.assess(case, **dict(data, reconciliation_pair=save(self.root / "bad.json", evidence | change)))
        audit = pilot.original(case)[2]
        plan = b["plan"]
        seal = pilot.timestamp(reference["sealed_at"])
        start = pilot.timestamp(main["discovery_started_at"])
        with self.assertRaises(ValueError):
            pilot.reference(reference, audit, start)
        for change in (dict(institution="Example College (ZIV)"), dict(institution="Example University (EU)"),
                       dict(institution="Example university (ZIV)"), dict(institution="Example University (ziv)"),
                       dict(country="XX"), dict(scope="More"), dict(as_of="2026-01-30"),
                       dict(sealed_at=main["discovery_started_at"])):
            with self.assertRaises(ValueError):
                pilot.reference(reference | change, audit, start, receipt["aliases"])
        for change in (dict(institution="Different"), dict(aliases=["EU"]), dict(aliases=["ziv"]),
                       dict(country="XX"), dict(scope="More"), dict(as_of="2026-01-30"),
                       dict(commit="0" * 40), dict(start=receipt["start"] + 1)):
            altered_brief = save(self.root / "changed.json", receipt | change)
            altered_side = save(self.root / "rebound.json", dict(evidence, brief_sha256=altered_brief[1]))
            with self.assertRaises(ValueError):
                pilot.assess(case, **dict(data, reconciliation_pair=altered_side, brief_pair=altered_brief))
        for change in (dict(seconds=22), dict(source="other"), dict(language="xx"), dict(outcome="failed")):
            edited = deepcopy(log)
            edited["actions"][0 if "seconds" in change else 3].update(change)
            with self.assertRaises(ValueError):
                pilot.usage(edited, main, audit, plan, evidence, seal)
        overflow = deepcopy(log)
        overflow["actions"][0].update(metered=True, spend_usd_micros=1)
        overflow["actions"].extend(dict(query, id=f"query-{n}", seconds=0) for n in range(41))
        altered = save(self.root / "over.json", overflow)
        proof = save(self.root / "over-split.json", dict(evidence, usage_sha256=altered[1]))
        outcome = pilot.assess(case, reference_pair=self.reference, usage_pair=altered, reconciliation_pair=proof,
                               brief_pair=brief)
        self.assertTrue(outcome["blockers"]["cost"])
        self.assertEqual(outcome["blockers"]["ceilings"]["requests"], 40)

    def test_page_slot_boundary_and_planner_overlap(self):
        log = ledger("f" * 64)
        failed, page, query, local = log["actions"]
        page.update(retry_of=None)
        log["actions"] = [query, failed, page, dict(page, id="document"), dict(failed, id="error"), local]
        case = dict(input_sha256=log["input_sha256"], discovery_started_at="2026-02-03T10:00:30Z",
                    frozen_at=log["stopped_at"])
        visit = dict(instance=page["source"], language=page["language"], provider="fixture", filters=[],
                     years=None, pages=27, status="inspected", observed="2026-02-03")
        visits = [visit, dict(visit, status="failed", pages=0)]
        audit = dict(sources=dict(observations=visits))
        result = dict(task="look", cursor=None, status="done", observed=visit["observed"])
        plan = dict(progress=dict(used=1, batches=[dict(results=[result])]))
        evidence = dict(custodian_actions=["a3", "a1", "a2"], observation_actions=[["document"] * 27, ["error"]],
                        planner_actions=["document"])
        sealed = pilot.timestamp("2026-02-03T10:00:20Z")

        def measure():
            return pilot.usage(log, case, audit, plan, evidence, sealed)

        for row in (visit, result):
            for bad_day in ("2026-01-30", "2026-03-20"):
                with self.assertRaises(ValueError):
                    row["observed"] = bad_day
                    measure()
                row["observed"] = "2026-02-03"
        for status in ("budget_unknown", "terms_unknown", "missing_years", "language_gap", "retired", "unavailable"):
            visits[1]["status"] = status
            with self.assertRaises(ValueError):
                measure()
        visits[1]["status"] = "failed"
        cost = measure()
        self.assertEqual(cost["requests"], 5)
        self.assertEqual(cost["pages"], 30)
        self.assertEqual(cost["exceeded"], {})
        self.assertEqual(cost["reconciliation"]["planner_overlap"], 1)
        log["actions"].append(dict(page, id="unmatched"))
        with self.assertRaises(ValueError):
            measure()
        evidence["planner_actions"] = ["unmatched"]
        self.assertEqual(measure()["exceeded"], {"pages": 30})
        self.assertEqual(measure()["requests"], 6)
        evidence["planner_actions"] = ["a2"]
        with self.assertRaises((KeyError, ValueError)):
            measure()

        # Two observed retries plus a separate custody retry. I07 also
        # records one of the discovery retries already present in I06.
        page["retry_of"] = failed["id"]
        visits[:] = [visits[1], visits[1], visit]
        log["actions"] = [query, failed, page, dict(failed, id="error"),
                          dict(failed, id="again"), dict(page, id="final", retry_of=None), local]
        evidence.update(observation_actions=[["error"], ["again"], ["final"] * 27],
                        planner_actions=["error", "final"])
        plan["progress"].update(used=2, batches=[dict(results=[dict(result, status="blocked"), result])])
        log["actions"][3]["outcome"] = "blocked"
        visits[0] = dict(visits[0], status="blocked")
        totals = measure()
        self.assertEqual(totals["declared"]["retries"], 1)
        self.assertEqual(totals["retries"], 3)
        self.assertEqual(totals["exceeded"]["retries"], 2)

    def test_retry_order_and_serial_midnight(self):
        log = ledger("f" * 64)
        failed, page, query, local = log["actions"]
        page["retry_of"] = None
        log.update(started_at="2026-02-02T23:59:30Z", stopped_at="2026-02-03T00:00:06Z")
        log["actions"] = [query, dict(failed, id="a", outcome="blocked"), dict(page, id="c"),
                          dict(failed, id="b", outcome="blocked"), dict(page, id="d"), dict(page, id="e"),
                          dict(local, seconds=17)]
        case = dict(input_sha256=log["input_sha256"], discovery_started_at="2026-02-02T23:59:56Z",
                    frozen_at=log["stopped_at"])
        visit = dict(instance=page["source"], language=page["language"], provider="fixture", filters=[],
                     years=None, pages=1, status="inspected", observed="2026-02-02")
        blocked = dict(visit, status="blocked", pages=0)
        visits = [blocked, visit, blocked, visit, dict(visit, filters=["other"])]
        audit = dict(sources=dict(observations=visits))
        result = dict(task="look", cursor=None, status="done", observed=visit["observed"])
        results = [dict(result, status="blocked"), result]
        plan = dict(progress=dict(used=2, batches=[dict(results=results)]))
        evidence = dict(custodian_actions=["a3"], observation_actions=[["a"], ["c"], ["b"], ["d"], ["e"]],
                        planner_actions=["b", "e"])
        sealed = pilot.timestamp("2026-02-02T23:59:40Z")

        def measure():
            return pilot.usage(log, case, audit, plan, evidence, sealed)

        # Only the first two opens fit before midnight.
        with self.assertRaises(ValueError):
            measure()
        for i in range(2, 5):
            visits[i] = dict(visits[i], observed="2026-02-03")
        for item in results:
            item["observed"] = "2026-02-03"
        self.assertEqual(measure()["exceeded"], {"retries": 2})
        log["actions"][-1]["seconds"] = 24
        self.assertEqual(measure()["action_seconds"], 36)
        log["actions"][3]["seconds"] = 3
        log["actions"][-1]["seconds"] = 23
        with self.assertRaises(ValueError):
            measure()
        log["actions"][3]["seconds"] = 2
        # Both logs have the same valid day to isolate the order check.
        case["discovery_started_at"] = "2026-02-03T00:00:00Z"
        case["frozen_at"] = log["stopped_at"] = "2026-02-03T00:00:12Z"
        visits[0], visits[1] = visits[2], visits[3]
        self.assertEqual(measure()["retries"], 3)
        evidence["planner_actions"] = ["b", "c"]
        with self.assertRaises(ValueError):
            measure()
        evidence["planner_actions"] = ["b", "e"]
        evidence["observation_actions"] = [["b"], ["c"], ["a"], ["d"], ["e"]]
        with self.assertRaises(ValueError):
            measure()

    def test_controller(self):
        self.build()
        self.reference = save(self.root / "key.json", key())
        main = self.freeze("first", True)
        second = self.freeze("second", False)
        case = save(self.root / "primary.json", main)
        alternate = save(self.root / "alternate.json", second)
        review = verdict(case[1], self.reference[1])
        usage = ledger(main["input_sha256"])
        prior = len(pilot.original(case)[2]["sources"]["observations"])
        usage["provenance"]["prior_observations"] = prior
        data = dict(alternate_case=alternate, usage_pair=save(self.root / "ledger.json", usage),
                    review_pair=save(self.root / "review.json", review), reference_pair=self.reference)
        report = pilot.assess(case, **data)
        self.assertEqual(report["disposition"], "partial")
        self.assertEqual(report["blockers"], {})
        self.assertTrue(report["alternate"]["retained"])
        self.assertEqual(report["alternate"]["people"], 2)
        self.assertEqual(report["usage"]["declared"]["requests"], 3)
        self.assertEqual(report["usage"]["requests"], 3)
        self.assertEqual(report["usage"]["declared"]["pages"], 2)
        self.assertEqual(report["usage"]["retries"], 1)
        self.assertEqual(report["usage"]["elapsed_seconds"], 120)
        self.assertEqual(report["usage"]["spend_usd_micros"], 0)
        scores = report["reference"]["scores"]
        self.assertEqual(scores["person"]["strata"]["all"]["recall"], 0.5)
        self.assertIsNone(scores["person"]["strata"]["historical"]["recall"])
        self.assertEqual(scores["person"]["extra_unverified"], ["peer"])
        self.assertEqual(report["reference"]["excluded"], ["excluded"])
        self.assertFalse(report["release_authorized"])

        output = self.root / "new.json"
        cmd = [sys.executable, "-B", str(pilot.ROOT / "benchmark/pilot_a.py"),
               "--case", *case, "--output", str(output)]
        result = subprocess.run(cmd, check=True, capture_output=True)
        self.assertEqual(result.stdout.strip(), b"partial")
        partial = json.loads(output.read_bytes())
        self.assertIsNone(partial["usage"])
        self.assertIsNone(partial["reference"])
        self.assertIsNone(partial["alternate"])
        self.assertEqual(output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
        with self.assertRaises(ValueError):
            pilot.assess(case, alternate_case=case)
        with self.assertRaises(ValueError):
            pilot.assess(case, reference_pair=(self.reference[0], "0" * 64))
        bad = dict(main, checkpoint_sha256=second["checkpoint_sha256"])
        with self.assertRaises(ValueError):
            pilot.assess(save(self.root / "wrong.json", bad))
        with self.assertRaises(ValueError):
            pilot.assess(case, usage_pair=data["usage_pair"], review_pair=data["review_pair"])
        primary = pilot.original(case)
        plan = primary[1]["plan"]
        audit = primary[2]
        early = dict(second, discovery_started_at="2026-02-02T09:00:00Z")
        with self.assertRaises(ValueError):
            pilot.assess(case, **dict(data, alternate_case=save(self.root / "early.json", early)))
        late = dict(second, frozen_at="2026-02-04T11:00:00Z")
        with self.assertRaises(ValueError):
            pilot.assess(case, **dict(data, alternate_case=save(self.root / "late.json", late)))
        with self.assertRaises(ValueError):
            pilot.usage(dict(usage, input_sha256=second["input_sha256"]), main, audit, plan)
        with self.assertRaises(ValueError):
            pilot.usage(dict(usage, actions=usage["actions"] * 2), main, audit, plan)
        usage["provenance"]["prior_observations"] = 0
        recorded = dict(usage, actions=[dict(usage["actions"][1], id=str(i), retry_of=None,
                                             source=obs["instance"], language=obs["language"], seconds=1)
                                        for i, obs in enumerate(audit["sources"]["observations"])])
        self.assertEqual(pilot.usage(recorded, main, audit, plan)["page_shortfall"], 0)
        for edit in (dict(source="unrelated"), dict(outcome="failed"), dict(language="xx")):
            changed = deepcopy(recorded)
            changed["actions"][0].update(edit)
            self.assertEqual(pilot.usage(changed, main, audit, plan)["page_shortfall"], 1)
        local = dict(usage, actions=[usage["actions"][-1]])
        linked = dict(local, actions=[dict(a, type="local") for a in usage["actions"]])
        with self.assertRaises(ValueError):
            pilot.usage(linked, main, audit, plan)
        fake = deepcopy(audit)
        fake["sources"]["observations"][0]["pages"] = 41
        observed = pilot.usage(local, main, fake, plan)
        self.assertEqual(observed["exceeded"]["pages"], 30)
        self.assertEqual(observed["exceeded"]["requests"], 40)
        frozen = dict(local, provenance=dict(prior_results=0, prior_observations=len(audit["sources"]["observations"])))
        self.assertEqual(pilot.usage(frozen, main, audit, plan)["requests"], 0)
        unknown = dict(local)
        del unknown["provenance"]
        self.assertIsNone(pilot.usage(unknown, main, audit, plan)["prior_results"])
        high = deepcopy(usage)
        high["actions"][0].update(metered=True, spend_usd_micros=1)
        high["started_at"] = "2026-02-03T08:30:00Z"
        high["actions"].extend(dict(high["actions"][1], id=str(i)) for i in range(41))
        over = pilot.assess(case, usage_pair=save(self.root / "over.json", high))
        self.assertEqual(over["disposition"], "blocked")
        self.assertEqual(over["blockers"]["ceilings"],
                         dict(requests=40, pages=30, retries=2, elapsed_seconds=1800))
        self.assertTrue(over["blockers"]["cost"])
        ref = key()
        rows = pilot.reference(ref, audit, pilot.timestamp(main["frozen_at"]))
        with self.assertRaises(ValueError):
            pilot.reference(ref, audit, pilot.timestamp(ref["sealed_at"]))
        with self.assertRaises(ValueError):
            pilot.reference(dict(ref, scope="Another faculty"), audit, pilot.timestamp(main["frozen_at"]))
        primary = pilot.original(case)
        other = pilot.original(alternate)
        damaged = deepcopy(other)
        del damaged[1]["graph"]["records"]["peer"]
        self.assertEqual(pilot.alternate(primary, damaged)["missing"], ["peer"])
        rerouted = deepcopy(other)
        rerouted[1]["mapping"]["units"]["arts"]["decision"] = "uncertain"
        self.assertFalse(pilot.alternate(primary, rerouted)["retained"])
        repeated = deepcopy(other)
        repeated[1]["plan"] = primary[1]["plan"]
        with self.assertRaises(ValueError):
            pilot.alternate(primary, repeated)
        for edit in (dict(record="peer"), dict(evidence=["box"]), dict(record="job")):
            damaged = deepcopy(review)
            damaged["matches"]["known"].update(edit)
            with self.assertRaises(ValueError):
                pilot.review_matches(ref, rows, damaged, primary, case[1])
        for state in ("historical", "uncertain", "actionable"):
            varied = deepcopy(primary)
            varied[2]["recruitment"]["calls"]["job"]["review"]["state"] = state
            score = pilot.review_matches(ref, rows, review, varied, case[1])
            expected = int(state == "actionable")
            self.assertEqual(score["scores"]["opportunity"]["strata"]["current"]["recall"], expected)
            self.assertEqual("contradicted_calls" in score["blockers"], not expected)
            self.assertEqual(score["identities"]["vacancy"], "job")
        rows["vacancy"]["stratum"] = "historical"
        review["errors"]["false_merge"].append("Two people linked in error")
        result = pilot.review_matches(ref, rows, review, primary, case[1])
        self.assertIn("false_merge", result["blockers"])
        self.assertIn("contradicted_calls", result["blockers"])
        (self.folder / "report.csv").write_text("different")
        with self.assertRaises(ValueError):
            pilot.assess(case, **data)
