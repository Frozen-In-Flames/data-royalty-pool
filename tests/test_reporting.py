"""Reporting: the disclosure export reconciles with the
ledger it is computed from, and the canary report attributes
events to buyers."""

import unittest
from decimal import Decimal

from data_royalty_pool import catalog, reporting
from tests.helpers import make_engine, add_participant


def recompute_category_revenue(rows):
    """Category revenue and event counts, recomputed from the
    ledger rows by the pricing formula."""
    revenue = {}
    events = {}
    for row in rows:
        touched = set()
        for entry in row["entries"]:
            for code, volume in entry["categories"].items():
                touched.add(code)
                part = (
                    Decimal(row["reach_fee"])
                    * catalog.get(code).tier_multiplier
                    * Decimal(volume)
                )
                revenue[code] = revenue.get(code, Decimal("0")) + part
        for code in touched:
            events[code] = events.get(code, 0) + 1
    return revenue, events


class TestDisclosureExport(unittest.TestCase):
    def setUp(self):
        self.engine = make_engine()
        self.engine.registry.add_buyer("B1", "Synthetic Buyer 1")
        self.engine.registry.add_buyer("B2", "Synthetic Buyer 2")
        add_participant(self.engine, "T1", {"A": 100, "F": 50})
        add_participant(self.engine, "T2", {"F": 200})
        add_participant(self.engine, "T3", {"B": 80})
        reach = [("T1", ["A", "F"]), ("T2", ["F"]), ("T3", ["B"])]
        self.engine.process_access(0, "B1", "ads", reach,
                                   idempotency_key="r-1")
        self.engine.process_access(0, "B2", "ads", reach,
                                   idempotency_key="r-2")
        self.engine.registry.revoke("T1", "A", "ads", 1, source="drop")
        self.engine.registry.revoke("T1", "F", "ads", 1, source="gpc")
        self.engine.registry.revoke("T3", "B", "ads", 1, source="drop")
        self.export = reporting.disclosure_export(self.engine)

    def test_buyer_totals_equal_ledger_invoices(self):
        buyers = {b["buyer_id"]: b for b in self.export["buyers"]}
        for buyer_id in ("B1", "B2"):
            self.assertEqual(
                Decimal(buyers[buyer_id]["total"]),
                self.engine.ledger.invoice_total(buyer_id),
            )
            self.assertEqual(buyers[buyer_id]["events"], 1)
        self.assertEqual(
            Decimal(self.export["total_collections"]),
            self.engine.fund.cumulative_collections,
        )

    def test_category_figures_recompute_from_rows(self):
        revenue, events = recompute_category_revenue(
            self.engine.ledger.rows)
        for code, bucket in self.export["categories_licensed"].items():
            self.assertEqual(Decimal(bucket["revenue"]), revenue[code])
            self.assertEqual(bucket["events"], events[code])
        base_total = sum(
            (Decimal(r["base_fee"]) for r in self.engine.ledger.rows),
            Decimal("0"),
        )
        self.assertEqual(
            Decimal(self.export["base_fees_total"]), base_total)

    def test_revocations_by_source(self):
        revocations = self.export["revocations"]
        self.assertEqual(revocations["by_source"], {"drop": 2, "gpc": 1})
        self.assertEqual(revocations["total"], 3)
        self.assertEqual(revocations["turnaround_months"], 0)

    def test_pools_and_reconciliation_reported(self):
        self.assertEqual(
            Decimal(self.export["pools"]["licensing_patronage_pool"]),
            self.engine.fund.patronage_pool,
        )
        self.assertTrue(self.export["reconciliation_clean"])
        self.assertIn("72", self.export["lease_policy"])


class TestCanaryReport(unittest.TestCase):
    def test_report_attributes_events_including_canaries(self):
        engine = make_engine()
        engine.registry.add_buyer("B1", "Synthetic Buyer")
        add_participant(engine, "CANARY-1", {"A": 50}, canary=True)
        add_participant(engine, "T1", {"A": 100})
        add_participant(engine, "T2", {"F": 100})
        engine.process_access(
            0, "B1", "ads",
            [("CANARY-1", ["A"]), ("T1", ["A"]), ("T2", ["F"])],
            idempotency_key="cr-1")
        engine.process_access(
            1, "B1", "ads",
            [("T1", ["A"]), ("T2", ["F"])],
            idempotency_key="cr-2")
        report = reporting.canary_report(engine)
        self.assertEqual(len(report), 1)
        entry = report[0]
        self.assertEqual(entry["seq"], 0)
        self.assertEqual(entry["buyer_id"], "B1")
        self.assertEqual(entry["canary_participants"], ["CANARY-1"])
        # And the canary holds nothing.
        self.assertEqual(engine.units.balance("CANARY-1"), Decimal("0"))


if __name__ == "__main__":
    unittest.main()
