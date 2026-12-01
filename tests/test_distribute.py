"""Distributions: strictly by units, the payout floor, the
compliance hold in both branches and across rounds, the
hold and revocation state machine, and the settlement
sweep."""

import unittest
from decimal import Decimal, ROUND_DOWN

from data_royalty_pool.distribute import (
    PayoutTracker, distribution_round, settlement_sweep,
)
from data_royalty_pool.fund import CENT, Fund
from data_royalty_pool.quantize import UnitLedger
from tests.helpers import make_registry


def setup(collected="400.00", mints=(("U1", "300"), ("U2", "100")),
          growth_rate="0.25", verified=None):
    """A fund and unit ledger with growth already accrued.

    Default: 400 collected, U1 300 units and U2 100 units at
    NAV 1.00, then 25 percent growth on principal: yield
    pool 100, value 500, NAV 1.25.
    """
    registry = make_registry()
    verified = verified or {}
    for pid, _units in mints:
        registry.add_participant(
            pid, "Synthetic %s" % pid, age_years=30,
            verified_for_payout=verified.get(pid, True),
        )
    fund = Fund()
    units = UnitLedger()
    fund.collect(Decimal(collected), 0)
    for pid, amount in mints:
        units.mint(pid, Decimal(amount), 0, "setup")
    if growth_rate is not None:
        fund.accrue_growth(Decimal(growth_rate), 0)
    return registry, fund, units


def run_round(registry, fund, units, floor="10.00", threshold="10000.00",
              tracker=None, month=1):
    return distribution_round(
        fund, units, registry, fund.nav(units.total_units()), month,
        Decimal(floor), Decimal(threshold), tracker or PayoutTracker(),
    )


class TestStrictlyByUnits(unittest.TestCase):
    def test_shares_recompute_independently(self):
        registry, fund, units = setup()
        available = fund.growth_available
        total = units.total_units()
        balances_before = {pid: units.balance(pid) for pid in ("U1", "U2")}
        records = run_round(registry, fund, units)
        by_holder = {r["holder_id"]: r for r in records}
        for pid in ("U1", "U2"):
            # Independent recomputation from the specification:
            # share of the yield pool strictly by units, floored
            # to the cent.
            expected = (
                balances_before[pid] / total * available
            ).quantize(CENT, rounding=ROUND_DOWN)
            self.assertEqual(Decimal(by_holder[pid]["amount"]), expected)
            self.assertEqual(by_holder[pid]["status"], "paid")
        self.assertEqual(fund.cumulative_distributions, Decimal("100.00"))
        self.assertEqual(units.balance("U1"), Decimal("240"))
        self.assertEqual(units.balance("U2"), Decimal("80"))

    def test_composition_parts_recorded_and_pools_match(self):
        registry, fund, units = setup()
        records = run_round(registry, fund, units)
        by_holder = {r["holder_id"]: r for r in records}
        # U1 pays first at value 500 (patronage 400, yield 100):
        # parts 60.00 / 15.00. U2 pays at value 425 (patronage
        # 340, yield 85): parts 20.00 / 5.00.
        self.assertEqual(
            Decimal(by_holder["U1"]["patronage_part"]), Decimal("60.00"))
        self.assertEqual(
            Decimal(by_holder["U1"]["yield_part"]), Decimal("15.00"))
        self.assertEqual(
            Decimal(by_holder["U2"]["patronage_part"]), Decimal("20.00"))
        self.assertEqual(
            Decimal(by_holder["U2"]["yield_part"]), Decimal("5.00"))
        self.assertEqual(fund.patronage_pool, Decimal("320.00"))
        self.assertEqual(fund.yield_pool, Decimal("80.00"))


class TestPayoutFloor(unittest.TestCase):
    def test_below_floor_pays_nothing_then_crossing_pays(self):
        registry, fund, units = setup(growth_rate="0.075")
        # Yield pool 30: U1 share 22.50, U2 share 7.50.
        records = run_round(registry, fund, units, floor="25.00")
        self.assertEqual(records, [])
        self.assertEqual(fund.cumulative_distributions, Decimal("0"))
        fund.accrue_growth(Decimal("0.075"), 1)
        # Yield pool 60: U1 share 45.00 crosses, U2 15.00 does not.
        records = run_round(registry, fund, units, floor="25.00", month=2)
        by_holder = {r["holder_id"]: r for r in records}
        self.assertIn("U1", by_holder)
        self.assertNotIn("U2", by_holder)
        self.assertEqual(Decimal(by_holder["U1"]["amount"]),
                         Decimal("45.00"))


class TestComplianceHold(unittest.TestCase):
    def _setup(self):
        return setup(
            collected="500.00",
            mints=(("U1", "300"), ("U2", "100"), ("U3", "100")),
            growth_rate="0.20",
            verified={"U3": False},
        )

    def test_unverified_crossing_is_held_verified_pays(self):
        registry, fund, units = self._setup()
        # Yield pool 100, NAV 1.20. Shares: U1 60, U2 20, U3 20.
        records = run_round(registry, fund, units, threshold="15.00")
        by_holder = {r["holder_id"]: r for r in records}
        self.assertEqual(by_holder["U1"]["status"], "paid")
        self.assertEqual(by_holder["U2"]["status"], "paid")
        self.assertEqual(by_holder["U3"]["status"], "held")
        self.assertEqual(by_holder["U3"]["reason"], "compliance_hold")
        self.assertEqual(units.balance("U3"), Decimal("100"))
        self.assertEqual(
            fund.cumulative_distributions, Decimal("80.00"))

    def test_below_threshold_unverified_pays_then_holds(self):
        registry, fund, units = self._setup()
        tracker = PayoutTracker()
        records = run_round(registry, fund, units, threshold="30.00",
                            tracker=tracker)
        by_holder = {r["holder_id"]: r for r in records}
        # 0 + 20 <= 30: U3 pays in round one.
        self.assertEqual(by_holder["U3"]["status"], "paid")
        fund.accrue_growth(Decimal("0.20"), 1)
        records = run_round(registry, fund, units, threshold="30.00",
                            tracker=tracker, month=2)
        by_holder = {r["holder_id"]: r for r in records}
        # Cumulative 20 plus a second share crosses 30: held.
        self.assertEqual(by_holder["U3"]["status"], "held")

    def test_held_participant_keeps_gaining_value(self):
        registry, fund, units = self._setup()
        run_round(registry, fund, units, threshold="15.00")
        units_before = units.balance("U3")
        nav_before = fund.nav(units.total_units())
        fund.accrue_growth(Decimal("0.10"), 2)
        nav_after = fund.nav(units.total_units())
        self.assertEqual(units.balance("U3"), units_before)
        self.assertGreater(nav_after, nav_before)
        self.assertGreater(
            units.balance("U3") * nav_after,
            units_before * nav_before,
        )

    def test_held_then_revoked_state_machine(self):
        registry, fund, units = self._setup()
        records = run_round(registry, fund, units, threshold="15.00")
        held = [r for r in records if r["status"] == "held"]
        self.assertEqual(len(held), 1)
        registry.grant("U3", "A", "ads", 0)
        registry.revoke_all("U3", 3, source="direct")
        # Future minting is stopped: no active grant remains.
        self.assertFalse(registry.has_active_grant("U3", "A", "ads", 3))
        # The held position is intact.
        self.assertEqual(units.balance("U3"), Decimal("100"))
        # The settlement sweep runs on schedule and applies its
        # own rule: the balance is above the floor, so the
        # account is eligible and untouched, not forfeited.
        settlements = settlement_sweep(
            fund, units, registry, fund.nav(units.total_units()), 12,
            Decimal("25.00"),
        )
        self.assertEqual(settlements, [])
        self.assertEqual(units.balance("U3"), Decimal("100"))


class TestSettlementSweep(unittest.TestCase):
    def _setup(self):
        registry = make_registry()
        for pid in ("S1", "S2", "A1", "F1"):
            registry.add_participant(
                pid, "Synthetic %s" % pid, age_years=30,
                verified_for_payout=True)
            registry.grant(pid, "A", "ads", 0)
        registry.revoke_all("S1", 2, source="dashboard")
        registry.revoke_all("S2", 2, source="gpc")
        fund = Fund()
        units = UnitLedger()
        fund.collect(Decimal("200.00"), 0)
        units.mint("S1", Decimal("10"), 0, "setup")
        units.mint("S2", Decimal("100"), 0, "setup")
        units.mint("A1", Decimal("5"), 0, "setup")
        units.mint("F1", Decimal("85"), 0, "setup")
        return registry, fund, units

    def test_below_floor_exited_settles_to_zero(self):
        registry, fund, units = self._setup()
        records = settlement_sweep(
            fund, units, registry, Decimal("1.00"), 12, Decimal("25.00"))
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["participant_id"], "S1")
        self.assertEqual(Decimal(record["amount"]), Decimal("10.00"))
        self.assertEqual(units.balance("S1"), Decimal("0"))
        self.assertEqual(fund.cumulative_settlements, Decimal("10.00"))

    def test_above_floor_exited_and_active_untouched(self):
        registry, fund, units = self._setup()
        settlement_sweep(
            fund, units, registry, Decimal("1.00"), 12, Decimal("25.00"))
        self.assertEqual(units.balance("S2"), Decimal("100"))
        # A1 is below the floor but has not exited: untouched.
        self.assertEqual(units.balance("A1"), Decimal("5"))


if __name__ == "__main__":
    unittest.main()
