"""Synthetic issuer, signal and failure cases, including a package isolated from Git."""
from copy import deepcopy
import json
import unittest

from scripts import aois, opportunities as o, vocabulary
import test_institution_map as maps
import test_plugin


def sample():
    data, ledger, mapping = maps.fixture()
    graph = data["records"]
    now = graph["run1"]["as_of"]
    url = "https://example.org/calls"
    ledger["instances"]["hr"] = dict(source="hr", url=url, original=None)
    ledger["access"]["hr"] = dict(ledger["access"]["units"], instance="hr", checked=now, valid_through=now)
    ledger["observations"].append(dict(ledger["observations"][0], instance="hr", observed=now,
                                       reference="read", access_reference="hr"))
    graph["hr"] = dict(kind="source", url=url, authority="issuer", lineage="example")
    graph["read"] = dict(graph["units-en"], source="hr", resolved=url, retrieved=now)
    graph["course"] = dict(kind="programme", name="Fiction PhD", unit="hidden", route="doctoral")
    graph["round"] = dict(kind="cycle", programme="course", label="Spring", start=None, end=None,
                          rolling=True, recurring=True)
    graph["terms"] = dict(kind="funding", amount="100.00", currency="NOK", basis="unknown",
                          duration="12 months", period="monthly", fees=None, benefits=None, share=None,
                          evidence=["box"])
    graph["job"] = dict(kind="opportunity", cycle="round", title="Fictional research post",
                        contacts=[], funding=["terms"], route="doctoral")
    graph["box"] = dict(kind="evidence", observation="read", locator="Application", subjects=["job", "terms"],
                        passage="Apply for this open post by March 2. Stipend of NOK 100 monthly for a year.")
    graph["open"] = dict(kind="claim", subject="job", predicate="opening", value="open", effective=now,
                         verified=now, confidence="high", status="verified", route="doctoral",
                         supports=["box"], refutes=[], timezone=None)
    graph["date"] = dict(graph["open"], predicate="deadline", value="2026-03-02")
    mapping.update(graph_sha256=vocabulary.digest(data), ledger_sha256=vocabulary.digest(ledger))
    review = o.prepare(data, ledger, mapping)[0]
    review["calls"]["job"].update(attachments="none", processes={
        "job": dict(type="employment", requires=[], instructions=["box"], deadlines=["date"])})
    review["routes"]["doctoral"].update(observations=["read"], leads=["job"])
    return data, ledger, mapping, review


class OpportunityTests(unittest.TestCase):
    def setUp(self):
        self.data, self.ledger, self.mapping, self.review = sample()
        self.graph = self.data["records"]
        self.visit = self.ledger["observations"][-1]
        self.call = self.review["calls"]["job"]

    def audit(self):
        self.mapping.update(graph_sha256=vocabulary.digest(self.data), ledger_sha256=vocabulary.digest(self.ledger))
        shell = o.prepare(self.data, self.ledger, self.mapping)[0]
        self.review.update({k: v for k, v in shell.items() if k.endswith("_sha256")})
        return o.audit(self.data, self.ledger, self.mapping, self.review)

    def test_routes_without_rank_or_people(self):
        report = self.audit()
        self.assertEqual(report["calls"]["job"]["state"], "current_call")
        self.assertEqual(report["inventory"]["terms"], self.graph["terms"])
        self.assertIsNone(report["claims"]["date"]["timezone"])
        self.assertEqual(report["coverage"], "partial")
        self.assertEqual(set(report["routes"]), o.sources.ROUTES)
        self.assertEqual(report["routes"]["doctoral"]["inspected"], 1)
        self.assertTrue(all(v["planned"] for v in report["routes"].values()))
        self.assertEqual(report["requests"], 0)

    def test_review_placement_and_future_publication(self):
        for change in ("route", "placement", "publication", "deadline", "claim", "alias"):
            with self.subTest(change=change):
                self.setUp()
                if change == "route":
                    self.review["routes"]["doctoral"]["observations"] = []
                if change == "placement":
                    self.mapping["units"]["farm"]["placement"] = []
                if change == "publication":
                    self.graph["read"]["published"] = "2026-03-01"
                    with self.assertRaises(o.records.Invalid):
                        self.audit()
                    continue
                if change == "deadline":
                    self.graph["date"]["verified"] = None
                    self.graph["date"]["status"] = "unverified"
                if change == "claim":
                    self.graph["appeal"] = dict(self.graph["box"], passage="Dates to be revised.")
                    self.graph["date"].update(status="disputed", refutes=["appeal"])
                if change == "alias":
                    self.ledger["instances"]["alias"] = dict(self.ledger["instances"]["hr"])
                    self.ledger["observations"].append(dict(
                        self.visit, instance="alias", pages=0, status="blocked", gap="Blocked",
                        reference="failed", access_reference=None))
                report = self.audit()
                self.assertEqual(report["calls"]["job"]["state"], "uncertain")
                self.assertIn("box", report["leads"])

    def test_delegation_needs_the_explicit_issuer_passage(self):
        url = "https://example.org/delegated"
        self.graph["ats"] = dict(self.graph["hr"], url=url, authority="delegated")
        self.graph["page"] = dict(self.graph["read"], source="ats", resolved=url)
        self.graph["ad"] = dict(self.graph["box"], observation="page")
        self.ledger["instances"]["ats"] = dict(source="ats", url=url, original="hr")
        self.ledger["access"]["ats"] = dict(self.ledger["access"]["hr"], instance="ats")
        self.ledger["observations"].append(dict(self.visit, instance="ats", reference="page",
                                                 access_reference="ats", delegation_reference="box"))
        self.review["routes"]["doctoral"]["observations"].append("page")
        self.graph["open"]["supports"] = ["ad"]
        self.assertEqual(self.audit()["calls"]["job"]["state"], "current_call")
        self.graph["pi"] = dict(kind="person", name="Fiction Supervisor")
        self.graph["ad"]["subjects"] = ["job", "pi"]
        self.graph["join"] = dict(self.graph["open"], subject="pi", predicate="availability", value="accepting")
        self.assertIsNone(self.audit()["availability"][0]["stated"])
        self.graph["box"]["subjects"].append("pi")
        self.assertEqual(self.audit()["availability"][0]["stated"], "accepting")
        self.review["routes"]["doctoral"]["observations"] = ["page"]
        self.assertIsNone(self.audit()["availability"][0]["stated"])
        self.review["routes"]["doctoral"]["observations"].append("read")
        self.ledger["observations"][-1]["delegation_reference"] = "p-units-en"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")

    def test_partial_pages_and_supersession(self):
        self.visit.update(status="partial", cursor="safe-page2", gap="Page missing")
        result = self.audit()
        self.assertEqual(result["calls"]["job"]["state"], "uncertain")
        self.assertTrue(any(g.get("cursor") == "safe-page2" for g in result["gaps"]))
        self.visit.update(status="inspected", cursor=None, gap=None)
        self.ledger["observations"].append(dict(self.visit, reference="failed", status="blocked",
                                                 pages=0, gap="Removed"))
        result = self.audit()
        self.assertEqual(result["calls"]["job"]["state"], "uncertain")
        self.assertEqual(result["routes"]["doctoral"]["leads"], ["job"])

    def test_old_redirected_or_unread_evidence_and_unconfirmed_attachments(self):
        for change in (dict(captured="2026-01-02"), dict(resolved="https://elsewhere.example.org/ad")):
            with self.subTest(change=change):
                self.graph["read"].update(change)
                self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
                self.setUp()
        self.call.update(attachments="partial", documents=["box"])
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
        self.call.update(attachments="reviewed", documents=["p-past-en"])
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")

    def add_document(self, url):
        self.graph["file"] = dict(self.graph["hr"], url=url)
        self.graph["file-read"] = dict(self.graph["read"], source="file", resolved=url)
        self.graph["annex"] = dict(self.graph["box"], observation="file-read", locator="Page 5",
                                    passage="Deadline: March 2.")
        self.ledger["instances"]["file"] = dict(source="hr", url=url, original=None)
        self.ledger["access"]["file"] = dict(self.ledger["access"]["hr"], instance="file")
        self.ledger["observations"].append(dict(self.visit, instance="file", reference="file-read",
                                                 access_reference="file"))
        self.review["routes"]["doctoral"]["observations"].append("file-read")
        self.call.update(attachments="reviewed", documents=["annex"])

    def test_attachments_must_be_separate_from_opening_body(self):
        self.call.update(attachments="reviewed", documents=["box"])
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
        self.graph["copy"] = dict(self.graph["box"], locator="Other section")
        self.call["documents"] = ["copy"]
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
        self.add_document("https://EXAMPLE.org:443/calls")
        self.ledger["observations"][-1]["language"] = "nb"
        self.graph["file-read"]["language"] = "nb"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")

    def test_distinct_attachment_can_supply_deadline_and_additional_proof(self):
        self.add_document("https://example.org/annex.pdf")
        self.graph["date"]["supports"] = ["annex"]
        self.graph["open"]["supports"] = ["box", "annex"]
        self.assertEqual(self.audit()["calls"]["job"]["state"], "current_call")
        self.graph["open"]["supports"] = ["annex"]
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")

    def test_availability_needs_its_own_route_review(self):
        self.graph["pi"] = dict(kind="person", name="Fiction Supervisor")
        self.graph["box"]["subjects"].append("pi")
        self.graph["wants"] = dict(self.graph["open"], subject="pi", predicate="availability",
                                   value="accepting", route="masters")
        self.assertIsNone(self.audit()["availability"][0]["stated"])
        self.graph["wants"]["route"] = "doctoral"
        self.assertEqual(self.audit()["availability"][0]["stated"], "accepting")
        self.review["routes"]["doctoral"]["observations"] = []
        self.assertIsNone(self.audit()["availability"][0]["stated"])
        self.graph["staff-en"]["retrieved"] = self.graph["run1"]["as_of"]
        self.ledger["access"]["staff"]["valid_through"] = self.graph["run1"]["as_of"]
        for obs in self.ledger["observations"]:
            if obs["reference"] == "staff-en":
                obs["observed"] = self.graph["run1"]["as_of"]
        self.graph["roster"] = dict(self.graph["box"], subjects=["pi"], observation="staff-en")
        self.graph["wants"]["supports"] = ["roster"]
        self.assertEqual(self.audit()["availability"][0]["stated"], "accepting")

    def test_separate_processes_and_deadlines(self):
        self.graph["apply"] = dict(self.graph["date"], value="2026-04-04", timezone="Europe/Oslo")
        steps = self.call["processes"]
        steps["enrol"] = dict(type="admission", requires=["job"], instructions=["box"], deadlines=["apply"])
        result = self.audit()
        self.assertEqual(result["calls"]["job"]["process_order"], ["job", "enrol"])
        self.assertEqual(result["calls"]["job"]["state"], "uncertain")
        self.assertEqual(result["claims"]["apply"]["timezone"], "Europe/Oslo")
        steps["job"]["requires"] = ["enrol"]
        with self.assertRaises(ValueError):
            self.audit()

    def test_no_inferred_closure(self):
        self.graph["date"]["value"] = "2026-01-01"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
        self.graph["no"] = dict(self.graph["open"], value="closed")
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
        del self.graph["open"]
        self.graph["no"]["verified"] = "2026-01-02"
        self.graph["no"]["status"] = "unverified"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")
        self.graph["round"]["end"] = "2026-01-31"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")

    def test_archive_grant_project_and_thesis_survive_without_a_call(self):
        for key in ("open", "date", "job"):
            del self.graph[key]
        self.graph["box"].update(subjects=["project", "grant", "thesis", "terms"], observation="past-en")
        self.graph["past"]["authority"] = "archive"
        self.graph["past-en"]["captured"] = "2025-01-03"
        self.graph["project"] = dict(kind="project", title="Past study", unit="hidden", investigators=[],
                                     start="2024-01-01", end="2025-01-01", evidence=["box"])
        self.graph["grant"] = dict(kind="grant", title="Past award", project="project",
                                   funding="terms", evidence=["box"])
        self.graph["thesis"] = dict(kind="history", subject="project", event="Supervised thesis",
                                    occurred="2024-06-01", evidence=["box"])
        del self.review["calls"]["job"]
        self.review["routes"]["doctoral"].update(observations=["past-en"], leads=["project", "grant"])
        self.review["hypotheses"].append(dict(signal="grant", question="Future renewal?"))
        report = self.audit()
        self.assertEqual(report["calls"], {})
        self.assertEqual(set(report["signals"]), {"thesis", "grant", "project"})
        self.assertEqual(report["leads"]["box"]["captured"], "2025-01-03")
        self.assertEqual(report["signals"]["thesis"]["occurred"], "2024-06-01")
        self.assertEqual(report["inventory"]["terms"]["amount"], "100.00")

    def test_issuer_closure_and_superseded_date(self):
        self.graph["open"]["value"] = "closed"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "historical")
        self.graph["date"]["status"] = "unverified"
        self.assertEqual(self.audit()["calls"]["job"]["state"], "uncertain")

    def test_route_dated_statements_and_history(self):
        self.graph["box"]["subjects"].append("hidden")
        self.mapping["reconciled"]["read"] = ["box"]
        self.graph["wants"] = dict(self.graph["open"], subject="hidden", predicate="availability",
                                   value="conditional")
        self.graph["event"] = dict(kind="history", subject="job", event="Reopened",
                                    occurred="2026-01-03", evidence=["box"])
        self.review["hypotheses"].append(dict(signal="event", question="Will a future cohort recur?"))
        result = self.audit()
        self.assertEqual(result["availability"][0]["stated"], "conditional")
        self.assertIn("event", result["signals"])
        self.graph["declines"] = dict(self.graph["wants"], route="  Doctoral ", value="not-accepting")
        self.assertIsNone(self.audit()["availability"][0]["stated"])
        self.graph["declines"]["route"] = "masters"
        self.graph["wants"]["effective"] = "2026-01-03"
        result = self.audit()
        self.assertEqual(len(result["availability"]), 2)
        self.assertEqual([x["stated"] for x in result["availability"]], [None, None])

    def test_missing_route_and_stale_review_refused(self):
        bad = deepcopy(self.review)
        del bad["routes"]["masters"]
        with self.assertRaises(ValueError):
            o.audit(self.data, self.ledger, self.mapping, bad)
        self.graph["job"]["title"] = "New"
        self.mapping["graph_sha256"] = vocabulary.digest(self.data)
        with self.assertRaises(ValueError):
            o.audit(self.data, self.ledger, self.mapping, self.review)


class OpportunityPackage(test_plugin.PluginFixture):
    cli = test_plugin.PluginTests.cli

    def test_packaged_operation(self):
        self.build()
        data, ledger, mapping, review = sample()
        work = self.root / "private-example"
        work.mkdir(mode=0o700)
        for key, value in (("data", data), ("ledger", ledger), ("mapping", mapping), ("review", review)):
            aois.create(work / key, json.dumps(value))
        args = ["--json", "opportunities", "--offline", work / "data", work / "ledger", work / "mapping"]
        shell = work / "starter.json"
        report = work / "reviewed.json"
        self.cli(*args, shell)
        self.assertEqual(aois.load(shell), o.prepare(data, ledger, mapping)[0])
        result = self.cli(*args, report, "--review", work / "review")
        self.assertNotIn("Fictional research post", result)
        self.assertNotIn(str(work), result)
        self.assertEqual(aois.load(report), o.audit(data, ledger, mapping, review))
        self.cli(*args, report, denied=True)
