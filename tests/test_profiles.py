from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid
from zipfile import ZipFile

from scripts import aois, profiles as p, profile_review, storage as st, vocabulary


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = st.Store(self.root / "profiles")
        self.key = uuid.uuid4().hex
        self.summary = self.root / "background.txt"
        self.summary.write_text("Musicology degree, 2022\nFrench — self-assessed\n", encoding="utf-8")
        self.rev = p.intake(self.store, self.key, "new", [self.summary], [])
        self.fact = dict(kind="education", value="Musicology degree", dates="2022", status=None,
                         basis="self_reported", terms=["musicology"],
                         evidence=[dict(document="d1", number=1, quote="Musicology degree")])
        self.template = p.project(self.doc(), self.rev, "template")
        self.content = self.template["content"]
        self.content.update(facts={"degree": self.fact}, interests=[
            dict(term="acoustics", language="en", source="Future interest")], gaps=["Grade unknown"])

    def doc(self, rev=None):
        return p.read(self.store, self.key, rev or self.store.head(self.key))

    def submit(self):
        return p.propose(self.store, self.key, self.rev, self.template)

    def test_decisions_and_seeds(self):
        proposed = self.submit()
        self.assertEqual(p.approved(self.doc()), {})
        request = p.project(self.doc(), proposed, "seeds")
        self.assertEqual([s["origin"] for s in request["seeds"]], ["interest"])
        rev = p.decide(self.store, self.key, proposed, ["degree"], [])
        out = p.project(self.doc(), rev, "approved")
        self.assertEqual(out["facts"]["degree"]["basis"], "self_reported")
        self.assertNotIn("passages", json.dumps(out))
        request = p.project(self.doc(), rev, "seeds")
        self.assertEqual([s["origin"] for s in request["seeds"]], ["interest", "background"])
        self.assertEqual(vocabulary.expand(vocabulary.technical(), request)["executed"], 0)
        p.decide(self.store, self.key, rev, [], ["degree"])
        self.assertFalse(p.approved(self.doc()))
        self.assertIn("degree", p.approved(self.doc(rev)))

    def test_academic_directions_independent_of_headline_and_role(self):
        self.content["interests"] = [
            dict(term=t, language="en", source="Academic interests")
            for t in ("remote sensing", "computer vision", "AI agents")]
        self.content["facts"].update({
            "caption": dict(self.fact, kind="identity", value="Studio Manager", terms=["Studio Manager"]),
            "studio-lead": dict(self.fact, kind="role", value="Manager at Example Studio", terms=["acoustics"]),
        })
        proposal = self.submit()
        before = p.project(self.doc(), proposal, "seeds")
        self.assertTrue(before["include_all"])
        self.assertEqual(len(before["seeds"]), 3)
        rev = p.decide(self.store, self.key, proposal, ["caption", "studio-lead"], [])
        request = p.project(self.doc(), rev, "seeds")
        self.assertEqual([s["term"] for s in request["seeds"]],
                         ["remote sensing", "computer vision", "AI agents", "acoustics"])
        pack = vocabulary.technical()
        for seeds in (before, request):
            expansion = vocabulary.expand(pack, seeds)
            self.assertEqual(expansion["executed"], 0)
            phrases = {q["text"] for q in expansion["queries"]}
            self.assertTrue({"remote sensing", "remote sensing engineering", "Earth observation",
                             "satellite image processing", "geoinformatics", "geospatial computer vision",
                             "computer vision", "AI agents", "photogrammetry", "large language models",
                             "synthetic aperture radar", "laser scanning", "fjernmåling"} <= phrases)
            self.assertFalse(any(forbidden in phrase for phrase in phrases
                                 for forbidden in ("Studio Manager", "studio-lead", "Example Studio")))
            for concept in ("eo", "vision", "agents"):
                self.assertTrue(any(v["relation"] == "seed" for v in expansion["paths"][concept]))

    def test_record_id_is_in_evidence_only(self):
        self.content["interests"] = [dict(term="A & B", language="en", source="<Research>")]
        self.content["facts"]["internal-role"] = dict(self.fact, kind="role", value="Workshop coordinator")
        html = profile_review.render(self.doc(self.submit()), self.store.head(self.key))
        self.assertIn("Academic search directions", html)
        self.assertIn("&lt;Research&gt;", html)
        self.assertIn("A &amp; B", html)
        role = html.split('<p class="role">')[1].split("</article>")[0]
        self.assertTrue(role.startswith("Workshop coordinator"))
        self.assertNotIn("internal-role", role.split("<details>")[0])
        self.assertIn("Internal record ID <code>internal-role</code>", role.split("<details>")[1])

    def preferences(self):
        prefs = dict(as_of="2026-01-02", regions={"Example": ["Northland", "Southland"]},
                     funding="any_support", start_window=None, routes=[],
                     language_scores="none_reported", coauthored=[])
        self.content["preferences"] = prefs
        return prefs

    def test_scope_and_private_declarations(self):
        prefs = self.preferences()
        self.content["facts"]["work"] = dict(self.fact, kind="publication",
                                             status="conference_abstract", value="Musicology")
        prefs["coauthored"] = ["work"]
        rev = self.submit()
        doc = self.doc()
        scope = p.project(doc, rev, "scope")
        self.assertEqual(scope["unit"], "one_university")
        self.assertFalse(scope["live_authorized"])
        self.assertTrue(scope["field_request"]["include_all"])
        self.assertEqual(scope["preferences"]["regions"], prefs["regions"])
        self.assertIsNone(scope["preferences"]["start_window"])
        self.assertNotIn("coauthored", scope["preferences"])
        self.assertNotIn("language_scores", scope["preferences"])
        self.assertNotIn("Northland", json.dumps(p.project(doc, rev, "seeds")))
        self.assertEqual(len(scope["route_terms_en"]), 8)
        for key, phrase in (("visiting", "paid internship"), ("masters", "funded MSc"),
                            ("doctoral", "doctoral studentship"), ("career", "university jobs"),
                            ("research", "research associate"), ("funding", "stipend")):
            self.assertIn(phrase, scope["route_terms_en"][key])
        html = profile_review.render(doc, rev)
        self.assertIn("Target countries · 2", html)
        self.assertIn("Coauthorship confirmed by applicant", html)
        self.assertIn("No language exam scores reported", html)
        self.assertFalse(p.approved(doc))

    def test_invalid_preferences(self):
        prefs = self.preferences()
        for bad in (dict(regions={"one": ["Example"], "two": ["EXAMPLE"]}),
                    dict(routes=["unspecified"]), dict(funding="inferred"),
                    dict(as_of="2026-02-31"), dict(language_scores=0), dict(coauthored=["degree"])):
            with self.subTest(bad=bad), patch.dict(prefs, bad), self.assertRaises(ValueError):
                self.submit()
        self.assertEqual(self.store.head(self.key), self.rev)

    def test_legacy_and_limited_scope(self):
        with self.assertRaises(ValueError):
            p.project(self.doc(), self.rev, "scope")
        self.preferences().update(routes=["research"], regions={"Test": ["<Region>"]})
        rev = self.submit()
        self.assertEqual(list(p.project(self.doc(), rev, "scope")["route_terms_en"]), ["research"])
        self.assertIn("&lt;Region&gt;", profile_review.render(self.doc(), rev))

    def test_replacement_and_stale(self):
        proposal = self.submit()
        rev = p.decide(self.store, self.key, proposal, ["degree"], [])
        with self.assertRaises(ValueError):
            p.decide(self.store, self.key, proposal, [], ["degree"])
        replacement = p.project(self.doc(), rev, "template")
        replacement["content"]["facts"]["degree"]["value"] = "Degree"
        new = p.propose(self.store, self.key, rev, replacement)
        self.assertFalse(p.approved(self.doc()))
        p.intake(self.store, self.key, new, [], [])
        self.assertEqual(self.doc()["content"]["facts"], {})
        self.assertFalse(self.doc()["sources"])
        self.assertEqual(self.doc(rev)["content"]["facts"]["degree"]["value"], "Musicology degree")

    def test_other_owner_and_old_template(self):
        for field in ("profile", "revision"):
            bad = dict(self.template, **{field: "different"})
            with self.assertRaises(ValueError):
                p.propose(self.store, self.key, self.rev, bad)
        with self.assertRaises(ValueError):
            p.validate(self.doc(), uuid.uuid4().hex)
        self.assertEqual(self.store.head(self.key), self.rev)

    def test_no_invented_citation(self):
        for option in (dict(quote="PhD"), dict(number=True), dict(number=0),
                       dict(number=2), dict(document="d2")):
            bad = deepcopy(self.template)
            bad["content"]["facts"]["degree"]["evidence"][0].update(option)
            with self.assertRaises((ValueError, KeyError)):
                p.propose(self.store, self.key, self.rev, bad)
        self.fact["basis"] = "corroborated"
        with self.assertRaises(ValueError):
            self.submit()
        self.assertEqual(self.store.head(self.key), self.rev)

    def test_independent_source_and_decision_are_separate(self):
        proof = self.root / "transcript.txt"
        proof.write_text("Musicology degree conferred")
        self.rev = p.intake(self.store, self.key, self.rev, [self.summary], [proof])
        self.template["revision"] = self.rev
        self.fact["evidence"].append(dict(document="d2", number=1, quote="degree conferred"))
        self.fact["basis"] = "corroborated"
        self.submit()
        self.assertFalse(p.approved(self.doc()))

    def test_status_and_approval_validation(self):
        for kind, status in (("language", "fluent"), ("publication", "peer_review"),
                             ("interest", None), ("project", "submitted")):
            with self.assertRaises(ValueError):
                p.validate_fact(dict(self.fact, kind=kind, status=status), self.doc()["sources"])
        rev = self.submit()
        for yes, no in [([], []), (["degree"], ["degree"]), (["unknown"], [])]:
            with self.assertRaises(ValueError):
                p.decide(self.store, self.key, rev, yes, no)
        self.assertEqual(self.store.head(self.key), rev)

    def test_table_and_pdf(self):
        source = self.root / "sample.docx"
        with ZipFile(source, "w") as archive:
            archive.writestr("word/document.xml", """
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p><w:r><w:t>Field</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p>
<w:hyperlink><w:r><w:t>Musicology</w:t></w:r></w:hyperlink>
</w:p></w:tc></w:tr></w:tbl></w:body></w:document>""")
        pdf = self.root / "sample.pdf"
        pdf.write_bytes(b"synthetic pdf input")
        with patch.object(p.subprocess, "run") as parser:
            parser.return_value.stdout = b"Field\fMusicology\f"
            p.intake(self.store, self.key, self.rev, [pdf, source], [])
        a, b = self.doc()["sources"].values()
        self.assertEqual(a["passages"], b["passages"])
        self.assertEqual((a["unit"], b["unit"]), ("page", "paragraph"))
        self.assertNotEqual(a["sha256"], b["sha256"])
        self.assertEqual(pdf.read_bytes(), b"synthetic pdf input")

    def test_html_safe(self):
        self.content["gaps"].append("<script>bad()</script>")
        self.fact["value"] = '<img src="https://invalid.example">'
        rev = self.submit()
        html = profile_review.render(self.doc(), rev)
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)
        self.assertIn("default-src 'none'", html)
        self.assertIn("1 pending", html)
        self.assertIn("line 1", html)

    def test_cli_and_privacy(self):
        out = self.root / "view.html"
        def run(*cmd):
            with patch("sys.argv", ["aois", "profile", "--root", str(self.store.root), *map(str, cmd)]):
                with redirect_stdout(StringIO()) as log:
                    code = aois.main()
                self.assertNotIn("Musicology", log.getvalue())
                return code
        args = ("export", self.key, "review", out, "--expected", self.rev)
        self.assertIsNone(run(*args))
        self.assertTrue(out.exists())
        self.assertEqual(run(*args), 1)
        self.assertEqual(run("intake", "--source", aois.ROOT / "README.md"), 1)
        self.assertEqual(run("export", self.key, "approved", aois.ROOT / "bad.json",
                             "--expected", self.rev), 1)

    def test_no_pdf_reader_or_no_text(self):
        pdf = self.root / "sample.pdf"
        pdf.write_bytes(b"synthetic pdf input")
        with patch.object(p.subprocess, "run") as parser:
            parser.return_value.stdout = b"\f"
            with self.assertRaises(ValueError):
                p.intake(self.store, self.key, self.rev, [pdf], [])
            parser.side_effect = FileNotFoundError(2, "missing", "pdftotext")
            with self.assertRaises(FileNotFoundError):
                p.intake(self.store, self.key, self.rev, [pdf], [])
        self.assertEqual(self.store.head(self.key), self.rev)

    def test_interruption_and_corruption(self):
        with patch.object(st, "publish", side_effect=OSError):
            with self.assertRaises(OSError):
                self.submit()
        self.assertEqual(self.store.head(self.key), self.rev)
        path = self.store.folder(self.key) / (self.rev + ".json")
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            self.doc()
