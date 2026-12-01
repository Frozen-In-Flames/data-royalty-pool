"""The fund: double-entry accounts, the patronage and yield
pools, pro-rata payout composition, reconciliation, and the
money conservation identity."""

import unittest
from decimal import Decimal

from data_royalty_pool.fund import Fund, FundError
from data_royalty_pool.quantize import UnitLedger


def funded_fund():
    """A fund with 400 collected, 400 units out, then growth."""
    fund = Fund()
    units = UnitLedger()
    fund.collect(Decimal("400.00"), 0)
    units.mint("U1", Decimal("300"), 0, "setup")
    units.mint("U2", Decimal("100"), 0, "setup")
    return fund, units


class TestReconciliation(unittest.TestCase):
    def test_clean_after_every_operation(self):
        fund, units = funded_fund()
        self.assertTrue(fund.reconcile(units, "platform")["clean"])
        fund.sweep_to_custody(0)
        self.assertTrue(fund.reconcile(units, "platform")["clean"])
        growth = fund.accrue_growth(Decimal("0.25"), 1)
        self.assertEqual(growth, Decimal("100.00"))
        self.assertTrue(fund.reconcile(units, "platform")["clean"])
        fund.pay_distribution(Decimal("75.00"), 1)
        # Retire the units the payment buys out at NAV 1.25.
        units.retire("U1", Decimal("60"), 1, "test")
        report = fund.reconcile(units, "platform")
        self.assertTrue(report["clean"], report)
        self.assertEqual(Decimal(report["pools_residual"]), Decimal("0"))

    def test_money_identity(self):
        fund, units = funded_fund()
        fund.accrue_growth(Decimal("0.25"), 1)
        fund.pay_distribution(Decimal("75.00"), 1)
        identity = (
            fund.cumulative_collections
            + fund.cumulative_growth
            - fund.cumulative_distributions
            - fund.cumulative_settlements
        )
        self.assertEqual(fund.value, identity)
        self.assertEqual(fund.value, Decimal("425.00"))


class TestPools(unittest.TestCase):
    def test_pools_track_sources(self):
        fund, _units = funded_fund()
        self.assertEqual(fund.patronage_pool, Decimal("400.00"))
        self.assertEqual(fund.yield_pool, Decimal("0"))
        fund.accrue_growth(Decimal("0.25"), 1)
        self.assertEqual(fund.yield_pool, Decimal("100.00"))
        self.assertEqual(
            fund.patronage_pool + fund.yield_pool, fund.value)

    def test_distribution_composition_is_pro_rata(self):
        fund, _units = funded_fund()
        fund.accrue_growth(Decimal("0.25"), 1)
        # Before: value 500, patronage 400, yield 100.
        # A 75.00 distribution: patronage part is
        # floor(75 x 400 / 500) = 60.00, yield part 15.00.
        expected_patronage = (Decimal("75.00") * Decimal("400.00")
                              / Decimal("500.00")).quantize(
                                  Decimal("0.01"))
        patronage_part, yield_part = fund.pay_distribution(
            Decimal("75.00"), 1)
        self.assertEqual(patronage_part, expected_patronage)
        self.assertEqual(patronage_part, Decimal("60.00"))
        self.assertEqual(yield_part, Decimal("15.00"))
        self.assertEqual(fund.patronage_pool, Decimal("340.00"))
        self.assertEqual(fund.yield_pool, Decimal("85.00"))
        self.assertEqual(
            fund.patronage_pool + fund.yield_pool, fund.value)

    def test_reconciliation_shows_the_split(self):
        fund, units = funded_fund()
        fund.accrue_growth(Decimal("0.25"), 1)
        report = fund.reconcile(units, "platform")
        self.assertEqual(
            Decimal(report["licensing_patronage_pool"]), Decimal("400.00"))
        self.assertEqual(
            Decimal(report["treasury_yield_pool"]), Decimal("100.00"))

    def test_distribution_capped_by_yield_pool(self):
        fund, _units = funded_fund()
        with self.assertRaises(FundError):
            fund.pay_distribution(Decimal("1.00"), 0)

    def test_settlement_composition(self):
        fund = Fund()
        fund.collect(Decimal("100.00"), 0)
        patronage_part, yield_part = fund.pay_settlement(
            Decimal("10.00"), 1)
        self.assertEqual(patronage_part, Decimal("10.00"))
        self.assertEqual(yield_part, Decimal("0"))
        self.assertEqual(fund.patronage_pool, Decimal("90.00"))
        self.assertEqual(fund.cumulative_settlements, Decimal("10.00"))


if __name__ == "__main__":
    unittest.main()
