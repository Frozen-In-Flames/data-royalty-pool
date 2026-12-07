"""Copy-to-engine consistency for the freshness contract.

The engine governs the freshness rule: verified volume
holds full weight inside the full-weight window (90 logical
days: FULL_WEIGHT_WINDOW_MONTHS at 30 days per logical
month) and decays by half-life after the window ends, with
the half-life taken from EngineConfig. User-facing copy
once described a gradual taper across the first 90 days and
showed a 94 percent freshness figure; neither exists in the
engine. These tests extract the numbers the copy states,
in the README, in the generated demo, and in the
participant UX specification when it is present beside the
repository, and assert they equal the engine parameters,
so the copy and the engine cannot silently diverge again.
"""

import re
import unittest
from decimal import Decimal
from pathlib import Path

from data_royalty_pool import quantize
from data_royalty_pool.engine import EngineConfig

ROOT = Path(__file__).resolve().parent.parent
DAYS_PER_LOGICAL_MONTH = 30

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12,
}

UX_SPEC = (
    ROOT.parent / "research" / "data-royalty-pool"
    / "participant_onboarding_consent_grant_revocation_ux_specification.md"
)


def _as_int(token):
    token = token.lower()
    if token.isdigit():
        return int(token)
    return NUMBER_WORDS[token]


def _plateau_days(text):
    """Every day count the text states, as integers."""
    return [
        int(m.group(1))
        for m in re.finditer(r"(\d+)\s+(?:logical\s+)?days", text)
    ]


def _half_life_months(text):
    """Every half-life the text states, in months."""
    found = []
    for pattern in (
        r"(\w+)[ -]month half-life",
        r"halves every (\w+) months",
        r"halving every (\w+) months",
    ):
        for m in re.finditer(pattern, text):
            found.append(_as_int(m.group(1)))
    return found


class TestFreshnessCopyMatchesEngine(unittest.TestCase):
    """Stated copy numbers equal the engine parameters."""

    def setUp(self):
        self.plateau_days = (
            quantize.FULL_WEIGHT_WINDOW_MONTHS
            * DAYS_PER_LOGICAL_MONTH
        )
        self.half_life = EngineConfig().half_life_months

    def test_engine_parameters_are_the_stated_contract(self):
        # The constants the copy is checked against, anchored
        # to the function's actual behavior: factor exactly 1
        # at the end of the window, exactly 0.5 one half-life
        # after it, exactly 0.25 two half-lives after it.
        window = quantize.FULL_WEIGHT_WINDOW_MONTHS
        self.assertEqual(self.plateau_days, 90)
        self.assertEqual(self.half_life, 6)
        self.assertEqual(
            quantize.recency_factor(window, self.half_life),
            Decimal("1"),
        )
        self.assertEqual(
            quantize.recency_factor(
                window + self.half_life, self.half_life
            ),
            Decimal("0.5"),
        )
        self.assertEqual(
            quantize.recency_factor(
                window + 2 * self.half_life, self.half_life
            ),
            Decimal("0.25"),
        )

    def test_readme_freshness_numbers_match_engine(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        bullet = readme.split("- `quantize.py`", 1)[1].split(
            "- `fund.py`", 1
        )[0]
        plateaus = _plateau_days(bullet)
        self.assertTrue(plateaus, "README states no plateau")
        for days in plateaus:
            self.assertEqual(days, self.plateau_days)
        half_lives = _half_life_months(bullet)
        self.assertTrue(half_lives, "README states no half-life")
        for months in half_lives:
            self.assertEqual(months, self.half_life)

    def test_demo_freshness_numbers_match_engine(self):
        demo = (ROOT / "docs" / "index.html").read_text(
            encoding="utf-8"
        )
        case = demo.split("<strong>Freshness.</strong>", 1)[1]
        case = case.split("</div>", 1)[0]
        plateaus = _plateau_days(case)
        self.assertTrue(plateaus, "demo states no plateau")
        for days in plateaus:
            self.assertEqual(days, self.plateau_days)
        half_lives = _half_life_months(case)
        self.assertTrue(half_lives, "demo states no half-life")
        for months in half_lives:
            self.assertEqual(months, self.half_life)

    def test_ux_spec_freshness_copy_matches_engine(self):
        if not UX_SPEC.exists():
            self.skipTest(
                "participant UX specification not present "
                "beside this checkout"
            )
        spec = UX_SPEC.read_text(encoding="utf-8")
        self.assertNotIn("94%", spec)
        self.assertNotIn("gradual", spec.lower())
        banner = next(
            line for line in spec.splitlines()
            if "How Freshness Keeps Your Units Growing" in line
        )
        plateaus = _plateau_days(banner)
        self.assertTrue(plateaus, "UX banner states no plateau")
        for days in plateaus:
            self.assertEqual(days, self.plateau_days)
        half_lives = _half_life_months(banner)
        self.assertTrue(half_lives, "UX banner states no half-life")
        for months in half_lives:
            self.assertEqual(months, self.half_life)
        dashboard = next(
            line for line in spec.splitlines()
            if "Data Freshness:" in line
        )
        shown = re.search(r"`(\d+)%`", dashboard)
        self.assertIsNotNone(shown)
        self.assertEqual(int(shown.group(1)), 100)


if __name__ == "__main__":
    unittest.main()
