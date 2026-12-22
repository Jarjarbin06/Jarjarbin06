import sys
import tomllib
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from board import board_svg  # noqa: E402
from cards import rack_svg  # noqa: E402
from clock import clock_svg, monday_first  # noqa: E402
from ecosystem import usage  # noqa: E402
from fetch import build_snapshot, commit_clock, kept, radio_events, releases  # noqa: E402
from cargo import cargo_svg  # noqa: E402
from fetch import owned_by, package_entry  # noqa: E402
from flightplan import flightplan_svg, label_order, place_labels, recent, release_lanes  # noqa: E402
from fuel import fuel_svg, language_totals  # noqa: E402
from health import health_svg, status_counts  # noqa: E402
from holding import holding_svg, waiting  # noqa: E402
from projects import load_projects  # noqa: E402
from radio import radio_svg, transmissions  # noqa: E402
from render import pair_markdown, panel_markdown  # noqa: E402

CONFIG = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
SHIELDS = "https://img.shields.io/badge/"
TODAY = date(2026, 12, 22)


def badge(key, value, color="7c7c7c"):
    return f"![{key}]({SHIELDS}{key}-{value}-{color}?style=flat-square)"


def repo(name, state="stable", depends=None, badges=None, **extra):
    files = {"VERSION": "v1.0.0", "STATUS": badge("status", state, "brightgreen"),
             "BADGES": badges or badge("project", name), "DEPENDS": depends}
    return {"owner": "Jarjarbin06", "name": name, "url": f"https://github.com/Jarjarbin06/{name}", "description": "",
            "archived": False, "pushed_at": "2026-12-10T00:00:00Z", "language": "Python", "files": files, **extra}


def projects(*repos):
    return load_projects({"repositories": list(repos)}, CONFIG)


KIT = "\n".join(badge("project", n) for n in ("Kit", "Kit:Log", "Kit:Time"))


class FetchTest(unittest.TestCase):
    def node(self, name, **extra):
        return {"name": name, "url": "", "description": None, "isFork": False, "isArchived": False,
                "isPrivate": False, "pushedAt": "2026-12-01T00:00:00Z", "owner": {"login": "Jarjarbin06"},
                "primaryLanguage": None, **extra}

    def test_releases_fall_back_to_tags(self):
        tagged = self.node("A", releases={"nodes": []}, refs={"nodes": [
            {"name": "v1", "target": {"committedDate": "2026-01-02T00:00:00Z"}},
            {"name": "v2", "target": {"target": {"committedDate": "2026-03-02T00:00:00Z"}}}]})
        self.assertEqual(releases(tagged), [["v2", "2026-03-02"], ["v1", "2026-01-02"]])
        released = self.node("B", releases={"nodes": [
            {"tagName": "v3", "publishedAt": "2026-05-01T00:00:00Z", "isDraft": False},
            {"tagName": "draft", "publishedAt": None, "createdAt": "2026-06-01T00:00:00Z", "isDraft": True}]})
        self.assertEqual(releases(released), [["v3", "2026-05-01"]])

    def test_normalize_new_fields(self):
        node = self.node("A", issues={"totalCount": 2}, pullRequests={"totalCount": 1},
                         languages={"edges": [{"size": 10, "node": {"name": "C", "color": "#555555"}}]},
                         defaultBranchRef={"target": {"statusCheckRollup": {"state": "FAILURE"}}})
        repo_ = build_snapshot({"Jarjarbin06": [node]}, [])["repositories"][0]
        self.assertEqual((repo_["open_issues"], repo_["open_prs"], repo_["ci"]), (2, 1, "FAILURE"))
        self.assertEqual(repo_["languages"], [["C", "#555555", 10]])

    def test_commit_clock_dedupes_and_converts(self):
        history = {"nodes": [{"oid": "a", "authoredDate": "2026-12-21T23:30:00Z"},  # Tue 00:30 in Paris
                             {"oid": "a", "authoredDate": "2026-12-21T23:30:00Z"}]}
        node = self.node("A", defaultBranchRef={"target": {"history": history}})
        clock = commit_clock(kept({"Jarjarbin06": [node]}, []), "Europe/Paris")
        self.assertEqual(clock["commits"], 1)
        self.assertEqual(clock["grid"][2][0], 1)  # Sunday first: index 2 is Tuesday

    def test_radio_skips_private_and_hidden(self):
        collection = {
            "pullRequestContributions": {"nodes": [
                {"occurredAt": "2026-12-20T10:00:00Z", "pullRequest": {"title": "Secret", "number": 1, "merged": True,
                 "repository": {"nameWithOwner": "Jarjarbin06/private", "isPrivate": True}}},
                {"occurredAt": "2026-12-19T10:00:00Z", "pullRequest": {"title": "Fix", "number": 2, "merged": False,
                 "repository": {"nameWithOwner": "Jarjarbin06/Public", "isPrivate": False}}}]},
            "repositoryContributions": {"nodes": [
                {"occurredAt": "2026-12-18T10:00:00Z",
                 "repository": {"nameWithOwner": "Jarjarbin06/Jarjarbin06", "isPrivate": False}}]},
        }
        events = radio_events(collection, [repo("Lib", releases=[["v1", "2026-12-21"]])], {"jarjarbin06/jarjarbin06"})
        self.assertEqual(events, [["2026-12-21", "RELEASE", "Jarjarbin06/Lib", "v1"],
                                  ["2026-12-19", "PR", "Jarjarbin06/Public", "#2 Fix"]])


class PypiTest(unittest.TestCase):
    def test_owned_by(self):
        info = {"project_urls": {"Repository": "https://github.com/Jarjarbin06/tool"}, "home_page": None}
        self.assertTrue(owned_by(info, ["Jarjarbin06"]))
        self.assertTrue(owned_by({"project_urls": {"Home": "https://jarjarbin06.github.io/tool"}}, ["Jarjarbin06"]))
        self.assertFalse(owned_by({"project_urls": {"Repo": "https://github.com/someone/tool"}}, ["Jarjarbin06"]))

    def test_package_entry(self):
        data = {"info": {"name": "tool", "summary": "A tool", "version": "1.1", "package_url": "u"},
                "releases": {"1.0": [{"upload_time_iso_8601": "2026-01-02T10:00:00Z"},
                                     {"upload_time_iso_8601": "2026-01-01T10:00:00Z"}],
                             "1.1": [{"upload_time_iso_8601": "2026-02-01T10:00:00Z", "yanked": True}],
                             "0.9": []}}
        entry = package_entry(data, "Jarjarbin06/tool")
        self.assertEqual(entry["releases"], [["1.0", "2026-01-01", False], ["1.1", "2026-02-01", True]])

    def test_cargo(self):
        packages = [
            {"name": "jarbin-toolkit", "summary": "Tools", "version": "1.8", "url": "", "repository": None,
             "releases": [["1.7", "2026-08-01", False], ["1.8", "2026-09-07", False]]},
            {"name": "old", "summary": "", "version": "0.1", "url": "", "repository": None,
             "releases": [["0.1", "2025-01-01", True]]},
        ]
        svg = cargo_svg(packages, [], CONFIG, "dark")
        self.assertIn("2 PACKAGES", svg)
        self.assertIn("LATEST JARBIN-TOOLKIT 1.8", svg)
        self.assertIn("YANKED", svg)
        self.assertIn(">JT<", svg)  # Code from the name when no repository matches
        self.assertIsNone(cargo_svg([], [], CONFIG, "dark"))


class PanelTest(unittest.TestCase):
    def setUp(self):
        self.items = projects(
            repo("Kit", badges=KIT, ci="SUCCESS", languages=[["Python", "#3572A5", 300]]),
            repo("App", "development", depends="Kit:Log\nKit:Time", ci="FAILURE", open_issues=2,
                 languages=[["Python", "#3572A5", 100], ["C", "#555555", 100]], releases=[["v2", "2026-12-20"]]),
            repo("Tool", "development", depends="Kit:Log", open_prs=1, releases=[["v1", "2026-11-01"]]),
        )

    def test_health(self):
        self.assertEqual(status_counts(self.items), [("stable", 1), ("development", 2)])
        svg = health_svg(self.items, 0, CONFIG, "dark")
        self.assertIn("3/3 LISTED", svg)
        self.assertIn("NO LINT WARNING", svg)

    def test_fuel(self):
        self.assertEqual([name for name, _, _ in language_totals(self.items)], ["Python", "C"])
        self.assertIn("Python 80%", fuel_svg(self.items, CONFIG, "light"))
        self.assertIsNone(fuel_svg(projects(repo("Bare")), CONFIG, "dark"))

    def test_holding(self):
        self.assertEqual([p.name for p in waiting(self.items)], ["App", "Tool"])
        self.assertIn("CI FAILED", holding_svg(self.items, CONFIG, "dark"))
        self.assertIn("ALL CLEAR", holding_svg(projects(repo("Calm")), CONFIG, "dark"))

    def test_clock(self):
        grid = [[0] * 24 for _ in range(7)]
        grid[0][3] = 5  # Sunday
        self.assertEqual(monday_first(grid)[6][3], 5)
        svg = clock_svg({"timezone": "Europe/Paris", "commits": 5, "grid": grid}, CONFIG, "dark")
        self.assertIn("5 commits on SUN at 03:00", svg)
        self.assertIsNone(clock_svg({"commits": 0, "grid": grid}, CONFIG, "dark"))

    def test_flightplan(self):
        found = release_lanes(self.items, TODAY)
        self.assertEqual([p.name for p, _ in found], ["App", "Tool"])
        self.assertEqual([p.name for p, _ in recent(found, TODAY)], ["App"])  # Tool released 51 days ago
        svg = flightplan_svg(self.items, CONFIG, "dark", TODAY)
        self.assertIn("LAST 30 DAYS: 1", svg)
        self.assertIn("RELEASE LOG", svg)
        self.assertIn(">v1<", svg)  # Older releases stay in the log
        self.assertIsNone(flightplan_svg(projects(repo("Quiet")), CONFIG, "dark", TODAY))

    def test_flightplan_without_recent_release(self):
        old = projects(repo("Old", releases=[["v1.0.0", "2023-01-10"]]))
        svg = flightplan_svg(old, CONFIG, "dark", TODAY)
        self.assertIn("NO RELEASE IN THE LAST 30 DAYS", svg)
        self.assertIn(">v1.0.0<", svg)

    def test_labels(self):
        releases = [(tag, date(2026, 12, day)) for tag, day in
                    (("v1.0.0", 1), ("v1.0.1", 2), ("v1.1.0", 3), ("v1.1.1", 4), ("v2.0.0", 20))]
        self.assertEqual(label_order(releases), [4, 0, 2, 3, 1])  # Latest, first, minor bump, patches
        placed = place_labels(releases, TODAY, 365)
        self.assertIn(4, placed)
        self.assertIn(0, placed)
        for tier in {t for _, t in placed.values()}:  # No two labels overlap on the same tier
            spans = sorted(x for x, t in placed.values() if t == tier)
            self.assertTrue(all(b - a >= 6 * 9 * 0.6 for a, b in zip(spans, spans[1:])))

    def test_radio(self):
        events = [["2026-12-21", "RELEASE", "Jarjarbin06/Lib", "v1"], ["2026-12-21", "PUSH", "Jarjarbin06/Lib", "1 commit"],
                  ["2026-12-20", "PR", "someone/else", "#3 Fix"]]
        self.assertEqual(len(transmissions(events)), 2)
        svg = radio_svg(events, CONFIG, "dark")
        self.assertIn("v1 · 1 commit", svg)
        self.assertIn("someone/else", svg)
        self.assertIsNone(radio_svg([], CONFIG, "dark"))

    def test_board_ci_lights(self):
        svg = board_svg(self.items, CONFIG, "dark")
        self.assertIn(">PASSED<", svg)
        self.assertIn(">NO CI<", svg)

    def test_kit_usage(self):
        used = usage(self.items)["Jarjarbin06/Kit"]
        self.assertEqual(used, {None: 2, "Kit:Log": 2, "Kit:Time": 1})
        svg = rack_svg(self.items[0], CONFIG, "dark", used)
        self.assertIn("USED BY 2 PROJECTS", svg)
        self.assertIn("×1</text>", svg)

    def test_markdown(self):
        self.assertEqual(panel_markdown("x", "X", False), "")
        self.assertEqual(pair_markdown([("a", "A", False), ("b", "B", False)]), "")
        self.assertEqual(pair_markdown([("a", "A", True), ("b", "B", False)]).count("<picture>"), 1)


if __name__ == "__main__":
    unittest.main()
