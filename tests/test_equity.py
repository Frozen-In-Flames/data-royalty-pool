"""Sweat equity: the platform's units are its band fraction
of every mint, in the same unit ledger as participants'."""

import unittest
from decimal import Decimal

from tests.helpers import make_engine, add_participant


class TestBandShare(unittest.TestCase):
    def setUp(self):
        self.engine = make_engine()
        self.engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(self.engine, "T1", {"A": 100, "B": 40})
        add_participant(self.engine, "T2", {"F": 200})
        add_participant(self.engine, "T3", {"I": 90, "A": 25})
        reach = [("T1", ["A", "B"]), ("T2", ["F"]), ("T3", ["I", "A"])]
        for month in range(3):
            self.engine.process_access(
                month, "B1", "ads", reach,
                idempotency_key="eq-%d" % month)

    def test_platform_share_of_all_mints_is_the_band(self):
        units = self.engine.units
        platform = units.total_minted("platform")
        total = units.total_minted_all()
        self.assertGreater(platform, Decimal("0"))
        ratio = platform / total
        self.assertLess(abs(ratio - Decimal("0.15")), Decimal("0.000001"))

    def test_platform_units_live_in_the_same_ledger(self):
        records = [
            r for r in self.engine.units.records
            if r["holder_id"] == "platform"
        ]
        self.assertEqual(len(records), 3)
        self.assertTrue(all(r["kind"] == "mint" for r in records))
        self.assertTrue(
            all(r["ref"].startswith("event:") for r in records))


if __name__ == "__main__":
    unittest.main()
