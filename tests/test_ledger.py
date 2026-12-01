"""Metering ledger: hash chain, pseudonymity, commitments,
lease metadata, invoice sums."""

import json
import unittest
from decimal import Decimal

from data_royalty_pool.ledger import Ledger
from tests.helpers import make_engine, add_participant


def build_engine_with_events():
    engine = make_engine()
    engine.registry.add_buyer("BUYER-1", "Synthetic Buyer")
    add_participant(engine, "PARTICIPANT-ALPHA", {"A": 100})
    add_participant(engine, "PARTICIPANT-BETA", {"F": 200})
    reach = [
        ("PARTICIPANT-ALPHA", ["A"]),
        ("PARTICIPANT-BETA", ["F"]),
    ]
    engine.process_access(0, "BUYER-1", "ads", reach,
                          idempotency_key="evt-1")
    engine.process_access(1, "BUYER-1", "ads", reach,
                          idempotency_key="evt-2")
    return engine


class TestHashChain(unittest.TestCase):
    def test_chain_verifies(self):
        engine = build_engine_with_events()
        self.assertTrue(engine.ledger.verify_chain())

    def test_tampering_breaks_the_chain(self):
        engine = build_engine_with_events()
        engine.ledger.rows[0]["price"] = "99999.99"
        self.assertFalse(engine.ledger.verify_chain())


class TestPseudonymity(unittest.TestCase):
    def test_no_raw_participant_id_in_serialized_rows(self):
        engine = build_engine_with_events()
        serialized = json.dumps(engine.ledger.serialized())
        self.assertNotIn("PARTICIPANT-ALPHA", serialized)
        self.assertNotIn("PARTICIPANT-BETA", serialized)

    def test_commitment_verification(self):
        engine = build_engine_with_events()
        registry = engine.registry
        row = engine.ledger.rows[0]
        commitments = {e["commitment"] for e in row["entries"]}
        own = registry.commitment("PARTICIPANT-ALPHA", 0)
        other = registry.commitment("PARTICIPANT-BETA", 0)
        stranger = registry.commitment("PARTICIPANT-GAMMA", 0)
        self.assertIn(own, commitments)
        self.assertTrue(registry.verify_commitment(
            "PARTICIPANT-ALPHA", 0, own))
        self.assertFalse(registry.verify_commitment(
            "PARTICIPANT-ALPHA", 0, other))
        self.assertFalse(registry.verify_commitment(
            "PARTICIPANT-ALPHA", 0, stranger))
        found = engine.ledger.find_commitment(own)
        self.assertEqual([r["seq"] for r in found], [0])

    def test_commitments_rotate_by_epoch(self):
        engine = build_engine_with_events()
        registry = engine.registry
        self.assertNotEqual(
            registry.commitment("PARTICIPANT-ALPHA", 0),
            registry.commitment("PARTICIPANT-ALPHA", 1),
        )


class TestRowMetadata(unittest.TestCase):
    def test_lease_ttl_recorded(self):
        engine = build_engine_with_events()
        for row in engine.ledger.rows:
            self.assertEqual(row["lease_ttl_hours"], 72)

    def test_idempotency_key_recorded(self):
        engine = build_engine_with_events()
        self.assertEqual(
            engine.ledger.rows[0]["idempotency_key"], "evt-1")
        self.assertIs(
            engine.ledger.find_by_key("evt-2"), engine.ledger.rows[1])


class TestInvoice(unittest.TestCase):
    def test_invoice_is_the_sum_of_row_prices(self):
        engine = build_engine_with_events()
        expected = sum(
            (Decimal(r["price"]) for r in engine.ledger.rows),
            Decimal("0"),
        )
        self.assertEqual(engine.ledger.invoice_total("BUYER-1"), expected)


if __name__ == "__main__":
    unittest.main()
