import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from metadata import parse_badge_url, parse_badges, parse_status, parse_version, read_repo  # noqa: E402

SHIELDS = "https://img.shields.io/badge/"


def badge(key: str, value: str, color: str = "7c7c7c") -> str:
    return f"![{key}]({SHIELDS}{key}-{value}-{color}?style=flat-square)"


class ShieldsTest(unittest.TestCase):
    def test_escapes(self):
        self.assertEqual(parse_badge_url(SHIELDS + "project-Jarbin--ToolKit:Action-7c7c7c").value,
                         "Jarbin-ToolKit:Action")
        self.assertEqual(parse_badge_url(SHIELDS + "quality-low--level-2C3E50").value, "low-level")
        self.assertEqual(parse_badge_url(SHIELDS + "type-c%20library-A8B9CC").value, "c library")
        self.assertEqual(parse_badge_url(SHIELDS + "type-game%2Fengine-1ABC9C").value, "game/engine")
        self.assertEqual(parse_badge_url(SHIELDS + "a-snake__case_name-fff").value, "snake_case name")

    def test_unreadable(self):
        self.assertIsNone(parse_badge_url(SHIELDS + "a-b-c-d"))


class VersionTest(unittest.TestCase):
    def test_accepted(self):
        for text in ("v1.0.7", "v2.0", "v3.6.0\n"):
            self.assertEqual(parse_version(text)[1], [], text)

    def test_rejected_but_kept(self):
        version, issues = parse_version("v2")
        self.assertEqual(version, "v2")
        self.assertEqual(len(issues), 1)

    def test_missing_and_empty(self):
        self.assertEqual(parse_version(None), (None, ["VERSION is missing"]))
        self.assertEqual(parse_version("  \n"), (None, ["VERSION is empty"]))


class StatusTest(unittest.TestCase):
    def test_official(self):
        self.assertEqual(parse_status(badge("status", "development", "yellow")), ("development", []))
        self.assertEqual(parse_status(badge("status", "WIP", "orange")), ("WIP", []))

    def test_wrong_case_is_read_and_reported(self):
        state, issues = parse_status(badge("status", "wip", "orange"))
        self.assertEqual(state, "WIP")
        self.assertEqual(len(issues), 1)

    def test_unknown_state(self):
        state, issues = parse_status(badge("status", "alpha", "red"))
        self.assertIsNone(state)
        self.assertIn("not an official state", issues[0])

    def test_empty(self):
        self.assertEqual(parse_status(""), (None, ["STATUS is empty"]))


class BadgesTest(unittest.TestCase):
    def test_simple_project(self):
        text = badge("project", "JarEngine") + badge("language", "python", "3776AB")
        meta = read_repo({"VERSION": "v2.0.0", "STATUS": badge("status", "stable"), "BADGES": text})
        self.assertFalse(meta.is_kit)
        self.assertEqual(meta.header.name, "JarEngine")
        self.assertEqual(meta.header.get("language"), "python")
        self.assertEqual(meta.issues, [])

    def test_kit_with_header_line(self):
        lines = [badge("project", "Jarbin--ToolKit")] + [badge("project", f"Jarbin--ToolKit:{n}") for n in ("Log", "Time")]
        meta = read_repo({"BADGES": "\n".join(lines)})
        self.assertTrue(meta.is_kit)
        self.assertEqual(meta.header.name, "Jarbin-ToolKit")
        self.assertEqual([t.name for t in meta.tools], ["Jarbin-ToolKit:Log", "Jarbin-ToolKit:Time"])

    def test_kit_without_header_line(self):
        lines = [badge("python", "x").replace("python-x", f"project-{n}") for n in ("LibFile", "LibStr")]
        meta = read_repo({"BADGES": "\n".join(lines)})
        self.assertIsNone(meta.header)
        self.assertEqual([t.name for t in meta.tools], ["LibFile", "LibStr"])

    def test_line_without_project(self):
        components, issues = parse_badges(badge("language", "c") + "\n\n" + badge("project", "A"))
        self.assertEqual([c.name for c in components], ["A"])
        self.assertEqual(issues, ["BADGES line 1: no project badge"])

    def test_empty_files_count_as_missing(self):
        meta = read_repo({"VERSION": "v0.0.0", "STATUS": "", "BADGES": ""})
        self.assertTrue(meta.has_version)
        self.assertFalse(meta.has_status)

    def test_archived_mismatch(self):
        meta = read_repo({"VERSION": "v1.0", "STATUS": badge("status", "stable")}, archived=True)
        self.assertTrue(any("archived on GitHub" in i for i in meta.issues))


if __name__ == "__main__":
    unittest.main()
