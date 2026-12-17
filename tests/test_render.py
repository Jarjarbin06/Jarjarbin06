import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fetch import build_snapshot  # noqa: E402
from render import board_order, board_svg, flight_code, load_projects, push_date, render_readme  # noqa: E402

SHIELDS = "https://img.shields.io/badge/"
CONFIG = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))


def node(name, owner="Jarjarbin06", pushed="2026-07-24T10:00:00Z", fork=False, private=False, files=None):
    files = files or {}
    return {
        "name": name,
        "url": f"https://github.com/{owner}/{name}",
        "description": "",
        "isFork": fork,
        "isArchived": False,
        "isPrivate": private,
        "pushedAt": pushed,
        "owner": {"login": owner},
        "primaryLanguage": {"name": "Python"},
        **{key.lower(): ({"text": files[key]} if key in files else None) for key in ("VERSION", "STATUS", "BADGES")},
    }


def full(project, state="development", version="v1.0.0"):
    return {
        "VERSION": version,
        "STATUS": f"![status]({SHIELDS}status-{state}-yellow?style=flat-square)",
        "BADGES": f"![project]({SHIELDS}project-{project}-7c7c7c?style=flat-square)",
    }


class SnapshotTest(unittest.TestCase):
    def test_filters(self):
        nodes = {
            "Jarjarbin06": [
                node("Kept", files=full("Kept")),
                node("AFork", fork=True),
                node("Secret", private=True),
                node("Jarjarbin06"),
                node("Other", owner="SomeoneElse"),
            ],
        }
        snapshot = build_snapshot(nodes, ["Jarjarbin06"])
        self.assertEqual([r["name"] for r in snapshot["repositories"]], ["Kept"])


class RenderTest(unittest.TestCase):
    def setUp(self):
        nodes = {
            "Jarjarbin06": [
                node("Old", pushed="2026-06-12T00:00:00Z", files=full("OldProject", "stable")),
                node("New", pushed="2026-12-16T00:00:00Z", files=full("JarEngine", "WIP")),
                node("Hidden", files={"VERSION": "v1.0"}),
            ],
            "Jarjarbin-Studio": [node("Game", owner="Jarjarbin-Studio", files=full("CGE"))],
        }
        self.projects = load_projects(build_snapshot(nodes, []), CONFIG)

    def test_order_and_visibility(self):
        self.assertEqual([p.name for p in board_order(self.projects)], ["New", "Game", "Old"])

    def test_flight_codes(self):
        by_name = {p.name: p for p in self.projects}
        self.assertEqual(flight_code(by_name["New"], {}), "JE")
        self.assertEqual(flight_code(by_name["Game"], {}), "CGE")
        self.assertEqual(flight_code(by_name["Old"], {}), "OP")
        self.assertEqual(flight_code(by_name["Old"], {"Old": "OLD1"}), "OLD1")

    def test_board_is_deterministic(self):
        shown = board_order(self.projects)
        for mode in ("dark", "light"):
            first = board_svg(shown, CONFIG, mode)
            self.assertEqual(first, board_svg(shown, CONFIG, mode))
            self.assertIn("TAXIING", first)
            self.assertIn("STUDIO", first)

    def test_push_date(self):
        self.assertEqual(push_date("2026-07-24T10:00:00Z"), "24 JUL 26")
        self.assertEqual(push_date(""), "—")

    def test_readme_markers(self):
        readme, missing = render_readme("a <!-- GENERATED:X --> b", {"X": "1", "Y": "2"})
        self.assertIn("a 1 b", readme)
        self.assertEqual(missing, ["Y"])


if __name__ == "__main__":
    unittest.main()
