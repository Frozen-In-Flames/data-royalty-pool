"""Quantization: hand-computed mints, the rounding reserve,
the freshness contract, the provenance gate, canary weight
isolation, and mint-at-NAV non-dilution."""

import unittest
from decimal import Decimal, ROUND_DOWN

from data_royalty_pool import quantize
from data_royalty_pool.quantize import UNIT_QUANTUM
from tests.helpers import make_engine, add_participant, make_registry


def q8(value):
    return Decimal(value).quantize(UNIT_QUANTUM, rounding=ROUND_DOWN)


class TestHandComputedMint(unittest.TestCase):
    """Two participants, known weights, volumes, and price.

    T1: category A, 100 records. T2: category F, 200 records.
    Price = 2.00 + 0.01 x (1.00x100 + 0.60x200) = 4.20.
    Genesis NAV is 1.00, so the mint is 4.20 units: platform
    0.63 (band 0.15), participant pool 3.57 split by weights
    100 (1.00 x 100) and 160 (0.80 x 200).
    """

    def setUp(self):
        self.engine = make_engine()
        self.engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(self.engine, "T1", {"A": 100})
        add_participant(self.engine, "T2", {"F": 200})
        self.receipt = self.engine.process_access(
            0, "B1", "ads",
            [("T1", ["A"]), ("T2", ["F"])],
            idempotency_key="hand-1",
        )

    def test_price(self):
        self.assertEqual(Decimal(self.receipt["price"]), Decimal("4.20"))

    def test_units_match_hand_computation(self):
        pool = Decimal("3.57")
        self.assertEqual(
            self.engine.units.balance("T1"),
            q8(pool * Decimal(100) / Decimal(260)),
        )
        self.assertEqual(
            self.engine.units.balance("T2"),
            q8(pool * Decimal(160) / Decimal(260)),
        )
        self.assertEqual(
            self.engine.units.balance("platform"), Decimal("0.63"))

    def test_mint_conserves_exactly_with_reserve(self):
        minted = sum(
            (Decimal(r["units"]) for r in self.engine.units.records
             if r["kind"] == "mint" and r["ref"] == "event:0"),
            Decimal("0"),
        )
        self.assertEqual(minted, Decimal("4.20"))
        self.assertEqual(
            self.engine.units.balance("rounding_reserve"),
            Decimal("0.00000001"),
        )


class TestFreshnessContract(unittest.TestCase):
    """The recency factor: exactly 1 inside the 90 day
    full-weight window, decaying by half-life after it."""

    def setUp(self):
        self.registry = make_registry()
        self.registry.add_participant("P", "Synthetic P", age_years=30)
        self.registry.register_items(
            "P", "A", ["i%d" % i for i in range(100)], 0, attested=True)
        self.volume = self.registry.volume("P", "A")

    def effective(self, month):
        return quantize.effective_volume(self.volume, month, 6)

    def test_inside_window_is_full_weight(self):
        self.assertEqual(self.effective(0), Decimal("100"))
        self.assertEqual(self.effective(2), Decimal("100"))
        self.assertEqual(self.effective(3), Decimal("100"))

    def test_outside_window_decays_by_half_life(self):
        # 9 months after window start: (9 - 3) / 6 = 1 half-life.
        self.assertEqual(self.effective(9), Decimal("50"))
        # 15 months: two half-lives past the window.
        self.assertEqual(self.effective(15), Decimal("25"))

    def test_refresh_restarts_the_window(self):
        self.registry.refresh_volume("P", "A", 10)
        self.assertEqual(self.effective(12), Decimal("100"))
        self.assertEqual(self.effective(19), Decimal("50"))

    def test_attestation_restarts_the_window(self):
        registry = make_registry()
        registry.add_participant("Q", "Synthetic Q", age_years=30)
        registry.register_items(
            "Q", "A", ["i%d" % i for i in range(100)], 0, attested=False)
        volume = registry.volume("Q", "A")
        self.assertEqual(
            quantize.effective_volume(volume, 8, 6), Decimal("0"))
        registry.attest_volume("Q", "A", 6)
        self.assertEqual(
            quantize.effective_volume(volume, 8, 6), Decimal("100"))
        self.assertEqual(
            quantize.effective_volume(volume, 15, 6), Decimal("50"))


class TestStaleVsRefreshedMint(unittest.TestCase):
    def test_stale_mints_strictly_less_with_exact_ratio(self):
        engine = make_engine()
        engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(engine, "STALE", {"A": 100})
        add_participant(engine, "FRESH", {"A": 100})
        engine.registry.refresh_volume("FRESH", "A", 9)
        engine.process_access(
            9, "B1", "ads",
            [("STALE", ["A"]), ("FRESH", ["A"])],
            idempotency_key="fresh-1",
        )
        stale = engine.units.balance("STALE")
        fresh = engine.units.balance("FRESH")
        self.assertLess(stale, fresh)
        # Weights 50 and 100: the fresh participant mints
        # exactly twice the stale one.
        self.assertEqual(fresh, stale * 2)


class TestAttestationGate(unittest.TestCase):
    def test_unattested_mints_zero_then_normally_after(self):
        engine = make_engine()
        engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(engine, "UNVERIFIED", {"A": 100}, attested=False)
        add_participant(engine, "VERIFIED", {"A": 100})
        engine.process_access(
            0, "B1", "ads",
            [("UNVERIFIED", ["A"]), ("VERIFIED", ["A"])],
            idempotency_key="att-1",
        )
        self.assertEqual(engine.units.balance("UNVERIFIED"), Decimal("0"))
        self.assertEqual(
            engine.units.balance("VERIFIED"), Decimal("3.40"))
        engine.registry.attest_volume("UNVERIFIED", "A", 0)
        engine.process_access(
            1, "B1", "ads",
            [("UNVERIFIED", ["A"]), ("VERIFIED", ["A"])],
            idempotency_key="att-2",
        )
        self.assertEqual(
            engine.units.balance("UNVERIFIED"), Decimal("1.70"))


class TestCanaryIsolation(unittest.TestCase):
    """A canary in the reached set receives zero units, and
    NAV is identical to a twin engine where the canary is a
    normal participant: canaries never dilute."""

    def _engine(self, third_canary):
        engine = make_engine()
        engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(engine, "T1", {"A": 100})
        add_participant(engine, "T2", {"F": 200})
        add_participant(engine, "THIRD", {"A": 100}, canary=third_canary)
        engine.process_access(
            0, "B1", "ads",
            [("T1", ["A"]), ("T2", ["F"]), ("THIRD", ["A"])],
            idempotency_key="canary-1",
        )
        return engine

    def test_canary_balance_is_zero(self):
        engine = self._engine(third_canary=True)
        self.assertEqual(engine.units.balance("THIRD"), Decimal("0"))
        self.assertGreater(engine.units.balance("T1"), Decimal("0"))

    def test_nav_identical_with_and_without_canary(self):
        with_canary = self._engine(third_canary=True)
        without = self._engine(third_canary=False)
        self.assertGreater(without.units.balance("THIRD"), Decimal("0"))
        self.assertEqual(with_canary.nav(), without.nav())
        with_canary.month_tick(1)
        without.month_tick(1)
        self.assertEqual(with_canary.nav(), without.nav())


class TestNonDilution(unittest.TestCase):
    """Minting at NAV: a late event does not change an early
    participant's value (within unit quantization dust)."""

    def test_late_mint_preserves_early_value(self):
        engine = make_engine(payout_floor=Decimal("100000"))
        engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(engine, "EARLY", {"A": 100})
        add_participant(engine, "T2", {"F": 200})
        add_participant(engine, "LATE1", {"A": 50})
        add_participant(engine, "LATE2", {"F": 50})
        engine.process_access(
            0, "B1", "ads",
            [("EARLY", ["A"]), ("T2", ["F"])],
            idempotency_key="nd-1",
        )
        engine.month_tick(1)
        units_before = engine.units.balance("EARLY")
        value_before = units_before * engine.nav()
        engine.process_access(
            1, "B1", "ads",
            [("LATE1", ["A"]), ("LATE2", ["F"])],
            idempotency_key="nd-2",
        )
        self.assertEqual(engine.units.balance("EARLY"), units_before)
        value_after = engine.units.balance("EARLY") * engine.nav()
        self.assertLess(
            abs(value_after - value_before), Decimal("0.000001"))


if __name__ == "__main__":
    unittest.main()
