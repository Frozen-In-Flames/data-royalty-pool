"""The proof scenario, end to end: the invariants the v1
proof obligation states, checked against the record the
scenario produces."""

import unittest
from decimal import Decimal

from data_royalty_pool.scenario import run_scenario


class TestScenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = run_scenario()

    def test_population_size(self):
        participants = self.record["participants"]
        self.assertEqual(len(participants), 58)
        canaries = [p for p in participants if p["canary"]]
        self.assertEqual(len(canaries), 2)
        for canary in canaries:
            self.assertEqual(Decimal(canary["units"]), Decimal("0"))

    def test_money_conservation_exact(self):
        fund = self.record["fund"]
        identity = (
            Decimal(fund["collections"])
            + Decimal(fund["growth"])
            - Decimal(fund["distributions"])
            - Decimal(fund["settlements"])
        )
        self.assertEqual(Decimal(fund["residual_value"]), identity)

    def test_reconciliation_clean_every_month(self):
        self.assertTrue(self.record["all_months_reconciled"])
        self.assertTrue(self.record["reconciliation"]["clean"])
        self.assertEqual(
            Decimal(self.record["reconciliation"]["pools_residual"]),
            Decimal("0"),
        )

    def test_ledger_chain_and_counts(self):
        self.assertTrue(self.record["ledger_chain_verified"])
        self.assertEqual(len(self.record["ledger"]), 40)
        for row in self.record["ledger"]:
            self.assertGreaterEqual(len(row["entries"]), 40)

    def test_platform_share_of_minted_is_the_band(self):
        # The band governs issuance: of all units ever minted,
        # the platform's fraction is the band, to quantization
        # dust. (Its share of units still outstanding drifts
        # below the band over time, because distributions
        # retire the platform's units while sub-floor holders
        # never retire theirs.)
        fund = self.record["fund"]
        share = Decimal(fund["platform_share_of_minted"])
        self.assertLess(abs(share - Decimal("0.15")), Decimal("0.0001"))
        outstanding = Decimal(fund["platform_share_of_units"])
        self.assertGreater(outstanding, Decimal("0.10"))
        self.assertLess(outstanding, Decimal("0.15"))

    def test_freshness_divergence(self):
        case = self.record["cases"]["freshness"]
        self.assertGreater(
            Decimal(case["refreshed_units"]), Decimal(case["stale_units"]))

    def test_revocation_cases(self):
        small = self.record["cases"]["revocation_small"]
        self.assertTrue(small["settled"])
        self.assertEqual(Decimal(small["units_end"]), Decimal("0"))
        self.assertGreater(Decimal(small["settlement_amount"]),
                           Decimal("0"))
        large = self.record["cases"]["revocation_large"]
        self.assertFalse(large["settled"])
        self.assertGreater(Decimal(large["units_retained"]), Decimal("0"))

    def test_attestation_case(self):
        case = self.record["cases"]["attestation"]
        self.assertEqual(Decimal(case["units_minted_month_1"]),
                         Decimal("0"))
        self.assertEqual(Decimal(case["units_minted_month_2"]),
                         Decimal("0"))
        self.assertGreater(Decimal(case["units_minted_month_4"]),
                           Decimal("0"))

    def test_compliance_hold_case(self):
        case = self.record["cases"]["compliance_hold"]
        self.assertGreaterEqual(case["held_count"], 1)
        self.assertGreater(Decimal(case["held_total"]), Decimal("0"))

    def test_idempotency_replay_case(self):
        case = self.record["cases"]["idempotency_replay"]
        self.assertTrue(case["replayed"])
        self.assertTrue(case["totals_unchanged"])

    def test_canary_report_nonempty(self):
        self.assertGreater(len(self.record["canary_report"]), 0)

    def test_disclosure_reconciles(self):
        disclosure = self.record["disclosure"]
        self.assertTrue(disclosure["reconciliation_clean"])
        self.assertEqual(
            Decimal(disclosure["total_collections"]),
            Decimal(self.record["fund"]["collections"]),
        )


if __name__ == "__main__":
    unittest.main()
