"""Private, synthetic mapping exercises. No remote endpoints or provider calls."""
from copy import deepcopy
import json
import unittest

from scripts import aois, institution_map as m, sources as s
import test_plugin


def fixture():
    registry, pack = s.catalog()
    ledger = s.blank(registry, pack)
    ledger["scope"] = "run1"
    graph = dict(
        run1=dict(kind="run", institution="uni", profile="fiction", profile_version="v1",
                  workflow="2.1", as_of="2026-02-01", scope="Satellite imagery", queue=[]),
        uni=dict(kind="institution", country="NO", name="Example University"),
    )
    for key, (title, parent) in dict(
            farm=("Agriculture", None), arts=("Art", None), hidden=("Tree Lab", "farm")).items():
        graph[key] = dict(kind="unit", institution="uni", name=title, parent=parent)
        if key != "arts":
            graph["check-" + key] = dict(kind="coverage", unit=key, status="checked",
                                         cursor=None, gap=None)
    reconciled = {}
    portals = {}
    for key, source in pack["sources"].items():
        if source["family"] not in m.FAMILIES:
            continue
        url = "https://example.org/" + key
        ledger["instances"][key] = dict(source=key, url=url,
                                         original="units" if source["family"] == "archive" else None)
        ledger["access"][key] = dict(instance=key, provider="native", surface="local-a",
                                     checked="2026-01-02", valid_through="2026-01-02",
                                     reference="example-check", terms_reference="example-terms",
                                     free_units=10, unit="request", incremental_spend_usd=0,
                                     gap_review=None)
        graph[key] = dict(kind="source", url=url, authority="issuer", lineage=key)
        for language in pack["languages"]:
            visit = key + "-" + language
            ledger["observations"].append(dict(
                instance=key, language=language, observed="2026-01-02", provider="native",
                status="inspected", pages=1, filters=[], gap=None, cursor=None,
                reference=visit, years="2020-2026" if source["family"] in {"archive", "grant"} else None,
                delegation_reference=None, access_reference=key))
            graph[visit] = dict(kind="observation", source=key, resolved=url, published=None,
                                captured=None, retrieved="2026-01-02", first_seen="2026-01-02",
                                language=language, depth="full", fidelity="original")
            passage = "Agriculture studies crop imagery. Its Tree Lab maps forests. Art teaches ceramics."
            graph["p-" + visit] = dict(kind="evidence", observation=visit, passage=passage,
                                        subjects=["uni", "farm", "arts", "hidden"], locator="Units")
            reconciled[visit] = ["p-" + visit]
        if source["family"] == "cris":
            portals[key] = dict(platform="Example CRIS", discovery=["p-units-en"],
                                contents=["p-" + key + "-en"])
    data = dict(schema="aois-research/1", records=graph)
    review = m.prepare(data, ledger)
    review.update(portals=portals, reconciled=reconciled,
                  boundary=dict(decision="confirmed", reason="All campuses", evidence=["p-units-en"]))
    for key, screen in review["units"].items():
        screen.update(placement=["p-units-en"], themes=["ceramics" if key == "arts" else "imagery"],
                      rationale="Kiln work" if key == "arts" else "Satellite image applications",
                      decision="outside" if key == "arts" else "relevant", evidence=["p-units-en"],
                      traversal=[] if key == "arts" else ["p-groups-en"])
    return data, ledger, review


class MapTests(unittest.TestCase):
    def setUp(self):
        self.data, self.ledger, self.review = fixture()
        self.graph = self.data["records"]

    def audit(self):
        return m.audit(self.data, self.ledger, self.review)

    def pin(self):
        self.review.update({k: v for k, v in m.prepare(self.data, self.ledger).items()
                            if k.endswith("_sha256")})

    def test_denominators_and_unexpected_themes(self):
        result = self.audit()
        self.assertEqual(result["coverage"], "coverage-complete")
        self.assertEqual(result["gaps"], [])
        self.assertEqual(result["counts"]["mapped"], 3)
        self.assertEqual(result["counts"]["top_screened"], 2)
        self.assertEqual(result["counts"]["inspected"], 2)
        self.assertEqual(result["units"]["hidden"]["parent"], "farm")
        self.assertEqual(result["units"]["arts"]["decision"], "outside")
        self.assertEqual(set(result["detected"]), set(self.review["portals"]))

    def test_disputed_map_claims_reopen_exclusions(self):
        for subject in ("arts", "uni"):
            with self.subTest(subject=subject):
                self.graph["contradiction"] = dict(
                    kind="claim", predicate="fact", subject=subject, value="Art includes no lab",
                    route=None, effective=None, verified=None, timezone=None, confidence="low",
                    status="disputed", supports=["p-units-en"], refutes=["p-groups-en"])
                self.pin()
                report = self.audit()
                self.assertEqual(report["coverage"], "partial")
                self.assertEqual(report["units"]["arts"]["decision"], "uncertain")
                self.assertEqual(report["boundary_confirmed"], subject != "uni")
                gap = next(r for r in report["gaps"] if r["reason"] == "disputed_fact")
                self.assertEqual(gap["claim"], "contradiction")
                self.assertEqual(gap["refutes"], ["p-groups-en"])

    def test_passage_authority_aliases_preserve_path_and_query_case(self):
        for addr, distinct in (("EXAMPLE.ORG/units", False), ("example.org:443/units", False),
                               ("EXAMPLE.ORG:443/units", False), ("example.org/Units", True),
                               ("example.org/units?unit=LAB", True), ("example.org:8443/units", True)):
            with self.subTest(addr=addr):
                for key, suffix in (("units", "example.org/units"), ("groups", addr)):
                    if "?" in addr and key == "units":
                        suffix += "?unit=lab"
                    url = "https://" + suffix
                    self.graph[key]["url"] = url
                    self.ledger["instances"][key]["url"] = url
                    for row in self.graph.values():
                        if row["kind"] == "observation" and row["source"] == key:
                            row["resolved"] = url
                self.pin()
                result = self.audit()
                self.assertEqual(result["units"]["farm"]["inspected"], distinct)
                self.assertEqual(result["units"]["hidden"]["inspected"], distinct)
                self.assertEqual(result["coverage"], "coverage-complete" if distinct else "partial")

    def test_copied_passage_does_not_count_as_traversal(self):
        original = self.graph["p-units-en"]
        self.review["reconciled"]["units-en"].append("copy")
        for key in ("farm", "hidden"):
            self.review["units"][key]["traversal"] = ["copy"]
        for change in ({}, {"locator": "Alternate label"}, {"passage": "Another translation"},
                       {"observation": "units-nb"}):
            with self.subTest(change=change):
                self.graph["copy"] = dict(original, **change)
                if "observation" in change:
                    self.review["reconciled"]["units-en"].remove("copy")
                    self.review["reconciled"]["units-nb"].append("copy")
                self.pin()
                report = self.audit()
                self.assertEqual(report["coverage"], "partial")
                self.assertEqual(report["counts"]["inspected"], 0)

    def test_history_cycles_do_not_certify_the_map(self):
        for first, second in (("merged_into", "merged_into"), ("renamed_to", "renamed_to"),
                              ("renamed_to", "merged_into"), ("joint", "joint")):
            with self.subTest(first=first, second=second):
                self.review["links"] = [
                    dict(origin=left, target=right, relation=relation, effective="2024-06-05",
                         status="confirmed", evidence=["p-units-en"])
                    for left, right, relation in (("farm", "hidden", first), ("hidden", "farm", second))]
                report = self.audit()
                if first == "joint":
                    self.assertEqual(report["coverage"], "coverage-complete")
                else:
                    self.assertEqual(report["coverage"], "partial")
                    self.assertIn("succession_cycle", {r["reason"] for r in report["gaps"]})

    def test_missing_evidence_and_unconfirmed_boundary_cannot_prune(self):
        for field in ("themes", "placement", "evidence", "rationale"):
            with self.subTest(field=field):
                screen = self.review["units"]["arts"]
                old = screen[field]
                screen[field] = None if field == "rationale" else []
                report = self.audit()
                self.assertEqual(report["units"]["arts"]["decision"], "uncertain")
                self.assertEqual(report["coverage"], "partial")
                screen[field] = old
        self.review["boundary"]["decision"] = "uncertain"
        self.assertFalse(self.audit()["boundary_confirmed"])
        self.assertEqual(self.audit()["units"]["arts"]["decision"], "uncertain")

    def test_relationships_are_non_destructive_and_reopen_frontier(self):
        for relation in sorted(m.RELATIONS):
            self.review["links"] = [dict(origin="arts", target="hidden", relation=relation,
                                         effective="2024-06-05", status="uncertain",
                                         evidence=["p-units-en"])]
            result = self.audit()
            self.assertEqual(result["units"]["arts"]["decision"], "uncertain")
            self.assertEqual(result["coverage"], "partial")
            self.assertEqual(len(result["units"]), 3)
        self.review["links"][0]["target"] = "missing"
        with self.assertRaises(ValueError):
            self.audit()

    def test_failures_stay_in_counts_and_checked_does_not_override_cursor(self):
        check = next(r for r in self.ledger["observations"] if r["reference"] == "groups-en")
        check.update(status="partial", cursor="page2", gap="Stop at limit")
        self.pin()
        result = self.audit()
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["counts"]["inspected"], 0)
        self.assertEqual(result["counts"]["successful"], result["counts"]["source_language"] - 1)
        self.assertTrue(any(g.get("cursor") == "page2" for g in result["gaps"]))
        self.assertIn("source coverage remains incomplete", result["qualification"])

    def test_silent_limits_and_extra_leads(self):
        for mode in ("years", "lead", "repeat", "attempt"):
            with self.subTest(mode=mode):
                data, ledger, review = fixture()
                obs = next(r for r in ledger["observations"] if r["reference"] == "units-en")
                if mode == "years":
                    obs["years"] = "2026 only"
                elif mode == "lead":
                    data["records"]["other"] = dict(data["records"]["p-units-en"], subjects=["hidden"])
                elif mode == "repeat":
                    review["units"]["hidden"]["traversal"] = ["p-units-en"]
                else:
                    ledger["observations"].append(dict(obs, status="blocked", gap="Denied", pages=0))
                    obs.update(status="partial", gap="Next", cursor="page2")
                review.update(graph_sha256=m.vocabulary.digest(data), ledger_sha256=m.vocabulary.digest(ledger))
                self.assertEqual(m.audit(data, ledger, review)["coverage"], "partial")

    def test_uncertain_branches_and_manual_gaps_stay_visible(self):
        self.review["units"]["hidden"]["decision"] = "uncertain"
        self.review["gaps"] = [dict(unit="hidden", reason="Local-language alias", next="Verify alias")]
        report = self.audit()
        self.assertEqual(report["coverage"], "partial")
        self.assertTrue(report["units"]["hidden"]["inspected"])
        self.assertIn("Verify alias", [r.get("next") for r in report["gaps"]])
        self.review["gaps"].clear()
        del self.graph["check-hidden"]
        self.pin()
        self.assertEqual(self.audit()["coverage"], "partial")

    def test_terminal_failure_and_unfinished_branch(self):
        attempt = self.ledger["observations"][-1]
        del self.review["reconciled"][attempt["reference"]]
        attempt.update(status="blocked", gap="Denied", pages=0)
        self.pin()
        result = self.audit()
        self.assertEqual(result["coverage"], "coverage-complete with unresolved gaps")
        self.graph["check-hidden"].update(status="partial", gap="Local page", cursor="p3")
        self.pin()
        self.assertEqual(self.audit()["coverage"], "partial")

    def test_cross_revision_scope_and_evidence_rejected(self):
        for key in ("run", "graph_sha256", "ledger_sha256"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.audit(self.data, self.ledger, dict(self.review, **{key: "wrong"}))
        for mutate in (
                lambda d, l, r: l.update(scope="different"),
                lambda d, l, r: l["observations"][0].update(language="nb"),
                lambda d, l, r: l["instances"]["units"].update(url="https://else.example.org/"),
                lambda d, l, r: r["units"].pop("hidden"),
                lambda d, l, r: r["reconciled"].update({"units-en": ["p-groups-en"]}),
                lambda d, l, r: d["records"]["p-units-en"].update(subjects=["uni"]),
                lambda d, l, r: d["records"].update(duplicate=d["records"]["check-hidden"])):
            d, l, r = deepcopy((self.data, self.ledger, self.review))
            mutate(d, l, r)
            r.update(graph_sha256=m.vocabulary.digest(d), ledger_sha256=m.vocabulary.digest(l))
            with self.subTest(change=mutate), self.assertRaises(ValueError):
                m.audit(d, l, r)

    def test_off_authority_or_filtered_structure_cannot_close_map(self):
        for mode in ("redirect_authority", "filtered_scope"):
            with self.subTest(mode=mode):
                data, ledger, review = fixture()
                if mode == "redirect_authority":
                    data["records"]["units-en"]["resolved"] = "https://unrelated.invalid/"
                else:
                    obs = next(r for r in ledger["observations"] if r["reference"] == "units-en")
                    obs["filters"] = ["2026 only"]
                review.update(graph_sha256=m.vocabulary.digest(data),
                              ledger_sha256=m.vocabulary.digest(ledger))
                report = m.audit(data, ledger, review)
                self.assertEqual(report["coverage"], "partial")
                self.assertEqual(report["units"]["arts"]["decision"], "uncertain")
                self.assertTrue(any(mode in g.get("issues", []) for g in report["gaps"]))

    def test_missing_corroboration_portals_and_queue(self):
        self.review["portals"].clear()
        self.graph["run1"]["queue"] = ["Continue local-language index"]
        self.graph["units-en"]["depth"] = "snippet"
        self.pin()
        result = self.audit()
        self.assertEqual(result["detected"], [])
        self.assertFalse(result["boundary_confirmed"])
        self.assertEqual(result["counts"]["screened"], 0)
        self.assertIn("queued", {r["reason"] for r in result["gaps"]})


class PackageMapTests(test_plugin.PluginFixture):
    cli = test_plugin.PluginTests.cli

    def test_packaged_map(self):
        self.build()
        data, ledger, review = fixture()
        home = self.root / "isolated"
        home.mkdir(mode=0o700)
        for name, value in (("data", data), ("ledger", ledger), ("review", review)):
            aois.create(home / name, json.dumps(value))
        args = ["--json", "map", "--offline", home / "data", home / "ledger"]
        starter = home / "starter.json"
        report = home / "report.json"
        self.cli(*args, starter)
        self.assertEqual(aois.load(starter), m.prepare(data, ledger))
        result = json.loads(self.cli(*args, report, "--review", home / "review"))
        self.assertTrue(result["ok"])
        self.assertEqual(aois.load(report), m.audit(data, ledger, review))
        self.assertNotIn("Example University", json.dumps(result))
        self.cli(*args, report, denied=True)
