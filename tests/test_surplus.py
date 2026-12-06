"""Surplus contributions: the second contribution source.

The provenance gate (attested mints, unattested mints zero,
revoked attestation stops minting), minting at NAV under the
same split as data events, canary exclusion, and the
separation of patronage and yield when the new source flows
through the same fund. Plus the scenario-level surplus
cases: the climber's delivery and the unattested declarant.
"""

import unittest
from decimal import Decimal, ROUND_DOWN

from data_royalty_pool import quantize
from data_royalty_pool.engine import EngineError
from data_royalty_pool.reporting import disclosure_export
from data_royalty_pool.scenario import run_scenario
from tests.helpers import make_engine, add_participant


def engine_with_surplus(**config):
    engine = make_engine(**config)
    add_participant(engine, "S1", {"A": 10})
    return engine


class TestSurplusGate(unittest.TestCase):
    def test_attested_surplus_mints_units_at_nav(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        receipt = engine.contribute_surplus(0, "S1", Decimal("1000"))
        self.assertTrue(receipt["minted"])
        # Genesis NAV is 1.00, so 1000 mints 1000 units in
        # total: the band (0.15) to the platform, the rest to
        # the contributor.
        self.assertEqual(Decimal(receipt["nav"]), Decimal("1.00"))
        self.assertEqual(Decimal(receipt["units_minted"]),
                         Decimal("850"))
        self.assertEqual(Decimal(receipt["platform_units"]),
                         Decimal("150"))
        self.assertEqual(engine.units.balance("S1"), Decimal("850"))
        self.assertEqual(engine.fund.value, Decimal("1000"))
        self.assertEqual(engine.surplus_total, Decimal("1000"))

    def test_unattested_surplus_mints_zero(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=False)
        receipt = engine.contribute_surplus(0, "S1", Decimal("1000"))
        self.assertFalse(receipt["minted"])
        self.assertEqual(receipt["reason"], "unattested")
        self.assertEqual(Decimal(receipt["units_minted"]), Decimal("0"))
        self.assertEqual(engine.units.balance("S1"), Decimal("0"))
        self.assertEqual(engine.fund.value, Decimal("0"))
        self.assertEqual(engine.surplus_total, Decimal("0"))

    def test_no_declaration_mints_zero(self):
        engine = engine_with_surplus()
        receipt = engine.contribute_surplus(0, "S1", Decimal("1000"))
        self.assertFalse(receipt["minted"])
        self.assertEqual(receipt["reason"], "no_declaration")
        self.assertEqual(engine.units.total_units(), Decimal("0"))

    def test_attestation_after_declaration_enables_minting(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=False)
        refused = engine.contribute_surplus(0, "S1", Decimal("500"))
        self.assertFalse(refused["minted"])
        engine.registry.attest_surplus("S1", 1)
        accepted = engine.contribute_surplus(1, "S1", Decimal("500"))
        self.assertTrue(accepted["minted"])
        self.assertEqual(engine.units.balance("S1"), Decimal("425"))

    def test_revoked_attestation_stops_surplus_minting(self):
        # The negative control: the surplus source obeys the
        # same revocation rule as the data source. Minting
        # stops from the revocation month; what accrued stays.
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        first = engine.contribute_surplus(0, "S1", Decimal("1000"))
        self.assertTrue(first["minted"])
        engine.registry.revoke_surplus_attestation("S1", 1)
        refused = engine.contribute_surplus(1, "S1", Decimal("1000"))
        self.assertFalse(refused["minted"])
        self.assertEqual(refused["reason"], "attestation_revoked")
        later = engine.contribute_surplus(2, "S1", Decimal("1000"))
        self.assertFalse(later["minted"])
        self.assertEqual(engine.units.balance("S1"), Decimal("850"))
        self.assertEqual(engine.surplus_total, Decimal("1000"))

    def test_canary_surplus_mints_zero(self):
        engine = make_engine()
        add_participant(engine, "C1", {"A": 10}, canary=True)
        engine.registry.declare_surplus(
            "C1", Decimal("12000"), 0, attested=True)
        receipt = engine.contribute_surplus(0, "C1", Decimal("1000"))
        self.assertFalse(receipt["minted"])
        self.assertEqual(receipt["reason"], "canary")
        self.assertEqual(engine.units.total_units(), Decimal("0"))

    def test_nonpositive_and_unknown_rejected(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        with self.assertRaises(EngineError):
            engine.contribute_surplus(0, "S1", Decimal("0"))
        with self.assertRaises(EngineError):
            engine.contribute_surplus(0, "S1", Decimal("-5"))
        with self.assertRaises(EngineError):
            engine.contribute_surplus(0, "NOPE", Decimal("5"))


class TestSurplusMinting(unittest.TestCase):
    def test_mint_at_later_nav_does_not_dilute(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        engine.contribute_surplus(0, "S1", Decimal("1000"))
        engine.month_tick(1)
        # Growth accrued on the principal, so NAV is above
        # genesis and the same cash mints fewer units.
        nav = engine.nav()
        self.assertGreater(nav, Decimal("1.00"))
        receipt = engine.contribute_surplus(2, "S1", Decimal("1020"))
        expected_total = (Decimal("1020") / nav).quantize(
            quantize.UNIT_QUANTUM, rounding=ROUND_DOWN)
        minted_total = (
            Decimal(receipt["units_minted"])
            + Decimal(receipt["platform_units"])
        )
        reserve = engine.units.balance("rounding_reserve")
        self.assertEqual(minted_total + reserve, expected_total)
        self.assertTrue(engine.reconcile()["clean"])

    def test_split_sums_exactly_with_dust(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        engine.contribute_surplus(0, "S1", Decimal("1000"))
        engine.month_tick(1)
        nav = engine.nav()
        before = engine.units.total_units()
        amount = Decimal("333.33")
        engine.contribute_surplus(2, "S1", amount)
        expected = (amount / nav).quantize(
            quantize.UNIT_QUANTUM, rounding=ROUND_DOWN)
        self.assertEqual(engine.units.total_units() - before, expected)
        self.assertEqual(
            engine.fund.cumulative_collections,
            Decimal("1000") + amount,
        )


class TestSurplusPoolSeparation(unittest.TestCase):
    def test_patronage_and_yield_tracked_with_surplus_source(self):
        engine = engine_with_surplus()
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        engine.contribute_surplus(0, "S1", Decimal("1000"))
        summary = engine.month_tick(1)
        fund = engine.fund
        # Collections from surplus are patronage; the month's
        # accrual is yield; the two pools still sum to value
        # and the accounts reconcile.
        self.assertEqual(fund.cumulative_collections, Decimal("1000"))
        self.assertGreater(fund.yield_pool, Decimal("0"))
        self.assertEqual(
            fund.patronage_pool + fund.yield_pool, fund.value)
        self.assertTrue(summary["reconciliation_clean"])
        self.assertEqual(
            Decimal(summary["surplus_contributions"]), Decimal("0"))
        disclosure = disclosure_export(engine)
        sources = disclosure["contribution_sources"]
        self.assertEqual(
            Decimal(sources["surplus_contributions"]), Decimal("1000"))
        self.assertEqual(
            Decimal(sources["licensing_collections"]), Decimal("0"))
        self.assertEqual(
            Decimal(disclosure["total_collections"]), Decimal("1000"))
        self.assertEqual(disclosure["surplus"]["contributors"], 1)

    def test_sources_sum_to_total_collections_when_mixed(self):
        engine = make_engine()
        engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(engine, "S1", {"A": 10})
        add_participant(engine, "S2", {"A": 10})
        engine.registry.declare_surplus(
            "S1", Decimal("12000"), 0, attested=True)
        engine.process_access(
            0, "B1", "ads", [("S1", ["A"]), ("S2", ["A"])],
            idempotency_key="mix-1")
        engine.contribute_surplus(0, "S1", Decimal("1000"))
        disclosure = disclosure_export(engine)
        sources = disclosure["contribution_sources"]
        self.assertEqual(
            Decimal(sources["licensing_collections"])
            + Decimal(sources["surplus_contributions"]),
            Decimal(disclosure["total_collections"]),
        )
        self.assertGreater(
            Decimal(sources["licensing_collections"]), Decimal("0"))
        self.assertEqual(
            Decimal(sources["surplus_contributions"]), Decimal("1000"))


class TestScenarioSurplusCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = run_scenario()

    def test_surplus_climb_case(self):
        case = self.record["cases"]["surplus_climb"]
        self.assertEqual(case["participant_id"], "P55")
        self.assertEqual(case["start_rung"], 2)
        self.assertEqual(case["end_rung"], 3)
        self.assertTrue(case["delivered"])
        self.assertEqual(case["rungs_climbed"], 1)

    def test_surplus_unattested_case(self):
        case = self.record["cases"]["surplus_unattested"]
        self.assertEqual(case["contributions_attempted"], 12)
        self.assertEqual(case["contributions_minted"], 0)
        self.assertEqual(Decimal(case["surplus_units_minted"]),
                         Decimal("0"))
        # The gate is per source: the same participant's
        # attested data minted normally all year.
        self.assertGreater(
            Decimal(case["data_units_minted_total"]), Decimal("0"))

    def test_record_separates_contribution_sources(self):
        fund = self.record["fund"]
        self.assertGreater(Decimal(fund["surplus_contributions"]),
                           Decimal("0"))
        self.assertEqual(
            Decimal(fund["licensing_collections"])
            + Decimal(fund["surplus_contributions"]),
            Decimal(fund["collections"]),
        )
        disclosure = self.record["disclosure"]
        self.assertEqual(
            Decimal(
                disclosure["contribution_sources"]
                ["surplus_contributions"]),
            Decimal(fund["surplus_contributions"]),
        )

    def test_ladder_record_has_cohorts_and_deliveries(self):
        ladder_record = self.record["ladder"]
        self.assertEqual(len(ladder_record["bands"]), 7)
        self.assertGreaterEqual(ladder_record["delivered_count"], 1)
        rungs = {c["rung"] for c in ladder_record["cohorts"]}
        self.assertIn(3, rungs)


if __name__ == "__main__":
    unittest.main()
