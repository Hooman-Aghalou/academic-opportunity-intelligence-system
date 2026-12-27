"""Broad offline discovery on fictional I12 records, including the packaged operation."""
import json
import unittest

from scripts import aois, institution_map, researchers as r
import test_institution_map as maps
import test_plugin


def sample():
    data, ledger, mapping = maps.fixture()
    graph = data["records"]
    for key in ("new", "moved", "weak", "junior", "guest", "empty"):
        graph[key] = dict(kind="person", name="Same Name")
    graph["works"]["authority"] = "scholarly"
    graph["paper"] = dict(kind="output", title="Mixed research", published="1997-01-03",
                          authors=["moved", "guest", "weak"], evidence=["slot", "overall", "foreign"])
    graph["slot"] = dict(kind="evidence", observation="works-en", subjects=["moved", "paper", "uni"],
                         locator="Author 1", passage="First author lists Example University.")
    graph["foreign"] = dict(kind="evidence", observation="works-en", subjects=["guest", "paper"],
                            locator="Author 2", passage="Second author lists a different university.")
    graph["overall"] = dict(kind="evidence", observation="works-en", subjects=["paper", "uni"],
                            locator="Work", passage="Affiliations include Example University.")
    mapping["reconciled"]["works-en"] += ["slot", "overall"]
    graph["roster"] = dict(kind="evidence", observation="staff-en", subjects=["new", "hidden", "job"],
                           locator="Staff", passage="New adjunct appointed in the Tree Lab.")
    graph["job"] = dict(kind="role", title="Adjunct", person="new", unit="hidden",
                        start=None, end=None, evidence=["roster"])
    graph["former"] = dict(kind="role", title="Affiliate", person="moved", unit="farm",
                           start=None, end="2010-04-04", evidence=["previous"])
    graph["previous"] = dict(kind="evidence", observation="past-en", subjects=["moved", "farm"],
                             locator="Archive", passage="The affiliation ended in 2010.")
    graph["member"] = dict(kind="evidence", observation="groups-en", subjects=["junior", "hidden"],
                           locator="Team", passage="Research engineer in field robotics.")
    for key in ("roster", "previous", "member"):
        mapping["reconciled"][graph[key]["observation"]].append(key)
    mapping.update(graph_sha256=r.vocabulary.digest(data), ledger_sha256=r.vocabulary.digest(ledger))
    review, _ = r.prepare(data, ledger, mapping)
    review["units"]["hidden"].update(directory=["roster"], lab=["member"])
    review["passes"]["works-en"].update(channel="institution", query="Target institution")
    edges = review["authorships"]["paper"]
    edges["moved"].update(decision="target", evidence=["slot"])
    edges["guest"].update(decision="elsewhere", evidence=["foreign"])
    return data, ledger, mapping, review


class ResearcherTests(unittest.TestCase):
    def setUp(self):
        self.data, self.ledger, self.mapping, self.review = sample()
        self.graph = self.data["records"]

    def audit(self):
        return r.audit(self.data, self.ledger, self.mapping, self.review)

    def pin(self):
        self.mapping.update(graph_sha256=r.vocabulary.digest(self.data),
                            ledger_sha256=r.vocabulary.digest(self.ledger))
        self.review.update(map_sha256=r.vocabulary.digest(self.mapping),
                           graph_sha256=self.mapping["graph_sha256"], ledger_sha256=self.mapping["ledger_sha256"])

    def test_inventory_and_history(self):
        result = self.audit()
        people = result["inventory"]
        self.assertEqual(set(people), {"new", "moved", "guest", "weak", "junior", "empty"})
        self.assertEqual(people["moved"]["works"]["paper"]["affiliation"], "target")
        self.assertEqual(people["guest"]["works"]["paper"]["affiliation"], "elsewhere")
        self.assertEqual(people["weak"]["works"]["paper"]["affiliation"], "unknown")
        self.assertEqual(people["moved"]["roles"]["former"]["status"], "former")
        self.assertEqual(people["new"]["roles"]["job"]["status"], "unknown")
        self.assertEqual(people["junior"]["channels"], {"lab": ["member"]})
        self.assertEqual(people["new"]["supervision"], "unknown")
        self.assertEqual(people["new"]["recruitment"], "unknown")
        self.assertEqual(result["coverage"], "partial")
        self.assertTrue(any(g.get("person") == "empty" for g in result["gaps"]))
        self.assertEqual({g["channel"] for g in result["gaps"] if g["reason"] == "missing_pass"},
                         {"topic", "text", "history"})

    def test_same_work_author_and_target_are_indivisible(self):
        choice = self.review["authorships"]["paper"]["weak"]
        for key in ("slot", "overall", "foreign", "member"):
            choice.update(decision="target", evidence=[key])
            row = self.audit()["inventory"]["weak"]
            self.assertEqual(row["works"]["paper"]["affiliation"], "unknown")
        choice["evidence"] = ["slot"]
        for subjects in (["paper", "moved", "weak", "uni"], ["paper", "weak"], ["paper", "uni"]):
            self.graph["slot"]["subjects"] = subjects
            self.pin()
            self.assertEqual(self.audit()["inventory"]["weak"]["works"]["paper"]["affiliation"], "unknown")

    def current_roster(self):
        self.graph["checked"] = dict(kind="claim", subject="job", predicate="fact", value="current role",
            route=None, effective="2026-02-01", verified="2026-02-01", confidence="high",
            status="verified", supports=["roster"], refutes=[], timezone=None)
        self.ledger["access"]["staff"]["valid_through"] = "2026-02-01"
        self.graph["staff-en"]["retrieved"] = "2026-02-01"
        next(o for o in self.ledger["observations"] if o["reference"] == "staff-en")["observed"] = "2026-02-01"
        self.pin()

    def test_unconfirmed_placement_blocks_current_even_for_descendants(self):
        self.current_roster()
        for key in ("hidden", "farm"):
            with self.subTest(unit=key):
                screen = self.mapping["units"][key]
                placement = screen["placement"]
                screen["placement"] = []
                self.pin()
                person = self.audit()["inventory"]["new"]
                self.assertEqual(person["roles"]["job"]["status"], "unknown")
                self.assertIn("roster", person["channels"]["directory"])
                screen["placement"] = placement

    def test_identical_roster_row_cannot_verify_distinct_appointments(self):
        self.current_roster()
        self.graph["copy"] = dict(self.graph["roster"], subjects=["guest", "second", "hidden"])
        self.mapping["reconciled"]["staff-en"].append("copy")
        self.graph["second"] = dict(self.graph["job"], person="guest", evidence=["copy"])
        self.graph["second-claim"] = dict(self.graph["checked"], subject="second", supports=["copy"])
        copy = self.graph["copy"]
        for locator, passage in ((" ＳＴＡＦＦ ", "Other roster row"),
                                 ("Different locator", self.graph["roster"]["passage"].upper()),
                                 ("Staff", self.graph["roster"]["passage"])):
            with self.subTest(locator=locator):
                copy.update(locator=locator, passage=passage)
                self.pin()
                people = self.audit()["inventory"]
                self.assertEqual(people["new"]["roles"]["job"]["status"], "unknown")
                self.assertEqual(people["guest"]["roles"]["second"]["status"], "unknown")
        copy.update(locator="Staff 2", passage="Guest is a different adjunct in the Tree Lab.")
        self.pin()
        self.assertEqual(self.audit()["inventory"]["guest"]["roles"]["second"]["status"], "current")

    def test_new_and_moved_have_independent_roles(self):
        self.current_roster()
        self.graph["staff-en"]["retrieved"] = "2026-01-02"
        next(o for o in self.ledger["observations"] if o["reference"] == "staff-en")["observed"] = "2026-01-02"
        self.pin()
        self.assertEqual(self.audit()["inventory"]["new"]["roles"]["job"]["status"], "unknown")
        self.current_roster()
        row = self.audit()["inventory"]["new"]
        self.assertEqual(row["roles"]["job"]["status"], "current")
        self.assertEqual(row["supervision"], "unknown")
        self.graph["staff"]["authority"] = "scholarly"
        self.pin()
        self.assertEqual(self.audit()["inventory"]["new"]["roles"]["job"]["status"], "unknown")

    def test_independent_scholarly_passes_and_frontier(self):
        observations = self.ledger["observations"]
        by_ref = {o["reference"]: o for o in observations}
        by_ref["works-nb"]["filters"] = ["Topic3"]
        by_ref["works-nn"]["filters"] = ["tree imagery"]
        self.review["passes"]["works-nb"].update(channel="topic", query="Topic3")
        self.review["passes"]["works-nn"].update(channel="text", query="tree imagery")
        by_ref["works-en"].update(years="1990-2009")
        self.review["passes"]["works-en"].update(channel="history", query="all prior")
        self.graph["lead"] = dict(kind="evidence", observation="works-nb", subjects=["junior", "new", "weak"],
                                  passage="Topic list.", locator="Names")
        self.graph["textlead"] = dict(kind="evidence", observation="works-nn", subjects=["empty"],
                                      passage="Application term.", locator="Names")
        self.pin()
        report = self.audit()
        missing = {g["channel"] for g in report["gaps"] if g["reason"] == "missing_pass"}
        self.assertEqual(missing, {"institution"})
        counts = {row["channel"]: row for row in report["yield_by_channel"]}
        self.assertEqual(counts["topic"]["overlap"], 2)
        self.assertEqual(counts["topic"]["additional"], ["weak"])
        self.assertEqual(counts["text"]["exclusive"], ["empty"])
        self.assertEqual(report["inventory"]["moved"]["target_works"], ["paper"])
        self.assertTrue(any(g["reason"] == "map" for g in report["gaps"]))
        by_ref["works-nb"].update(status="partial", gap="Page limit", cursor="page2")
        self.pin()
        report = self.audit()
        self.assertTrue(any(g.get("cursor") == "page2" for g in report["gaps"]))
        self.assertIn("topic", report["inventory"]["new"]["channels"])
        self.assertTrue(any(g.get("channel") == "topic" and g["reason"] == "missing_pass"
                            for g in report["gaps"]))
        self.review["passes"]["works-nb"].update(channel="institution", query="uni")
        with self.assertRaises(ValueError):
            self.audit()

    def test_grants_theses_news_and_identity_collision_are_independent(self):
        for ref in ("projects-en", "theses-en", "notices-en", "portal-en"):
            self.graph["lead-" + ref] = dict(kind="evidence", observation=ref, subjects=["junior"],
                                             passage="Named investigator", locator="List")
        self.graph["lead-projects-en"]["subjects"] += ["completed", "award"]
        self.graph["completed"] = dict(kind="project", title="Forest robotics", unit="hidden",
            investigators=["junior"], start="2010-01-01", end="2016-01-01", evidence=["lead-projects-en"])
        self.graph["terms"] = dict(kind="funding", amount=None, currency=None, period=None, basis="unknown",
            fees=None, duration=None, benefits=None, share=None, evidence=["price"])
        self.graph["price"] = dict(kind="evidence", observation="projects-en", subjects=["terms"],
                                   passage="Amount unavailable", locator="Terms")
        self.graph["award"] = dict(kind="grant", title="Research grant", project="completed",
                                   funding="terms", evidence=["lead-projects-en"])
        for person, proof in (("junior", "member"), ("new", "roster")):
            self.graph["decision-" + person] = dict(kind="identity", person=person, other=None,
                external_id="fiction:123", action="link", basis="identifier", reason="Listed ID",
                previous=None, decided="2026-01-15", evidence=[proof])
        self.pin()
        report = self.audit()
        self.assertTrue(any(g["reason"] == "identifier_collision" for g in report["gaps"]))
        row = report["inventory"]["junior"]
        self.assertEqual(set(row["channels"]), {"lab", "project", "thesis", "news", "cris"})
        self.assertEqual(row["projects"], ["completed"])
        self.assertEqual(row["grants"], ["award"])
        self.assertEqual(row["recruitment"], "unknown")
        self.assertEqual(row["supervision"], "unknown")
        self.graph["reverse"] = dict(self.graph["decision-new"], action="undo", previous="decision-new")
        self.pin()
        report = self.audit()
        self.assertFalse(any(g["reason"] == "identifier_collision" for g in report["gaps"]))
        self.assertEqual(set(report["inventory"]["new"]["identity"]), {"decision-new", "reverse"})

    def test_mixed_work_and_author_evidence_is_unknown(self):
        self.graph["other"] = dict(self.graph["paper"], authors=["weak"], evidence=["slot"])
        self.graph["slot"]["subjects"] += ["other"]
        extra = r.prepare(self.data, self.ledger, dict(self.mapping, graph_sha256=r.vocabulary.digest(self.data)))[0]
        self.review["authorships"]["other"] = extra["authorships"]["other"]
        self.pin()
        self.assertFalse(self.audit()["inventory"]["moved"]["target_works"])

    def test_copied_locator_and_unconfirmed_boundary(self):
        self.graph["foreign"]["locator"] = "  Author  1 "
        self.pin()
        self.assertFalse(self.audit()["inventory"]["moved"]["target_works"])
        self.graph["foreign"]["locator"] = "Author 2"
        self.mapping["boundary"]["decision"] = "uncertain"
        self.pin()
        self.review["units"] = r.prepare(self.data, self.ledger, self.mapping)[0]["units"]
        self.assertFalse(self.audit()["inventory"]["moved"]["target_works"])

    def test_raw_leads_and_credited_authors(self):
        result = self.audit()
        tally = next(row for row in result["yield_by_channel"] if row["channel"] == "institution")
        self.assertEqual(tally["leads"], 2)
        self.assertEqual(tally["target_authors"], ["moved"])
        self.assertNotIn("guest", tally["target_authors"])
        self.review["units"]["hidden"]["lab"] = ["p-groups-en"]
        self.assertTrue(any(g["reason"] == "unit_people_check" and g["unit"] == "hidden"
                            and g["channel"] == "lab" for g in self.audit()["gaps"]))

    def test_original_and_resolved_author_slots_include_unlisted_evidence(self):
        graph = self.graph
        graph["copy"] = dict(graph["foreign"], locator="  Ａuthor  1 ", observation="other-page",
                             subjects=["junior", "paper"])
        graph["alternate"] = dict(graph["works"], url="https://EXAMPLE.org:443/works#author2")
        graph["other-page"] = dict(graph["works-en"], source="alternate", resolved="https://redirect.invalid/alt")
        for original, resolved, credited in (
                ("https://EXAMPLE.org:443/works#author2", "https://redirect.invalid/alt", False),
                ("https://redirect.invalid/alt", "https://EXAMPLE.ORG:443/works#alternate", False),
                ("https://example.org/Works", "https://example.org/works?B=1", True)):
            with self.subTest(original=original):
                graph["alternate"]["url"] = original
                graph["other-page"]["resolved"] = resolved
                self.pin()
                people = self.audit()["inventory"]
                self.assertEqual(bool(people["moved"]["target_works"]), credited)
                self.assertIn("copy", people["junior"]["channels"]["unknown"])
        graph["alternate"]["url"] = "https://example.org/works"
        for author in ("guest", "moved"):
            graph["copy"]["subjects"] = [author, "paper"]
            self.pin()
            self.assertFalse(self.audit()["inventory"]["moved"]["target_works"])

    def test_renamed_map_check_cannot_substitute_for_unit_people_read(self):
        original = self.graph["p-groups-en"]
        self.graph["again"] = dict(original)
        self.mapping["reconciled"]["groups-en"].append("again")
        self.review["units"]["hidden"]["lab"] = ["again"]
        for locator, passage in (("New section", original["passage"].upper()),
                                 ("  ＵＮＩＴＳ  ", "Rewritten structural text.")):
            self.graph["again"].update(locator=locator, passage=passage)
            self.pin()
            self.assertTrue(any(g["reason"] == "unit_people_check" and g["unit"] == "hidden"
                                and g["channel"] == "lab" for g in self.audit()["gaps"]))

    def test_structural_citation_for_parent_is_not_a_child_roster(self):
        self.mapping["units"]["hidden"]["traversal"] = ["member"]
        self.assertEqual(self.mapping["units"]["farm"]["traversal"], ["p-groups-en"])
        self.graph["copy"] = dict(self.graph["p-groups-en"])
        self.mapping["reconciled"]["groups-en"].append("copy")
        self.review["units"]["hidden"]["lab"] = ["copy"]
        self.pin()
        self.assertTrue(any(g["reason"] == "unit_people_check" and g["unit"] == "hidden"
                            and g["channel"] == "lab" for g in self.audit()["gaps"]))

    def test_instance_aliases_cannot_create_independent_passes(self):
        ledger = self.ledger
        graph = self.graph
        original = next(o for o in ledger["observations"] if o["reference"] == "works-en")
        access = ledger["access"]["works"]
        ledger["access"]["duplicate"] = dict(access, instance="duplicate")
        copy = dict(original, reference="same-search", instance="duplicate", access_reference="duplicate")
        ledger["observations"].append(copy)
        graph["map-copy"] = dict(graph["p-works-en"], observation="same-search")
        self.mapping["reconciled"]["same-search"] = ["map-copy"]
        passes = self.review["passes"]
        passes["works-en"].update(channel="topic", query="Topic3")
        passes["same-search"] = dict(channel="text", query="Topic3")
        for url, filters, overlap in (
                ("https://example.org/works", ["Topic3"], True),
                ("https://EXAMPLE.org:443/works#other", ["Topic3", "Bridge"], True),
                ("https://example.org/Works", ["Topic3"], False),
                ("https://example.org/works?q=other", ["Topic3"], False)):
            with self.subTest(url=url):
                original["filters"] = filters
                copy["filters"] = ["  BRIDGE ", "Topic3"] if len(filters) > 1 else ["Topic3"]
                ledger["instances"]["duplicate"] = dict(ledger["instances"]["works"], url=url)
                graph["alternate"] = dict(graph["works"], url=url)
                graph["same-search"] = dict(graph["works-en"], source="alternate", resolved=url)
                self.pin()
                result = self.audit()
                self.assertEqual(any(g["reason"] == "overlapping_passes" for g in result["gaps"]), overlap)
                checked = set(result["checked_observations"]) & {"works-en", "same-search"}
                self.assertEqual(checked, set() if overlap else {"works-en", "same-search"})
                self.assertIn("slot", result["inventory"]["moved"]["channels"]["topic"])

    def test_overlapping_passes_in_different_languages_keep_leads(self):
        for ref, label in zip(("works-en", "works-nb", "works-nn"), ("topic", "text", "history")):
            obs = next(o for o in self.ledger["observations"] if o["reference"] == ref)
            obs.update(filters=["Topic3"], years="2024-2026")
            self.review["passes"][ref].update(channel=label, query="Topic3")
        self.pin()
        report = self.audit()
        self.assertTrue(any(g["reason"] == "overlapping_passes" for g in report["gaps"]))
        self.assertFalse(set(self.review["passes"]).intersection(report["checked_observations"]))
        self.assertIn("slot", report["inventory"]["moved"]["channels"]["topic"])
        self.assertEqual({g["channel"] for g in report["gaps"] if g["reason"] == "missing_pass"},
                         {"institution", "topic", "text", "history"})

    def test_period_limited_history_needs_an_independent_earlier_window(self):
        obs = next(o for o in self.ledger["observations"] if o["reference"] == "works-nb")
        self.review["passes"]["works-nb"].update(channel="history", query="prior")
        for years, filters, valid in (("2024-2026", [], False), ("1980-1990", ["Topic3"], False),
                                      ("unknown", [], False), ("1980-1990", [], True)):
            with self.subTest(years=years, filters=filters):
                obs.update(years=years, filters=filters)
                self.pin()
                result = self.audit()
                self.assertEqual("works-nb" in result["checked_observations"], valid)
                self.assertTrue(any(g.get("observation") == "works-nb" and g["reason"] == "limited_years"
                                    for g in result["gaps"]))

    def test_stale_and_incomplete_reviews(self):
        for section in ("passes", "authorships", "units"):
            key = next(iter(self.review[section]))
            value = self.review[section].pop(key)
            with self.assertRaises(ValueError):
                self.audit()
            self.review[section][key] = value
        self.graph["new"]["name"] = "Changed"
        with self.assertRaises(ValueError):
            self.audit()


class ResearcherPackage(test_plugin.PluginFixture):
    cli = test_plugin.PluginTests.cli

    def test_packaged_private_files(self):
        self.build()
        data, ledger, mapping, review = sample()
        work = self.root / "private-example"
        work.mkdir(mode=0o700)
        for key, value in (("data", data), ("ledger", ledger), ("mapping", mapping), ("review", review)):
            aois.create(work / key, json.dumps(value))
        args = ["--json", "researchers", "--offline", work / "data", work / "ledger", work / "mapping"]
        shell = work / "starter.json"
        report = work / "inventory.json"
        self.cli(*args, shell)
        self.assertEqual(aois.load(shell), r.prepare(data, ledger, mapping)[0])
        result = self.cli(*args, report, "--review", work / "review")
        self.assertNotIn("Same Name", result)
        self.assertNotIn(str(work), result)
        self.assertEqual(aois.load(report), r.audit(data, ledger, mapping, review))
        self.cli(*args, report, denied=True)
