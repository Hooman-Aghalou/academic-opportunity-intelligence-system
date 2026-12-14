import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import aois


def config():
    return {
        "plan": "2.1",
        "repository": "Hooman-Aghalou/academic-opportunity-intelligence-system",
        "branch": "main",
        "timezone": "Asia/Tehran",
        "automation": {
            "checks": False, "reminders": False, "notifications": False,
            "targets": [], "schedule": None
        },
        "drive": {key: "synthetic_" + key for key in ["root", *aois.DEFAULTS["folders"]]}
    }


def snapshot():
    doc = (aois.ROOT / "docs/runbooks/workspace.md").read_text(encoding="utf-8")
    return json.loads(doc.split("```json")[1].split("```")[0])


class WorkspaceTests(unittest.TestCase):
    def test_setup_is_repeatable_and_preserves_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "download.json"
            src.write_text(json.dumps(config()))
            with patch.dict(os.environ, {"XDG_CONFIG_HOME": d, "APPDATA": d}), \
                    patch("sys.argv", ["aois", "setup", str(src)]):
                aois.main()
                aois.main()
                dst = aois.location()
                self.assertEqual(aois.load(dst), config())
                other = config()
                other["drive"]["root"] = "different_root"
                src.write_text(json.dumps(other))
                with self.assertRaises(ValueError):
                    aois.main()
                self.assertEqual(aois.load(dst), config())

    def test_disabled_and_no_extra_keys(self):
        for k, v in (("checks", True), ("notifications", True), ("reminders", True),
                     ("schedule", "weekly"), ("targets", ["x"])):
            case = config()
            case["automation"][k] = v
            with self.assertRaises(ValueError):
                aois.check(case)
        with self.assertRaises(ValueError):
            aois.check(dict(config(), token="synthetic"))

    def test_missing_folder(self):
        obj = config()
        del obj["drive"]["watch"]
        with self.assertRaises(ValueError):
            aois.check(obj)

    def test_private_paths(self):
        with self.assertRaises(ValueError):
            aois.external(aois.ROOT / "exports" / "secret.json")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "inside"
            try:
                p.symlink_to(aois.ROOT, target_is_directory=True)
            except OSError:
                self.skipTest("Symlinks not available")
            with self.assertRaises(ValueError):
                aois.external(p / "inner" / "case.json")

    def test_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "panel.html"
            aois.create(out, "first")
            with self.assertRaises(FileExistsError):
                aois.create(out, "second")
            self.assertEqual(out.read_text(), "first")

    def test_embedding(self):
        obj = snapshot()
        obj["universities"][0]["findings"][0]["title"] = "</script><img src=x>"
        html = aois.report(obj)
        self.assertNotIn("</script><img", html)
        self.assertIn(r"\u003c/script>", html)

    def test_bad_finding(self):
        for patch_fields in ({"url": "javascript:alert(1)"}, {"status": "Open"},
                             {"deadline": "2027-02-29"}, {"cv": "private"}, {"id": ""}):
            obj = snapshot()
            obj["universities"][0]["findings"][0].update(patch_fields)
            with self.assertRaises(ValueError):
                aois.report(obj)

    def test_snapshot_schema(self):
        obj = snapshot()
        self.assertIn("Example University", aois.report(obj))
        obj["universities"] = []
        self.assertIn('"universities": []', aois.report(obj))
        obj["profile"] = "private"
        with self.assertRaises(ValueError):
            aois.report(obj)
