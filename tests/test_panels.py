import sys
import tempfile
import tomllib
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from ecosystem import ecosystem_svg, resolve  # noqa: E402
from metadata import parse_depends  # noqa: E402
from offduty import offduty_svg  # noqa: E402
from projects import by_last_push, load_projects, ring  # noqa: E402
from radar import blip_position, radar_svg  # noqa: E402
from render import ecosystem_markdown, lint, sync_panel  # noqa: E402

SHIELDS = "https://img.shields.io/badge/"
CONFIG = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 17)


def badge(key, value, color="7c7c7c"):
    return f"![{key}]({SHIELDS}{key}-{value}-{color}?style=flat-square)"


def repo(name, depends=None, visible=True, badges=None, pushed="2026-12-10T00:00:00Z"):
    files = {
        "VERSION": "v1.0.0" if visible else None,
        "STATUS": badge("status", "stable", "brightgreen") if visible else None,
        "BADGES": badges or badge("project", name),
        "DEPENDS": depends,
    }
    return {"owner": "Jarjarbin06", "name": name, "url": f"https://github.com/Jarjarbin06/{name}",
            "description": "", "archived": False, "pushed_at": pushed, "language": "Python", "files": files}


TOOLKIT = "\n".join(badge("project", n) for n in ("Kit", "Kit:Log", "Kit:Time"))
LIBS = "\n".join(badge("project", n) for n in ("LibStr", "LibFile"))


def projects(*repos):
    return load_projects({"repositories": list(repos)}, CONFIG)


class DependsTest(unittest.TestCase):
    def test_parse(self):
        entries, issues = parse_depends("# comment\n\nkit:Log\nkit:Log\nbad entry\nLibs\n")
        self.assertEqual(entries, ["kit:Log", "Libs"])
        self.assertEqual(len(issues), 2)

    def test_resolve_forms_and_problems(self):
        items = projects(
            repo("toolkit", badges=TOOLKIT),
            repo("Libs", badges=LIBS),
            repo("Hidden", visible=False),
            repo("App", depends="TOOLKIT:Log\ntoolkit:Kit:Time\nLibs:LibStr\nLibs:Nope\nHidden\nexternal-lib\nApp\n"),
        )
        boxes, links, issues = resolve(items)
        self.assertEqual(boxes["Jarjarbin06/toolkit"].rows, ["Kit:Log", "Kit:Time"])
        self.assertEqual(boxes["Jarjarbin06/Libs"].rows, ["LibStr"])
        self.assertEqual(len(links), 6)  # Everything but the self dependency
        problems = " | ".join(issues["Jarjarbin06/App"])
        for expected in ("has no component 'Nope'", "'Hidden' is hidden", "unknown repository 'external-lib'",
                         "points to the repository itself"):
            self.assertIn(expected, problems)

    def test_layers_and_cycle(self):
        items = projects(repo("A", depends="B"), repo("B", depends="C"), repo("C", depends="B"))
        svg, issues = ecosystem_svg(items, CONFIG, "dark")
        self.assertIsNotNone(svg)
        self.assertTrue(any("cycle" in i for found in issues.values() for i in found))

    def test_no_map_without_depends(self):
        svg, issues = ecosystem_svg(projects(repo("A"), repo("B")), CONFIG, "dark")
        self.assertIsNone(svg)
        self.assertEqual(issues, {})
        self.assertEqual(ecosystem_markdown(False), "")

    def test_lint_includes_depends_issues(self):
        items = projects(repo("App", depends="missing"))
        _, _, issues = resolve(items)
        text, markdown = lint(items, issues)
        self.assertIn("unknown repository 'missing'", text)
        self.assertIn("| Jarjarbin06/App | ✅ |", markdown)


class RadarTest(unittest.TestCase):
    def test_rings(self):
        self.assertEqual(ring("2026-12-17T08:00:00Z", TODAY), 0)
        self.assertEqual(ring("2026-12-11T08:00:00Z", TODAY), 1)
        self.assertEqual(ring("2026-11-20T08:00:00Z", TODAY), 2)
        self.assertEqual(ring("2026-10-01T08:00:00Z", TODAY), 3)
        self.assertEqual(ring("2025-01-01T08:00:00Z", TODAY), 4)
        self.assertEqual(ring("", TODAY), 4)

    def test_blip_stays_inside_its_ring(self):
        project = projects(repo("Anything"))[0]
        for index, (inner, outer) in enumerate(zip((6, 28, 62, 96, 124), (28, 62, 96, 124, 140))):
            x, y, _ = blip_position(project, index)
            distance = ((x - 180) ** 2 + (y - 176) ** 2) ** 0.5
            self.assertTrue(inner <= distance <= outer, (index, distance))

    def test_deterministic_within_a_ring(self):
        shown = by_last_push(projects(repo("A", pushed="2026-12-01T00:00:00Z"), repo("B", pushed="2026-07-01T00:00:00Z")))
        first = radar_svg(shown, CONFIG, "dark", TODAY)
        self.assertEqual(first, radar_svg(shown, CONFIG, "dark", date(2026, 12, 16)))  # Same rings
        self.assertNotEqual(first, radar_svg(shown, CONFIG, "dark", date(2027, 1, 20)))  # A moved out
        self.assertIn("&lt; 7D", first)


class OffDutyTest(unittest.TestCase):
    def test_panel(self):
        svg = offduty_svg(CONFIG, "light")
        crew = [e for e in CONFIG["offduty"] if e["kind"] == "crew"]
        self.assertIn(f"{len(crew)} CREW", svg)
        self.assertIn("ON DUTY", svg)
        self.assertLessEqual(len(CONFIG["offduty"]), 6)


class SyncPanelTest(unittest.TestCase):
    def test_write_then_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertEqual(len(sync_panel("map", {"dark": "<svg/>"}, folder)), 1)
            self.assertEqual(sync_panel("map", {"dark": "<svg/>"}, folder), [])
            self.assertEqual(len(sync_panel("map", {"dark": None}, folder)), 1)
            self.assertFalse((folder / "map-dark.svg").exists())


if __name__ == "__main__":
    unittest.main()
