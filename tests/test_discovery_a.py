"""Synthetic I16 input through frozen case, offline discovery and prospective receipts."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmark import checkpoint_a as clock, discovery_a as work
import test_pilot_a as fixture


def utc(seconds):
    return (datetime(2026, 2, 1, 10, tzinfo=timezone.utc) + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def seal(requests=7, pages=0):
    return dict(reference_sha256="f" * 64, custodian="editor", sealed_at=utc(-1), usage_sha256="1" * 64,
                counters=dict({k: 0 for k in clock.work.LIMITS if k != "elapsed_seconds"}, requests=requests, pages=pages))


def plan():
    return dict(brief_sha256="b" * 64, custodian="editor",
                operator="writer", primary="first", alternate="second", deadline=utc(600),
                limits=dict(clock.work.LIMITS, elapsed_seconds=600), review_seconds=100, reporting_seconds=40)


class Discovery(fixture.test_investigation.Rehearsal, fixture.test_plugin.PluginFixture):
    cli = fixture.PilotA.cli
    call = fixture.PilotA.call
    freeze = fixture.PilotA.freeze
    republish = fixture.PilotA.republish

    def test_operator(self):
        self.build()
        # The discovery operator has only an opaque commitment.
        key = dict(fixture.key(), sealed_at=utc(-1), custodian="editor")
        self.reference = fixture.save(self.root / "sealed.json", key)
        descriptor = self.freeze("first", False)
        descriptor.update(discovery_started_at=utc(0), frozen_at=utc(180))
        data = self.bundle
        # Leave one non-English directory gap to stay inside the 30-page ceiling.
        visits = data["ledger"]["observations"]
        visits.remove(next(obs for obs in visits if obs["reference"] == "units-nn"))
        data["mapping"]["reconciled"].pop("units-nn")
        for record in ("units-nn", "p-units-nn"):
            data["graph"]["records"].pop(record)
        for obs in visits:
            obs["observed"] = key["as_of"]
            data["ledger"]["access"][obs["access_reference"]]["valid_through"] = key["as_of"]
            data["graph"]["records"][obs["reference"]]["retrieved"] = key["as_of"]
        graph = data["graph"]["records"]
        quote = "Fictional research post is part of Fiction PhD."
        graph["box"].update(subjects=["job", "terms", "prior", "course"], passage=quote)
        _, _, _, data["people"], data["routes"] = fixture.test_research_audit.freeze(
            data["graph"], data["ledger"], data["mapping"], data["routes"])
        self.republish_descriptor = self.republish(descriptor)
        case = fixture.save(self.root / "case-pin.json", self.republish_descriptor)
        archive = ("The department recruited for the Copper Research Group and Silver Team in 2016. "
                   "Members also worked at the Ash Laboratory. Forskningsgruppen for Kart søker studenter.")
        originals = {"read": {"Application": archive, "Notice": "Copper Research Group. The Stellar Mapping (SMX) research group studies satellites. "
                                                            "The research group Silver Leaf secured a grant."},
                     "units-en": {"lead": "I am seeking PhD students, apply by 5 June 2027.\n"
                                          "I am seeking PhD students, apply by 5 June 2027.\n"
                                          "Jeg søker stipendiater. Søknadsfrist 4. mai.\n"
                                          "Previously I was hiring research assistants.\n"
                                          "I may accept masters students if funding arrives.",
                                  "peer": "Professor. PhD students and staff list.",
                                  "staff": "I am recruiting doctoral students. Deadline 23 May."}}
        raw = fixture.save(self.root / "raw.json", originals)
        out = self.root / "discovery.json"
        cmd = [sys.executable, "-B", str(Path(work.__file__)), "--case", *case, "--excerpts", *raw,
               "--output", str(out)]
        run = subprocess.run(cmd, capture_output=True)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (2, b"blocked\n", b""))
        result = json.loads(out.read_bytes())
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["actionable"], [])
        self.assertTrue({"job", "hidden", "lead", "peer", "course", "prior"} <= result["inventory"].keys())
        self.assertEqual([x["name"] for x in result["groups"]],
                         ["Copper Research Group", "Silver Team", "Ash Laboratory",
                          "Forskningsgruppen for Kart", "Copper Research Group",
                          "Stellar Mapping (SMX) research group", "research group Silver Leaf"])
        self.assertEqual(len({x["id"] for x in result["groups"]}), 7)
        self.assertEqual(result["passages"][0]["raw"], archive)
        self.assertEqual(result["groups"][0]["observation"], "read")
        self.assertTrue(all(x["current"] == "unknown" for x in result["groups"]))
        self.assertTrue(all(x["state"] == "held" for x in result["programme_edges"]))
        self.assertEqual(len(result["recruitment"]), 5)
        one, two, old, vague, unbound = result["recruitment"]
        self.assertEqual((unbound["person"], unbound["state"], unbound["deadline_context"]), (None, "held", None))
        self.assertEqual((one["person"], one["state"], one["routes"]), ("lead", "uncertain", ["doctoral"]))
        self.assertIn("5 June", one["deadline_context"])
        self.assertIsNone(two["deadline_context"])
        self.assertEqual(two["state"], "uncertain")
        self.assertEqual((old["state"], vague["state"]), ("held", "held"))
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)
        for excerpt, expected in ((quote, "candidate"), ("It is false that " + quote, "held"),
                                  ("The department recruits doctoral students.", "held")):
            originals["read"]["Application"] = excerpt
            originals["units-en"]["lead"] += "\nI am not seeking PhD students."
            variant = work.discover(case, fixture.save(self.root / "variant.json", originals))
            edges = {x["subject"]: x for x in variant["programme_edges"]}
            self.assertEqual(edges["job"]["state"], expected)
            self.assertEqual(edges["course"]["state"], "held")
            self.assertEqual(variant["recruitment"][0]["state"], "held")
        originals["read"]["Application"] = "Marine and Energy Research Group. Forskningsgruppen for Hav og Klima."
        for invitation in ("I am hiring\nPhD students.", "Jeg søker\nstipendiater."):
            originals["units-en"]["lead"] = invitation
            check = work.discover(case, fixture.save(self.root / "probe.json", originals))
            self.assertEqual([x["name"] for x in check["groups"][:2]],
                             ["Marine and Energy Research Group", "Forskningsgruppen for Hav og Klima"])
            self.assertEqual(check["recruitment"][0]["excerpt"], invitation)
        for wording in ('Prof. Another: "I am recruiting PhD students."',
                        "I am recruiting PhD students. Applications are closed."):
            originals["units-en"]["lead"] = wording
            lead = work.discover(case, fixture.save(self.root / "probe.json", originals))["recruitment"][0]
            self.assertEqual(lead["state"], "held")
            if "Another" in wording:
                self.assertIsNone(lead["person"])
        for title in ("Department of Fiction", "Department of PhD Studies", "PhD studentship"):
            graph["course"]["name"] = title
            host = quote.replace("Fiction PhD", title)
            graph["box"]["passage"] = host
            passage = dict(result["passages"][0], raw=host)
            self.assertTrue(all(x["state"] == "held" for x in work.programme_edges(graph, [passage])))
        graph["course"]["name"] = "Fiction PhD"
        unit_quote = "Fiction PhD is offered by " + graph["hidden"]["name"] + "."
        graph["box"].update(passage=unit_quote, subjects=["course", "hidden"])
        passage.update(raw=unit_quote, subjects=["course", "hidden"])
        supported = {x["subject"]: x for x in work.programme_edges(graph, [passage])}
        self.assertEqual(supported["course"]["state"], "candidate")
        self.assertEqual(supported["job"]["state"], "held")
        self.assertEqual(work.pilot.read(case), self.republish_descriptor)
        self.clock_run(case, raw, (str(out), fixture.storage.digest(out.read_bytes())))

    def clock_run(self, case, raw, output):
        folder = self.root / "serial"
        folder.mkdir(mode=0o700)
        log = fixture.ledger(self.pin)
        log.update(started_at=utc(-30), stopped_at=utc(160))
        page = dict(log["actions"][1], retry_of=None, seconds=1)
        prefix = [dict(page, id=f"sealed-{i}", type="query") for i in range(7)]
        log["actions"] = prefix.copy()
        groups = []
        visits = self.bundle["ledger"]["observations"]
        for i, obs in enumerate(visits):
            ident = f"open-{i}"
            log["actions"].append(dict(page, id=ident, source=obs["instance"], language=obs["language"],
                                       outcome=clock.pilot.outcome_for(obs["status"])))
            groups.append([ident] * max(1, obs["pages"]))
        usage = fixture.save(self.root / "usage.json", log)
        key = fixture.key()
        brief = fixture.save(self.root / "brief.json", dict(institution=key["institution"], aliases=[],
            scope=key["scope"], as_of=key["as_of"], commit=self.bundle["source_sha"],
            start=int(clock.pilot.timestamp(utc(-30)).timestamp())))
        split = fixture.save(self.root / "reconcile.json", dict(schema="aois-reconciliation-a/1",
            case_sha256=case[1], usage_sha256=usage[1], brief_sha256=brief[1], controller="controller",
            basis="Synthetic ordered observations", custodian_actions=[a["id"] for a in prefix],
            observation_actions=groups, planner_actions=[]))
        pins = dict(case=case, usage=usage, reference=self.reference, brief=brief, reconciliation=split,
                    omissions=fixture.save(self.root / "missing.json", {"absent": "No candidate after review"}))
        proposal = fixture.save(self.root / "plan.json", dict(plan(), brief_sha256=brief[1]))
        previous = "new"

        def event(at, name, receipt=None):
            nonlocal previous
            if receipt and isinstance(receipt, dict):
                receipt = fixture.save(self.root / f"{at}-{name}.json", receipt)
            with patch.object(clock, "stamp", return_value=utc(at)):
                extra = dict(extracts=raw, output=output) if name == "freeze" else {}
                if name in ("submit", "finish"):
                    extra = pins.copy()
                result = clock.checkpoint(proposal, folder, previous, name, receipt, **extra)
            path = folder / f"{result['sequence']}.json"
            self.assertEqual(json.loads(path.read_bytes()), result)
            previous = fixture.storage.digest(path.read_bytes())
            return result["state"]

        self.assertEqual(event(-30, "start")["discovery_stop"], clock.pilot.timestamp(utc(330)).timestamp())
        counts = dict.fromkeys(clock.work.LIMITS, 0)
        event(-29, "step", dict(counts, requests=7, pages=0, elapsed_seconds=30))
        with self.assertRaises(ValueError):
            event(-1, "seal", seal(0, 0))
        event(-1, "seal", dict(seal(), reference_sha256=self.reference[1],
              usage_sha256=work.digest(dict(started_at=log["started_at"], actions=prefix))))
        event(0, "step", dict(counts, requests=33, pages=30,
                              retries=2, elapsed_seconds=210))
        with self.assertRaises(ValueError):
            event(2, "step", dict(counts, requests=33, elapsed_seconds=4))
        with self.assertRaises(ValueError):
            event(179, "freeze", case)
        event(181, "freeze", case)
        first = dict(reviewer="first", independent=True, blinded=True, unexposed=True)
        event(190, "begin", first)
        stop = dict(reviewer="first", reason="failed", stopped=True, isolated=True)
        with self.assertRaises(ValueError):
            event(200, "replace", dict(stop, isolated=False))
        event(210, "replace", stop)
        with self.assertRaises(ValueError):
            event(211, "begin", dict(first, reviewer="second", unexposed=False))
        event(220, "begin", dict(first, reviewer="second"))
        verdict = dict(fixture.verdict(case[1], self.reference[1]), reviewer="second",
                       reviewed_at=utc(275), review_seconds=55)
        for bad in (dict(verdict, reviewer="first"), dict(verdict, errors={}), dict(verdict, reviewed_at=utc(240)),
                    dict(verdict, independent=False), dict(verdict, matches={"partial": {}})):
            with self.assertRaises(ValueError):
                event(280, "submit", bad)
        for bad in (dict(verdict, matches={"nonexistent": next(iter(verdict["matches"].values()))}),
                    dict(verdict, matches={}), dict(verdict, case_sha256="2"*64)):
            with self.assertRaises((ValueError, KeyError)):
                event(280, "submit", bad)
        checked = fixture.save(self.root / "proposed.json", verdict)
        for k in ("requests", "pages"):
            snapshot = json.loads((folder / f"{len(list(folder.iterdir()))-1}.json").read_bytes())["state"]
            snapshot["used"][k] = snapshot["custody_used"][k]
            with self.assertRaises(ValueError):
                clock.reconcile(snapshot, clock.pilot.read(proposal), checked, **pins)
        with self.assertRaises(ValueError):
            event(280, "submit", dict(verdict, matches={"known": dict(verdict["matches"]["known"],
                                                                      evidence=["box"])} |
                                      {k: v for k, v in verdict["matches"].items() if k != "known"}))
        submitted = event(280, "submit", verdict)
        pins["review"] = fixture.save(self.root / "review.json", verdict)
        report = clock.pilot.assess(case, usage_pair=usage, reference_pair=self.reference,
                                    reconciliation_pair=split, brief_pair=brief, review_pair=pins["review"])
        pins["assessment"] = fixture.save(self.root / "report-clock.json", report)
        finish = dict(review_sha256=submitted["review_sha256"], case_sha256=case[1], complete=True,
                      reviewer="second", discovery_sha256=output[1])
        with self.assertRaises(ValueError):
            event(321, "finish", finish)
        correct = pins["assessment"]
        pins["assessment"] = fixture.save(self.root / "other.json", dict(report, release_authorized=True))
        with self.assertRaises(ValueError):
            event(310, "finish", finish)
        pins["assessment"] = correct
        final = event(315, "finish", finish)
        self.assertEqual(final["used"]["elapsed_seconds"], 345)
        self.assertEqual(final["used"]["requests"], 40)
        self.assertEqual(final["custody_used"]["requests"], 7)
        self.assertEqual(final["frozen"]["discovery_sha256"], output[1])
        self.assertEqual(final["phase"], "recorded")
        with self.assertRaises(ValueError):
            event(316, "replace", stop)
        original = folder / "1.json"
        original.write_bytes(original.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            event(317, "finish", finish)
        self.assertEqual([x["outcome"] for x in final["attempts"]], ["failed", "submitted"])


class ClockTests(unittest.TestCase):
    def test_operator(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            serial = folder / "serial"
            serial.mkdir(mode=0o700)
            current = datetime.now(timezone.utc).replace(microsecond=0)
            proposal = fixture.save(folder / "plan.json", dict(plan(), deadline=(
                current + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")))
            cmd = [sys.executable, "-B", str(Path(clock.__file__)), "--plan", *proposal,
                   "--directory", str(serial), "--event", "start", "--previous", "new"]
            run = subprocess.run(cmd, capture_output=True)
            self.assertEqual((run.returncode, run.stdout, run.stderr), (2, b"custody\n", b""))
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 1)

    def test_limits_and_delay(self):
        p = plan()
        start = clock.pilot.timestamp(utc(0)).timestamp()
        for bad in (dict(p, reporting_seconds=None), dict(p, alternate="FIRST"), dict(p, deadline=utc(240)),
                    dict(p, sealed_at=utc(1)), dict(p, limits=dict(p["limits"], pages=31))):
            with self.assertRaises(ValueError):
                clock.plan_start(bad, start)
        state = clock.plan_start(p, start)
        step = dict.fromkeys(clock.work.LIMITS, 0)
        step.update(elapsed_seconds=10, requests=1)
        multi = clock.plan_start(p, start)
        clock.advance(p, multi, "step", dict(step, pages=3), start)
        self.assertEqual((multi["used"]["requests"], multi["used"]["pages"]), (1, 3))
        for change in (dict(elapsed_seconds=361), dict(requests=41), dict(spend_usd_micros=1)):
            with self.assertRaises(ValueError):
                clock.advance(p, state, "step", dict(step, **change), start)
        clock.advance(p, state, "step", step, start)
        with self.assertRaises(ValueError):
            clock.advance(p, state, "seal", seal(), start + 1)
        clock.advance(p, state, "seal", dict(seal(1, 0), sealed_at=utc(1)), start + 1)
        clock.advance(p, state, "step", dict(step, elapsed_seconds=9), start + 1)
        frozen = dict(schema="aois-frozen-a/1", case_sha256="c" * 64, discovery_sha256="d" * 64)
        for offset in (-1, 11, 361):
            with self.assertRaises(ValueError):
                clock.advance(p, state, "freeze", frozen, start + offset)
        clock.advance(p, state, "freeze", frozen, start + 10)
        delay = dict(reviewer="first", reason="delayed", stopped=True, isolated=True)
        with self.assertRaises(ValueError):
            clock.advance(p, state, "replace", delay, start + 461)
        clock.advance(p, state, "replace", delay, start + 455)
        alternate = dict(reviewer="second", independent=True, blinded=True, unexposed=True)
        with self.assertRaises(ValueError):
            clock.advance(p, state, "begin", alternate, start + 461)
        clock.advance(p, state, "begin", alternate, start + 459)
        with self.assertRaises(ValueError):
            clock.advance(p, state, "submit", {}, start + 601)
