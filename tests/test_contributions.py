import sys
import tomllib
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from contributions import contributions_svg, month_labels, parse, streaks, weeks_of  # noqa: E402
from render import contributions_markdown  # noqa: E402

CONFIG = tomllib.loads((ROOT / "profile.toml").read_text(encoding="utf-8"))


def calendar(counts, start=date(2025, 12, 21)):
    days = [[(start + timedelta(i)).isoformat(), c, min(4, c)] for i, c in enumerate(counts)]
    return {"total": sum(counts), "days": days}


class ContributionsTest(unittest.TestCase):
    def test_no_calendar(self):
        self.assertIsNone(contributions_svg(None, CONFIG, "dark"))
        self.assertIsNone(contributions_svg({"total": 0, "days": []}, CONFIG, "light"))
        self.assertEqual(contributions_markdown(False), "")

    def test_streaks(self):
        days = parse(calendar([1, 1, 0, 2, 2, 2, 0, 1, 3, 0]))
        self.assertEqual(streaks(days), (3, 2))  # The empty last day does not break the current run
        self.assertEqual(streaks(parse(calendar([1, 0, 0]))), (1, 0))

    def test_weeks_start_on_sunday(self):
        weeks = weeks_of(parse(calendar([1] * 371)))  # 2025-12-21 is a Sunday
        self.assertEqual(len(weeks), 53)
        self.assertTrue(all(len(week) == 7 for week in weeks))
        partial = weeks_of(parse(calendar([1] * 10, start=date(2025, 12, 24))))
        self.assertEqual([len(w) for w in partial], [4, 6])

    def test_month_labels_skip_crowded_first_month(self):
        labels = month_labels(weeks_of(parse(calendar([0] * 371))))
        self.assertNotIn("DEC", list(labels.values())[:1])
        self.assertEqual(list(labels.values())[0], "JAN")
        self.assertEqual(len(labels), 12)

    def test_panel(self):
        for mode in ("dark", "light"):
            svg = contributions_svg(calendar([0, 3, 5] * 120), CONFIG, mode)
            self.assertIn("960 CONTRIBUTIONS", svg)
            self.assertIn("<title>5 contributions on", svg)
            self.assertEqual(svg, contributions_svg(calendar([0, 3, 5] * 120), CONFIG, mode))


if __name__ == "__main__":
    unittest.main()


class ExtrasTest(unittest.TestCase):
    def test_monthly_and_weekdays(self):
        from contributions import monthly, weekdays
        days = parse(calendar([1] * 14, start=date(2026, 1, 25)))  # Sunday 25 Jan to Saturday 7 Feb
        self.assertEqual(monthly(days), [("JAN", 7), ("FEB", 7)])
        self.assertEqual(weekdays(days), [2] * 7)
