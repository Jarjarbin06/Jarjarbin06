import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from extra import PANELS, extra_markdown, extra_panels, extra_theme  # noqa: E402

PROFILE = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
EXTRA = tomllib.loads((ROOT / "extra.toml").read_text(encoding="utf-8"))


class ExtraConfigTest(unittest.TestCase):
    def test_lists_are_at_the_root(self):
        # Keys written after a [table] header belong to that table: the lists must stay above them
        for key in ("skills", "learning", "focus", "projects", "communities", "games", "setup", "stats", "timeline",
                    "achievements", "feeds"):
            self.assertTrue(EXTRA.get(key), key)

    def test_theme_uses_the_picture_orange(self):
        dark = extra_theme(PROFILE, EXTRA, "dark")
        self.assertEqual(dark["orange"], EXTRA["theme"]["dark"]["orange"])
        self.assertEqual(dark["bg"], PROFILE["theme"]["dark"]["bg"])  # Not overridden: inherited
        self.assertNotEqual(dark["orange"], PROFILE["theme"]["dark"]["orange"])


class ExtraPanelsTest(unittest.TestCase):
    def test_every_panel_in_both_themes(self):
        files = extra_panels(PROFILE, EXTRA)
        for mode in ("dark", "light"):
            for name, _, _ in PANELS:
                self.assertIn(f"{name}-{mode}.svg", files)
            self.assertIn(f"feeds-{mode}.svg", files)
            self.assertIn(f"back-{mode}.svg", files)
        self.assertEqual(files, extra_panels(PROFILE, EXTRA))

    def test_content_reaches_the_panels(self):
        files = extra_panels(PROFILE, EXTRA)
        self.assertIn(EXTRA["games"][0]["name"], files["games-dark.svg"])
        self.assertIn(EXTRA["communities"][0]["role"], files["communities-dark.svg"])
        self.assertIn("DEVELOPMENT (PRIVATE)", files["projects-dark.svg"])
        self.assertIn(EXTRA["theme"]["dark"]["orange"], files["skills-dark.svg"])

    def test_markdown(self):
        markdown = extra_markdown(EXTRA)
        for name, _, _ in PANELS:
            self.assertIn(f'srcset="assets/extra/{name}-light.svg"', markdown)
        for feed in EXTRA["feeds"]:
            self.assertIn(feed["image"], markdown)
        self.assertIn('<a href="README.md">', markdown)
        self.assertNotIn("\n#", markdown)


if __name__ == "__main__":
    unittest.main()
