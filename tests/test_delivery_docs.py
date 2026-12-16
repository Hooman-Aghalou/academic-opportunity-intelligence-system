"""Offline checks for the manager's durable entry points and task IDs."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ".agents/skills/aois/SKILL.md"


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


class DeliveryDocsTests(unittest.TestCase):
    def test_current_plan(self):
        plan = re.compile(r"docs/architecture/implementation-plan-v[\d.]+\.md")
        expected = plan.findall(read("README.md"))
        self.assertEqual(len(expected), 1)
        for name in ("AGENTS.md", SKILL, "docs/manager/OPERATING_PROTOCOL.md"):
            self.assertEqual(plan.findall(read(name).replace("../architecture/", "docs/architecture/")),
                             expected, name)
        for name in ("AGENTS.md", SKILL):
            for path in re.findall(r"\bdocs/[\w./-]+\.md", read(name)):
                self.assertTrue((ROOT / path).is_file(), path)

    def test_stable_ids(self):
        roadmap = read("docs/ROADMAP.md")
        features = read("docs/FEATURE_COVERAGE.md")
        for doc, pattern, minimum in (
            (roadmap, r"^\| AOIS-I(\d+)(?:\.n)? \|", 31),
            (features, r"^\| F(\d+) \|", 76),
        ):
            ids = [int(n) for n in re.findall(pattern, doc, re.M)]
            self.assertGreaterEqual(len(ids), minimum)
            self.assertEqual(sorted(ids), list(range(1, len(ids) + 1)))

    def test_local_links(self):
        names = ["README.md", "docs/ROADMAP.md", "docs/FEATURE_COVERAGE.md",
                 "docs/PROJECT_CHARTER.md", "docs/manager/REGISTER.md",
                 "docs/manager/OPERATING_PROTOCOL.md"]
        for directory in ("docs/runbooks", "docs/tasks"):
            names.extend(p.relative_to(ROOT) for p in (ROOT / directory).glob("*.md"))
        for name in names:
            for path in re.findall(r"\]\(([^)#]+)", read(name)):
                if "://" not in path:
                    self.assertTrue((ROOT / name).parent.joinpath(path).exists(), (name, path))
