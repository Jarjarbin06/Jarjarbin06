import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from board import board_svg  # noqa: E402
from briefing import briefing_svg  # noqa: E402
from projects import load_projects  # noqa: E402
from render import links_markdown, section_groups, sections_markdown  # noqa: E402
from strips import link_svg, plural, section_svg, slug  # noqa: E402

CONFIG = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
SHIELDS = "https://img.shields.io/badge/"


def repo(name, badges):
    files = {"VERSION": "v1.0.0", "STATUS": f"![status]({SHIELDS}status-stable-brightgreen?style=flat-square)",
             "BADGES": badges, "DEPENDS": None}
    return {"owner": "Jarjarbin06", "name": name, "url": f"https://github.com/Jarjarbin06/{name}", "description": "",
            "archived": False, "pushed_at": "2026-12-10T00:00:00Z", "language": "Python", "files": files}


def badge(key, value):
    return f"![{key}]({SHIELDS}{key}-{value}-7c7c7c?style=flat-square)"


PROJECTS = load_projects({"repositories": [
    repo("Kit", "\n".join(badge("project", n) for n in ("Kit", "Kit:A", "Kit:B"))),
    repo("Game", badge("project", "Game") + badge("domain", "game")),
    repo("Tool", badge("project", "Tool")),
    repo("Tool2", badge("project", "Tool2")),
]}, CONFIG)


class BriefingTest(unittest.TestCase):
    def test_content_and_determinism(self):
        for mode in ("dark", "light"):
            svg = briefing_svg(CONFIG, mode)
            self.assertEqual(svg, briefing_svg(CONFIG, mode))
            self.assertIn("BRIEFING", svg)
            self.assertIn("FLIGHT PLAN", svg)
            for year in CONFIG["epitech"]["years"]:
                self.assertIn(year["name"].upper(), svg)
            for item in CONFIG["briefing"]["stack"]:
                self.assertIn(item["name"].upper(), svg)

    def test_current_year_has_the_plane(self):
        current = [y for y in CONFIG["epitech"]["years"] if y["state"] == "current"]
        svg = briefing_svg(CONFIG, "dark")
        self.assertEqual(svg.count("scale(0.75)"), len(current))


class StripsTest(unittest.TestCase):
    def test_section_groups_and_counts(self):
        groups = {key: (title, [p.name for p in members], counts)
                  for key, title, members, counts in section_groups(PROJECTS, {})}
        self.assertEqual(groups["kits"], ("Kits", ["Kit"], "1 KIT · 2 TOOLS"))
        self.assertEqual(groups["games"][2], "1 PROJECT")
        self.assertEqual(groups["tools"][2], "2 PROJECTS")
        self.assertEqual(plural(0, "TOOL"), "0 TOOLS")

    def test_sections_markdown_uses_strips(self):
        markdown = sections_markdown(PROJECTS, {})
        self.assertNotIn("## ", markdown)
        for key in ("kits", "games", "tools"):
            self.assertIn(f'srcset="assets/sections/{key}-light.svg"', markdown)

    def test_strip_and_button(self):
        self.assertIn("KITS", section_svg("Kits", "1 kit", "dark", CONFIG))
        button = link_svg({"label": "Status & Versioning", "note": "files"}, 2, "light", CONFIG)
        self.assertIn("Status &amp; Versioning", button)
        self.assertEqual(slug("Status & Versioning"), "status-versioning")

    def test_links_markdown(self):
        markdown = links_markdown(CONFIG)
        self.assertEqual(markdown.count('width="32%"'), len(CONFIG["links"]))
        for link in CONFIG["links"]:
            self.assertIn(f'href="{link["href"]}"', markdown)
        self.assertEqual(links_markdown({}), "")


class BoardLegendTest(unittest.TestCase):
    def test_legend_lists_every_state(self):
        svg = board_svg(PROJECTS, CONFIG, "dark")
        self.assertIn("LEGEND", svg)
        for state in ("stable", "maintained", "development", "WIP", "testing", "experimental", "frozen",
                      "deprecated", "archived"):
            self.assertIn(f"= {state}", svg)


if __name__ == "__main__":
    unittest.main()
