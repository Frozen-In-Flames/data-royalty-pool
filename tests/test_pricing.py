"""Tiered metered pricing: every row's price recomputes
from the row alone, and a buyer's invoice equals the sum of
its rows exactly."""

import unittest
from decimal import Decimal, ROUND_HALF_UP

from data_royalty_pool import catalog
from data_royalty_pool.fund import CENT
from tests.helpers import make_engine, add_participant


def recompute_price(row):
    """The pricing formula, written from the specification:
    base query fee plus, per participant reached and category
    touched, reach fee x tier multiplier x volume reached."""
    total = Decimal(row["base_fee"])
    for entry in row["entries"]:
        for code, volume in entry["categories"].items():
            total += (
                Decimal(row["reach_fee"])
                * catalog.get(code).tier_multiplier
                * Decimal(volume)
            )
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


class TestPricing(unittest.TestCase):
    def setUp(self):
        self.engine = make_engine()
        self.engine.registry.add_buyer("BUYER-1", "Synthetic Buyer 1")
        self.engine.registry.add_buyer("BUYER-2", "Synthetic Buyer 2")
        add_participant(self.engine, "T1", {"A": 100, "B": 50})
        add_participant(self.engine, "T2", {"F": 200, "I": 80})
        add_participant(self.engine, "T3", {"A": 30, "F": 400})
        reach = [
            ("T1", ["A", "B"]),
            ("T2", ["F", "I"]),
            ("T3", ["A", "F"]),
        ]
        self.engine.process_access(0, "BUYER-1", "ads", reach,
                                   idempotency_key="p-1")
        self.engine.process_access(0, "BUYER-2", "ads", reach,
                                   idempotency_key="p-2")
        self.engine.process_access(1, "BUYER-1", "ads", reach,
                                   idempotency_key="p-3")

    def test_every_row_price_recomputes_from_the_row(self):
        for row in self.engine.ledger.rows:
            self.assertEqual(Decimal(row["price"]), recompute_price(row))

    def test_hand_computed_price(self):
        # base 2.00; T1: 0.01 x (1.00x100 + 1.40x50) = 1.70
        # T2: 0.01 x (0.60x200 + 1.20x80) = 2.16
        # T3: 0.01 x (1.00x30 + 0.60x400) = 2.70 ; total 8.56
        row = self.engine.ledger.rows[0]
        self.assertEqual(Decimal(row["price"]), Decimal("8.56"))

    def test_invoice_equals_recomputed_sum(self):
        for buyer_id in ("BUYER-1", "BUYER-2"):
            rows = self.engine.ledger.rows_for_buyer(buyer_id)
            expected = sum(
                (recompute_price(r) for r in rows), Decimal("0"))
            self.assertEqual(
                self.engine.ledger.invoice_total(buyer_id), expected)


if __name__ == "__main__":
    unittest.main()
