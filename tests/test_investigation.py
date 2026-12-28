"""Synthetic I16 runs. No source requests or applicant documents."""
import csv
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import aois, investigation, operations, planner, profiles, storage, vocabulary
import test_plugin
import test_research_audit


class Rehearsal:
    def setup_case(self, home, source, *, personal=False):
        self.home = home
        self.workspace = home / "demo"
        self.key = "2" * 32
        owner = self.call("onboard", "create", self.workspace, "--no-cv")
        revision = owner["revision"]
        profile = owner["profile"]
        if personal:
            store = storage.Store(self.workspace / "profiles")
            doc = profiles.read(store, profile, revision)
            request = profiles.project(doc, revision, "template")
            request["content"]["preferences"] = dict(as_of="2026-02-01", regions={}, funding=None,
                start_window=None, routes=[], language_scores=None, coauthored=[])
            request["content"]["interests"] = [dict(term="satellite", language="en", source="Fiction")]
            revision = profiles.propose(store, profile, revision, request)
            scope = profiles.project(profiles.read(store, profile, revision), revision, "scope")
        else:
            scope = json.loads((aois.ROOT / "tests/fixtures/interests-example.json").read_bytes())
            scope["seeds"] = [s for s in scope["seeds"] if s["origin"] != "background"]
        self.identity = [self.workspace, owner["workspace"], profile, revision]
        self.name = home / "name.txt"
        aois.create(self.name, "Example University")
        row = self.call("case", "create", *self.identity, self.key, "--name-file", self.name)
        self.file = home / "case.json"
        self.call("case", "resume", *self.identity, self.key, row["revision"], 0, self.file)
        pins = aois.load(self.file)["pins"]
        data, ledger, mapping, routes = test_research_audit.inputs()
        records = data["records"]
        records["run1"].update(institution=self.key, profile=profile, profile_version=revision,
                               queue=["Retain the next page"])
        records[self.key] = records.pop("uni")
        records["lead"]["name"] = "=1+2</script><img>"
        records["peer"]["name"] = records["lead"]["name"]
        records["box"]["passage"] = "  @fiction </script><script>alert(1)</script>"
        for item in records.values():
            if item.get("institution") == "uni":
                item["institution"] = self.key
            if "subjects" in item:
                item["subjects"] = [self.key if key == "uni" else key for key in item["subjects"]]
        mapping.update(institution=self.key)
        routes.update(institution=self.key)
        data, ledger, mapping, people, routes = test_research_audit.freeze(data, ledger, mapping, routes)
        plan = planner.start("Example University", scope, 0)
        self.bundle = dict(schema="aois-investigation-input/1", pins=pins, source_sha=source, graph=data,
                           ledger=ledger, mapping=mapping, people=people, routes=routes, plan=plan)
        self.path = home / "bundle.json"
        aois.create(self.path, storage.encode(self.bundle))
        self.pin = storage.digest(self.path.read_bytes())
        self.case = self.workspace / "storage" / self.key
        self.folder = self.case / "investigations" / self.pin

    def args(self, budget, revision="new", *args):
        return list(map(str, ["investigate", "--offline", self.workspace, self.path,
                              "--sha256", self.pin, "--expected", revision, "--budget", budget, *args]))

    def reports(self):
        view = aois.load(self.folder / "report.json")
        html = (self.folder / "report.html").read_text()
        with (self.folder / "report.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(view["rows"]), len(rows))
        self.assertIn(view["revision"], html)
        self.assertEqual({row["revision"] for row in rows}, {view["revision"]})
        self.assertEqual({r["id"] for r in rows if r["section"] == "Researchers"}, {"lead", "peer"})
        self.assertEqual({r["id"] for r in rows if "calls" in r["section"].lower()}, {"job"})
        self.assertIn("prior", view["audit"]["history_signals"])
        self.assertTrue(view["audit"]["gaps"]["names"])
        self.assertTrue(any(row["section"] == "Gaps" for row in rows))
        self.assertNotIn("</script><img>", html)
        self.assertNotIn("<script>alert", html)
        self.assertIn("#cite-box", html)
        self.assertTrue(next(r for r in rows if r["id"] == "lead")["label"].startswith("'="))
        self.assertTrue(next(r for r in rows if r["id"] == "box")["label"].startswith("' "))
        self.assertEqual(view["audit"]["coverage"], "partial")
        self.assertEqual(view["audit"]["requests"], 0)
        for suffix in ("json", "html", "csv"):
            self.assertEqual((self.folder / ("report." + suffix)).stat().st_mode & 0o777, 0o600)
        return view


@unittest.skipUnless(os.name == "posix", "Local POSIX only")
class Investigation(Rehearsal, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.setup_case(Path(tmp.name).resolve(), operations.resources(None)["source_sha"])

    def call(self, *args, denied=False):
        answer = aois.operate(list(map(str, args)))
        self.assertEqual(answer["ok"], not denied, answer)
        self.assertNotIn("Example University", json.dumps(answer))
        self.assertNotIn(str(self.home), json.dumps(answer))
        return answer["result"]

    def test_budget_restore_and_idempotence(self):
        result = self.call(*self.args(0))
        self.assertEqual(result["used"], 0)
        for budget in range(1, 7):
            result = self.call(*self.args(budget, result["revision"]))
            self.assertEqual(result["used"], budget)
            self.assertEqual(result["interrupted"], budget != 6)
            self.assertEqual(result["pending"], list(investigation.STAGES[budget:]))
            checkpoint = aois.load(self.folder / (result["revision"] + ".json"))
            self.assertEqual(checkpoint["queue"], ["Retain the next page"])
            self.assertTrue(checkpoint["results"]["plan"]["exhausted"])
            if budget < 6:
                self.assertFalse((self.folder / "report.json").exists())
        self.reports()
        self.assertEqual(self.call(*self.args(6, result["revision"])), result)
        self.assertEqual(self.call(*self.args(0, "new", "--inspect")), result)
        self.call(*self.args(6), denied=True)
        self.call(*self.args(5, result["revision"]), denied=True)
        (self.folder / "report.csv").write_text("modified")
        self.call(*self.args(6, result["revision"]), denied=True)

    def test_private_paths_and_wrong_approvals(self):
        self.path.chmod(0o644)
        self.call(*self.args(6), denied=True)
        self.path.chmod(0o600)
        alias = self.home / "alias"
        alias.symlink_to(self.path)
        args = self.args(6)
        args[3] = str(alias)
        self.call(*args, denied=True)
        self.call(*self.args(7), denied=True)
        self.call(*self.args(-1), denied=True)
        for key in ("profile", "profile_revision", "institution", "revision", "run", "workspace",
                    "store_profile", "epoch"):
            altered = dict(self.bundle, pins=dict(self.bundle["pins"], **{key: 1 if key == "epoch" else "0" * 32}))
            self.replace_bundle(altered)
            self.call(*self.args(6), denied=True)
        self.assertFalse((self.case / "investigations").exists())

    def replace_bundle(self, bundle):
        self.path.write_text(storage.encode(bundle))
        self.pin = storage.digest(self.path.read_bytes())

    def test_wrong_version_and_planner(self):
        self.replace_bundle(dict(self.bundle, source_sha="a" * 40))
        self.call(*self.args(6), denied=True)
        self.bundle["plan"]["progress"]["used"] = 4
        self.replace_bundle(self.bundle)
        self.call(*self.args(6), denied=True)
        self.bundle["plan"]["progress"]["used"] = 0
        self.bundle["plan"]["inputs"]["institution"] = "Another University"
        self.replace_bundle(self.bundle)
        self.call(*self.args(6), denied=True)

    def test_case_change_and_interrupted_publication(self):
        old = self.call(*self.args(2))
        with patch.object(storage, "publish", side_effect=OSError):
            self.call(*self.args(3, old["revision"]), denied=True)
        self.assertEqual(self.call(*self.args(0, old["revision"], "--inspect")), old)
        latest = self.call(*self.args(3, old["revision"]))
        self.call(*self.args(4, old["revision"]), denied=True)
        self.call("case", "save", *self.identity, self.key, self.bundle["pins"]["revision"], 0, self.file)
        self.call(*self.args(6, latest["revision"]), denied=True)

    def test_lost_response_and_export_retry(self):
        old = self.call(*self.args(4))
        publish = storage.publish

        def lost(*args):
            publish(*args)
            raise OSError

        with patch.object(storage, "publish", lost):
            self.call(*self.args(5, old["revision"]), denied=True)
        recovered = self.call(*self.args(0, old["revision"], "--inspect"))
        self.assertEqual(recovered["pending"], ["export"])
        self.call(*self.args(6, old["revision"]), denied=True)
        with patch.object(storage, "publish", side_effect=OSError):
            self.call(*self.args(6, recovered["revision"]), denied=True)
        report = self.folder / "report.json"
        before = report.stat().st_ino
        result = self.call(*self.args(6, recovered["revision"]))
        self.assertEqual(report.stat().st_ino, before)
        self.assertEqual(self.call(*self.args(0, result["revision"], "--inspect")), result)
        (self.folder / "manifest.json").unlink()
        self.call(*self.args(6), denied=True)

    def test_frozen_writer_changed_profile_or_resources(self):
        head = self.call(*self.args(1))
        pins = self.bundle["pins"]
        transfer = dict(owner="3" * 32, chain=["0" * 64], files=[], metadata={})
        storage.publish(self.case, pins["revision"], transfer)
        self.call(*self.args(6, head["revision"]), denied=True)
        storage.publish(self.case, pins["revision"])
        resources = operations.resources(None)
        resources["versions"]["country"] = "modified"
        with patch.object(operations, "resources", return_value=resources):
            self.call(*self.args(6, head["revision"]), denied=True)
        store = storage.Store(self.workspace / "profiles")
        doc = profiles.read(store, pins["profile"], pins["profile_revision"])
        template = profiles.project(doc, pins["profile_revision"], "template")
        template["content"]["interests"] = [dict(term="changed", language="en", source="Fixture")]
        profiles.propose(store, pins["profile"], pins["profile_revision"], template)
        self.call(*self.args(6, head["revision"]), denied=True)

    def test_symlink_output_and_untrusted_collision(self):
        current = self.call(*self.args(5))
        protected = self.home / "existing"
        aois.create(protected, "unchanged")
        alias = self.folder / "report.json"
        alias.symlink_to(protected)
        self.call(*self.args(6, current["revision"]), denied=True)
        self.assertEqual(protected.read_text(), "unchanged")
        alias.unlink()
        aois.create(alias, "orphan")
        self.call(*self.args(6, current["revision"]), denied=True)
        self.assertEqual(alias.read_text(), "orphan")
        self.assertEqual(self.call(*self.args(0, current["revision"], "--inspect")), current)

    def test_tampering_and_authority(self):
        with storage.writer(self.case):
            self.call(*self.args(1), denied=True)
        first = self.call(*self.args(1))
        second = self.call(*self.args(2, first["revision"]))
        (self.folder / (first["revision"] + ".json")).write_text("{}")
        self.call(*self.args(6, second["revision"]), denied=True)
        self.assertFalse((self.folder / "report.json").exists())


class Packaged(Rehearsal, test_plugin.PluginFixture):
    cli = test_plugin.PluginTests.cli

    def call(self, *args):
        return json.loads(self.cli("--json", *map(str, args)))["result"]

    def test_no_cv_scope_in_two_processes(self):
        self.build()
        home = self.root / "private"
        home.mkdir(mode=0o700)
        self.setup_case(home, self.sha, personal=True)
        checkpoint = self.call(*self.args(3))
        self.assertEqual(checkpoint["pending"][0], "opportunities")
        result = self.call(*self.args(6, checkpoint["revision"]))
        self.assertFalse(result["interrupted"])
        self.reports()
