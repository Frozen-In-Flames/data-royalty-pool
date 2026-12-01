"""Engine gates: idempotency, the cohort floor, the
differencing guard, the per-buyer epoch budget, and the
category scope rejection."""

import unittest
from decimal import Decimal

from data_royalty_pool.engine import EngineError
from tests.helpers import make_engine, add_participant


def engine_with_participants(count=8, **config):
    engine = make_engine(**config)
    engine.registry.add_buyer("B1", "Synthetic Buyer")
    for n in range(1, count + 1):
        add_participant(engine, "T%d" % n, {"A": 10})
    return engine


def reach(*pids):
    return [(pid, ["A"]) for pid in pids]


class TestIdempotency(unittest.TestCase):
    def test_replay_is_a_no_op(self):
        engine = engine_with_participants()
        first = engine.process_access(
            0, "B1", "ads", reach("T1", "T2"), idempotency_key="dup-1")
        snapshot = (
            engine.units.total_units(),
            engine.fund.value,
            engine.ledger.invoice_total("B1"),
            len(engine.ledger),
        )
        second = engine.process_access(
            0, "B1", "ads", reach("T1", "T2"), idempotency_key="dup-1")
        self.assertFalse(first["replayed"])
        self.assertTrue(second["replayed"])
        self.assertEqual(second["seq"], first["seq"])
        self.assertEqual(
            snapshot,
            (
                engine.units.total_units(),
                engine.fund.value,
                engine.ledger.invoice_total("B1"),
                len(engine.ledger),
            ),
        )

    def test_derived_key_replay_is_a_no_op(self):
        engine = engine_with_participants()
        engine.process_access(0, "B1", "ads", reach("T1", "T2"))
        rows = len(engine.ledger)
        receipt = engine.process_access(0, "B1", "ads", reach("T1", "T2"))
        self.assertTrue(receipt["replayed"])
        self.assertEqual(len(engine.ledger), rows)


class TestCohortFloor(unittest.TestCase):
    def test_below_floor_rejected_without_a_trace(self):
        engine = engine_with_participants(min_cohort_size=3)
        with self.assertRaises(EngineError) as caught:
            engine.process_access(
                0, "B1", "ads", reach("T1", "T2"), idempotency_key="c-1")
        self.assertIn("minimum cohort size", str(caught.exception))
        self.assertEqual(len(engine.ledger), 0)
        self.assertEqual(engine.fund.value, Decimal("0"))
        self.assertEqual(engine.units.total_units(), Decimal("0"))


class TestDifferencingGuard(unittest.TestCase):
    def setUp(self):
        self.engine = engine_with_participants(min_cohort_size=3)

    def test_near_identical_second_cohort_rejected(self):
        self.engine.process_access(
            0, "B1", "ads", reach("T1", "T2", "T3", "T4"),
            idempotency_key="d-1")
        units_before = self.engine.units.total_units()
        with self.assertRaises(EngineError) as caught:
            # A minus one participant: passes the cohort floor
            # (3 >= 3) but differs from the first cohort by 1.
            self.engine.process_access(
                0, "B1", "ads", reach("T1", "T2", "T3"),
                idempotency_key="d-2")
        self.assertIn("differencing", str(caught.exception))
        self.assertEqual(len(self.engine.ledger), 1)
        self.assertEqual(self.engine.units.total_units(), units_before)

    def test_sufficiently_different_cohort_passes(self):
        self.engine.process_access(
            0, "B1", "ads", reach("T1", "T2", "T3", "T4"),
            idempotency_key="d-1")
        receipt = self.engine.process_access(
            0, "B1", "ads", reach("T5", "T6", "T7", "T8"),
            idempotency_key="d-3")
        self.assertFalse(receipt["replayed"])
        self.assertEqual(len(self.engine.ledger), 2)

    def test_guard_is_per_epoch(self):
        self.engine.process_access(
            0, "B1", "ads", reach("T1", "T2", "T3", "T4"),
            idempotency_key="d-1")
        receipt = self.engine.process_access(
            1, "B1", "ads", reach("T1", "T2", "T3"),
            idempotency_key="d-4")
        self.assertFalse(receipt["replayed"])


class TestBuyerBudget(unittest.TestCase):
    def test_budget_rejects_beyond_limit(self):
        engine = engine_with_participants(
            min_cohort_size=2, max_events_per_buyer_per_epoch=2)
        engine.process_access(
            0, "B1", "ads", reach("T1", "T2", "T3", "T4"),
            idempotency_key="b-1")
        engine.process_access(
            0, "B1", "ads", reach("T5", "T6", "T7", "T8"),
            idempotency_key="b-2")
        with self.assertRaises(EngineError) as caught:
            engine.process_access(
                0, "B1", "ads", reach("T1", "T5", "T6", "T7"),
                idempotency_key="b-3")
        self.assertIn("budget", str(caught.exception))
        self.assertEqual(len(engine.ledger), 2)
        # The next epoch has a fresh budget.
        engine.process_access(
            1, "B1", "ads", reach("T1", "T2", "T3", "T4"),
            idempotency_key="b-4")
        self.assertEqual(len(engine.ledger), 3)


class TestCategoryScope(unittest.TestCase):
    def test_event_naming_c_or_l_rejected_whole(self):
        engine = engine_with_participants()
        for code in ("C", "L"):
            with self.assertRaises(EngineError):
                engine.process_access(
                    0, "B1", "ads",
                    [("T1", [code]), ("T2", ["A"])],
                    idempotency_key="scope-%s" % code)
        self.assertEqual(len(engine.ledger), 0)

    def test_unknown_buyer_rejected(self):
        engine = engine_with_participants()
        with self.assertRaises(EngineError):
            engine.process_access(
                0, "NOPE", "ads", reach("T1", "T2"),
                idempotency_key="scope-buyer")


if __name__ == "__main__":
    unittest.main()
