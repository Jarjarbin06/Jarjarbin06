import sys
import tempfile
import tomllib
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from banner import banner_svg, is_active  # noqa: E402
from board import board_svg  # noqa: E402
from cards import card_or_rack, tool_tags  # noqa: E402
from fetch import build_snapshot  # noqa: E402
from projects import by_last_push, flight_code, kit_tags, load_projects, push_date, section_of, tool_label  # noqa: E402
from render import block_markdown, render_readme, sections_markdown, svg_title, sync_cards  # noqa: E402
from svg import contrast, readable, to_rgb, wrap  # noqa: E402

SHIELDS = "https://img.shields.io/badge/"
CONFIG = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 17)


def badge(key, value, color="7c7c7c"):
    return f"![{key}]({SHIELDS}{key}-{value}-{color}?style=flat-square)"


def node(name, owner="Jarjarbin06", pushed="2026-07-24T10:00:00Z", fork=False, private=False, files=None):
    files = files or {}
    return {
        "name": name,
        "url": f"https://github.com/{owner}/{name}",
        "description": f"{name} description",
        "isFork": fork,
        "isArchived": False,
        "isPrivate": private,
        "pushedAt": pushed,
        "owner": {"login": owner},
        "primaryLanguage": {"name": "Python"},
        **{key.lower(): ({"text": files[key]} if key in files else None) for key in ("VERSION", "STATUS", "BADGES")},
    }


def full(badges, state="development", version="v1.0.0"):
    return {"VERSION": version, "STATUS": badge("status", state, "yellow"), "BADGES": badges}


ENGINE = badge("project", "JarEngine") + badge("language", "python", "3776AB") + badge("domain", "engine", "E67E22")
OLD = badge("project", "OldProject") + badge("language", "c", "A8B9CC") + badge("domain", "tool", "F39C12")
KIT = "\n".join(
    badge("project", name) + badge("language", "c", "A8B9CC") + badge("type", kind, "A8B9CC")
    for name, kind in (("LibFile", "c%20library"), ("LibPrint", "core%20system"))
)
TOOLKIT = "\n".join(badge("project", name) + badge("type", "python%20tool", "27AE60")
                    for name in ("Kit", "Kit:Log", "Kit:Time"))


class SnapshotTest(unittest.TestCase):
    def test_filters(self):
        nodes = {
            "Jarjarbin06": [
                node("Kept", files=full(ENGINE)),
                node("AFork", fork=True),
                node("Secret", private=True),
                node("Jarjarbin06"),
                node("Other", owner="SomeoneElse"),
            ],
        }
        snapshot = build_snapshot(nodes, ["Jarjarbin06"])
        self.assertEqual([r["name"] for r in snapshot["repositories"]], ["Kept"])


class ProjectsTest(unittest.TestCase):
    def setUp(self):
        nodes = {
            "Jarjarbin06": [
                node("Old", pushed="2026-06-12T00:00:00Z", files=full(OLD, "stable")),
                node("New", pushed="2026-12-16T00:00:00Z", files=full(ENGINE, "WIP")),
                node("Base", pushed="2026-07-01T00:00:00Z", files=full(KIT)),
                node("toolkit", pushed="2026-07-02T00:00:00Z", files=full(TOOLKIT)),
                node("Hidden", files={"VERSION": "v1.0"}),
            ],
            "Jarjarbin-Studio": [node("Game", owner="Jarjarbin-Studio", files=full(badge("project", "CGE")))],
        }
        self.projects = load_projects(build_snapshot(nodes, []), CONFIG)
        self.by_name = {p.name: p for p in self.projects}
        self.shown = by_last_push(self.projects)

    def test_order_and_visibility(self):
        self.assertEqual([p.name for p in self.shown], ["New", "Game", "toolkit", "Base", "Old"])

    def test_flight_codes(self):
        self.assertEqual(flight_code(self.by_name["New"], {}), "JE")
        self.assertEqual(flight_code(self.by_name["Game"], {}), "CGE")
        self.assertEqual(flight_code(self.by_name["Old"], {}), "OP")
        self.assertEqual(flight_code(self.by_name["Old"], {"Old": "OLD1"}), "OLD1")

    def test_sections(self):
        sections = {p.name: section_of(p, {}) for p in self.shown}
        self.assertEqual(sections, {"New": "games", "Game": "tools", "toolkit": "kits", "Base": "kits", "Old": "tools"})
        self.assertEqual(section_of(self.by_name["Old"], {"Old": "games"}), "games")
        self.assertEqual(section_of(self.by_name["Old"], {"Old": "nowhere"}), "tools")

    def test_kit_tags(self):
        # Kit without a kit line: only what every tool shares (language is not a descriptive tag)
        self.assertEqual(kit_tags(self.by_name["Base"]), [])
        self.assertEqual([t[0] for t in tool_tags(self.by_name["Base"], self.by_name["Base"].meta.tools[1])],
                         ["core system"])
        # Kit with a kit line: the kit line's tags, and tools only show what differs
        self.assertEqual(kit_tags(self.by_name["toolkit"]), [("python tool", "27AE60")])
        self.assertEqual(tool_tags(self.by_name["toolkit"], self.by_name["toolkit"].meta.tools[0]), [])
        self.assertEqual(tool_label(self.by_name["toolkit"], self.by_name["toolkit"].meta.tools[0]), "Log")

    def test_push_date(self):
        self.assertEqual(push_date("2026-07-24T10:00:00Z"), "24 JUL 26")
        self.assertEqual(push_date(""), "—")

    def test_banner_activity(self):
        self.assertTrue(is_active(self.shown, TODAY, 7))
        self.assertFalse(is_active(self.shown, date(2027, 1, 30), 7))
        lit = banner_svg(self.shown, CONFIG, "dark", TODAY)
        standby = banner_svg(self.shown, CONFIG, "dark", date(2027, 1, 30))
        self.assertIn("ACTIVE", lit)
        self.assertIn("STANDBY", standby)
        self.assertIn("animateTransform", lit)

    def test_assets_are_deterministic(self):
        for mode in ("dark", "light"):
            self.assertEqual(board_svg(self.shown, CONFIG, mode), board_svg(self.shown, CONFIG, mode))
            self.assertEqual(banner_svg(self.shown, CONFIG, mode, TODAY), banner_svg(self.shown, CONFIG, mode, TODAY))
            for project in self.shown:
                self.assertEqual(card_or_rack(project, CONFIG, mode), card_or_rack(project, CONFIG, mode))
        self.assertIn("2 TOOLS", card_or_rack(self.by_name["Base"], CONFIG, "dark"))
        self.assertIn("STUDIO", card_or_rack(self.by_name["Game"], CONFIG, "dark"))

    def test_sections_markdown(self):
        markdown = sections_markdown(self.shown, {})
        self.assertLess(markdown.index("Kits"), markdown.index("Games"))
        self.assertLess(markdown.index("Games"), markdown.index("Tools"))
        self.assertIn('href="https://github.com/Jarjarbin06/Base"', markdown)
        self.assertIn('srcset="assets/cards/Base-light.svg"', markdown)
        self.assertIn('width="100%"', markdown)
        self.assertIn('width="49%"', markdown)


class HelpersTest(unittest.TestCase):
    def test_readme_order(self):
        svg = '<svg><title id="title">Board &amp; more</title></svg>'
        panels = {"board": {"dark": svg, "light": svg}, "health": {"dark": svg, "light": svg},
                  "fuel": {"dark": None, "light": None}, "radar": {"dark": None, "light": None},
                  "offduty": {"dark": svg, "light": svg}}
        order = ["board", {"markdown": "## Hello"}, "fleet", "radar", {"panel": "offduty", "href": "EXTRA.md"},
                 "links", "nope"]
        readme, unknown = render_readme(order, panels, "SECTIONS", "")
        self.assertEqual(unknown, ["nope"])
        self.assertTrue(readme.startswith("<!-- Generated by scripts/render.py"))
        self.assertLess(readme.index("assets/board"), readme.index("## Hello"))
        self.assertLess(readme.index("## Hello"), readme.index("assets/health"))
        self.assertNotIn("assets/fuel", readme)  # A panel with nothing to show is left out
        self.assertNotIn("assets/radar", readme)
        self.assertIn('alt="Board &amp; more"', readme)
        self.assertIn('<a href="EXTRA.md"><picture>', readme)
        self.assertNotIn("\n\n\n", readme)

    def test_block_markdown(self):
        svg = '<svg><title id="title">T</title></svg>'
        self.assertEqual(svg_title(svg), "T")
        self.assertEqual(block_markdown(("a", "b"), {"a": {"dark": None}, "b": {"dark": None}}), "")
        pair = block_markdown(("a", "b"), {"a": {"dark": svg}, "b": {"dark": None}})
        self.assertEqual(pair.count("<picture>"), 1)
        self.assertIn('width="49%"', pair)

    def test_readable_reaches_contrast(self):
        for mode in ("dark", "light"):
            theme = CONFIG["theme"][mode]
            for color in ("2C3E50", "A8B9CC", "F1C40F", "yellow"):
                self.assertGreaterEqual(contrast(to_rgb(readable(color, theme, 4.5)), to_rgb(theme["bg"])), 4.5)

    def test_wrap(self):
        self.assertEqual(wrap("one two three", 1000, 10, 0.6, 2), ["one two three"])
        lines = wrap("aaaa bbbb cccc dddd", 50, 10, 0.6, 2)  # 8 characters per line
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[-1].endswith("…"))

    def test_sync_cards_removes_stale(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "Gone-dark.svg").write_text("old")
            changed = sync_cards({"Kept-dark.svg": "<svg/>"}, folder)
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ["Kept-dark.svg"])
            self.assertEqual(len(changed), 2)
            self.assertEqual(sync_cards({"Kept-dark.svg": "<svg/>"}, folder), [])


if __name__ == "__main__":
    unittest.main()
