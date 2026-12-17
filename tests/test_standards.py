import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from metadata import STATES  # noqa: E402
from standards import reference_for, standards_pages, standards_panels  # noqa: E402

PROFILE = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))
STANDARDS = tomllib.loads((ROOT / "standards.toml").read_text(encoding="utf-8"))
PAGES = STANDARDS["pages"]


class StandardsTest(unittest.TestCase):
    def test_every_page_has_its_panels(self):
        files = standards_panels(PROFILE, STANDARDS)
        for mode in ("dark", "light"):
            for page in PAGES:
                for panel in ("header", "rules", "reference"):
                    self.assertIn(f'{page["id"]}-{panel}-{mode}.svg', files)
            self.assertIn(f"snippets-{mode}.svg", files)
            self.assertIn(f"nav-profile-{mode}.svg", files)
        self.assertEqual(files, standards_panels(PROFILE, STANDARDS))

    def test_states_match_the_parser(self):
        page = next(p for p in PAGES if p["id"] == "status_and_versioning")
        self.assertEqual(sorted(s["name"] for s in page["states"]), sorted(STATES))
        svg = standards_panels(PROFILE, STANDARDS)["status_and_versioning-reference-dark.svg"]
        for remark in ("ON TIME", "BOARDING", "CANCELLED"):
            self.assertIn(remark, svg)

    def test_markdown(self):
        pages = standards_pages(STANDARDS)
        self.assertEqual(sorted(pages), sorted(f'{p["id"]}.md' for p in PAGES))
        for page in PAGES:
            markdown = pages[f'{page["id"]}.md']
            self.assertIn(f'srcset="../assets/standards/{page["id"]}-header-light.svg"', markdown)
            self.assertNotIn(f'href="{page["id"]}.md"', markdown)  # No button to the page itself
            self.assertIn('href="../README.md"', markdown)
            for snippet in page.get("snippets", []):
                self.assertIn(snippet["code"], markdown)
            self.assertIsNotNone(reference_for(page))

    def test_documentation_standard_is_gone(self):
        self.assertFalse((ROOT / "standards" / "documentation.md").exists())
        self.assertNotIn("documentation.md", (ROOT / "profile.toml").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
