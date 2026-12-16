import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
import uuid

from scripts import aois, handoff, storage, vocabulary as v


class VocabularyTests(unittest.TestCase):
    def setUp(self):
        self.pack = v.technical()
        self.req = json.loads((aois.ROOT / "tests/fixtures/interests-example.json").read_bytes())

    def focus(self, term):
        self.req["include_all"] = False
        self.req["seeds"] = [dict(self.req["seeds"][0], term=term)]
        return v.expand(self.pack, self.req)

    def test_inventory(self):
        out = v.expand(self.pack, self.req)
        self.assertEqual(out, v.expand(self.pack, self.req))
        self.assertEqual(set(out["paths"]), set(self.pack["concepts"]))
        self.assertEqual(out["executed"], 0)
        self.assertFalse(out["frontier"])
        phrases = {row["text"] for row in out["queries"]}
        for term in ("machine learning", "deep learning", "computer vision", "image analysis",
                     "large language models", "AI agents", "tool use", "AI evaluation",
                     "retrieval-augmented generation", "geospatial artificial intelligence",
                     "geoinformatics", "geographic information systems", "geomatics",
                     "geographic information science", "spatial data science", "remote sensing",
                     "Earth observation", "synthetic aperture radar", "SAR interferometry",
                     "hyperspectral imaging", "multispectral imaging", "thermal imaging",
                     "laser scanning", "point clouds", "photogrammetry", "structure from motion",
                     "3D geometry", "3D reconstruction", "geodesy", "global navigation satellite systems",
                     "surveying", "mapping", "robotics", "simultaneous localization and mapping",
                     "autonomy", "environmental modelling", "climate modelling", "hydrology",
                     "forestry", "agriculture", "smart cities", "urban analytics", "transport",
                     "mobility", "digital twins"):
            self.assertIn(term, phrases)
        self.assertEqual(len(out["queries"]), len({q["id"] for q in out["queries"]}))
        for key, c in self.pack["concepts"].items():
            for kind, lang, phrase in v.labels(c):
                if kind in ("acronyms", "tools"):
                    self.assertNotIn(phrase, phrases)
                    phrase += " " + c[kind][phrase]
                self.assertTrue(any(q["text"] == phrase and q["language"] == lang and any(
                    r.get("concept") == key and r["family"] == kind for r in q["reasons"])
                                    for q in out["queries"]), (key, phrase))

    def test_method_and_tool_context(self):
        for term, expected in (("Python", "Python scientific computing"),
                               ("PostGIS", "PostGIS spatial databases"),
                               ("OCR", "optical character recognition"),
                               ("MLOps", "machine learning operations"),
                               ("speech recognition", "automatic speech recognition"),
                               ("voice agents", "spoken dialogue agents"),
                               ("conversational AI", "dialogue systems")):
            out = self.focus(term)
            self.assertNotIn("unmapped", {i["issue"] for i in out["review"]})
            self.assertIn(expected, {q["text"] for q in out["queries"]})
            self.assertEqual(out["executed"], 0)

    def test_one_hop(self):
        out = self.focus("CV")
        paths = out["paths"]
        for key, rel in (("vision", "seed"), ("ai", "broader"), ("deep", "method"),
                         ("eo", "modality"), ("medical", "application"), ("imaging", "related")):
            self.assertIn(rel, {p["relation"] for p in paths[key]})
        self.assertTrue(out["frontier"])
        self.assertTrue(all(item["concept"] not in paths for item in out["frontier"]))
        self.assertTrue(any(q["text"] == "CV computer vision" for q in out["queries"]))
        self.assertIn("narrower", {p["relation"] for p in self.focus("AI")["paths"]["ml"]})
        self.assertIn("sfm", self.focus("structure‑from-motion")["paths"])
        self.assertIn("insar", self.focus("Earth observation")["paths"])
        self.assertIn("evaluation", self.focus("agents")["paths"])

    def test_local_languages(self):
        self.req["languages"].append("ja")
        out = self.focus("TÉLÉDÉTECTION")
        self.assertIn("eo", out["paths"])
        self.assertIn(dict(concept="eo", issue="missing_translation", language="ja"), out["review"])
        terms = {(q["language"], q["text"]) for q in out["queries"]}
        for lang in ("nb", "nn", "da"):
            self.assertIn((lang, "fjernmåling"), terms)
        self.assertIn(("fa", "سنجش از دور"), terms)
        self.assertIn("ai", self.focus("Kuenstliche Intelligenz")["paths"])
        self.assertIn("llm", self.focus("مدل‌های زبانی بزرگ")["paths"])

    def test_no_hidden_cutoff_or_lost_sources(self):
        self.req["include_all"] = False
        self.req["seeds"] = [dict(self.req["seeds"][i % 3], term="RA" if i < 501 else "A " * 99,
                                  source=f"source {i}") for i in range(502)]
        out = v.expand(self.pack, self.req)
        self.assertEqual(len(out["review"]), 502)
        self.assertTrue(all(q["status"] == "review" for q in out["queries"]))
        self.assertEqual(out["request"], self.req)
        counts = {(q["text"], q["language"]): len(q["reasons"]) for q in out["queries"]}
        self.assertEqual(counts, {("RA", "en"): 334, ("RA", "fr"): 167, ("A " * 99, "en"): 1})

    def test_other_discipline_and_ambiguous_label(self):
        c = dict(label="musicology", facet="discipline", aliases=[], acronyms={"MS": "music studies"},
                 locations=["arts"], phrases=[], translations={}, relations={})
        self.pack.update(id="other", source="Synthetic fixture", concepts={
            "music": c, "manuscripts": dict(c, label="manuscript studies", acronyms={"MS": "manuscript studies"})})
        out = self.focus("MS")
        self.assertEqual(set(out["paths"]), {"music", "manuscripts"})
        self.assertIn(dict(seed=0, issue="multiple_concepts"), out["review"])
        arts = [q for q in out["queries"] if q["channel"] == "units"]
        self.assertEqual(len(arts), 1)
        self.assertEqual(len(arts[0]["reasons"]), 2)

    def test_invalid(self):
        for bad in (dict(include_all=1), dict(include_all=False, seeds=[]),
                    dict(languages=[""]), dict(seeds=[{}]), dict(schema="future")):
            with self.assertRaises(ValueError):
                v.expand(self.pack, dict(self.req, **bad))
        self.pack["concepts"]["ml"]["relations"]["broader"].append("missing")
        with self.assertRaises(ValueError):
            v.expand(self.pack, self.req)

    def test_private_export_and_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            args = SimpleNamespace(request=d / "input", output=d / "ledger.json", pack=None)
            args.request.write_text(json.dumps(self.req), encoding="utf-8")
            v.run(args)
            with self.assertRaises(FileExistsError):
                v.run(args)
            data = json.loads((aois.ROOT / "tests/fixtures/research-example.json").read_bytes())
            a, b = storage.Store(d / "a"), storage.Store(d / "b")
            key = uuid.uuid4().hex
            rev = a.save(key, "new", data)
            sha = handoff.prepare(a, key, rev, b.endpoint(), d / "bundle", [args.output])
            handoff.extract(handoff.verified(d / "bundle", sha), d / "out")
            self.assertIn(args.output.read_bytes(), [p.read_bytes() for p in (d / "out").glob("*.json")])
            args.output = aois.ROOT / "forbidden.json"
            with self.assertRaises(ValueError):
                v.run(args)
