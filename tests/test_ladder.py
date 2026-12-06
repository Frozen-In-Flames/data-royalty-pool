"""The surplus ladder: band table integrity, vehicle
assignment by rung, member position, cohort reassignment on
ascent, the delivery metric, and pace projections."""

import unittest
from decimal import Decimal

from data_royalty_pool import ladder
from tests.helpers import make_engine, add_participant


class TestBandTable(unittest.TestCase):
    def test_bands_are_contiguous_and_cover_everything(self):
        bands = ladder.BANDS
        self.assertEqual(len(bands), 7)
        self.assertEqual(bands[0].lower, Decimal("0"))
        self.assertIsNone(bands[-1].upper)
        for lower_band, upper_band in zip(bands, bands[1:]):
            self.assertEqual(lower_band.upper, upper_band.lower)
            self.assertEqual(upper_band.rung, lower_band.rung + 1)

    def test_band_boundaries(self):
        cases = [
            ("0", 0), ("19999.99", 0), ("20000", 1),
            ("49999", 1), ("50000", 2), ("99999", 2),
            ("100000", 3), ("199999", 3), ("200000", 4),
            ("500000", 5), ("999999", 5), ("1000000", 6),
            ("1000000000000", 6),
        ]
        for position, rung in cases:
            self.assertEqual(
                ladder.band_for(Decimal(position)).rung, rung,
                "position %s" % position,
            )


class TestVehicleAssignment(unittest.TestCase):
    def test_vehicle_follows_the_rung_table(self):
        expected = {
            0: "money_market",
            1: "treasury_bills",
            2: "short_bond_fund",
            3: "intermediate_bond_fund",
            4: "reit_index",
            5: "diversified_equity",
            6: "alternatives_blend",
        }
        for band in ladder.BANDS:
            vehicle = ladder.vehicle_for(band)
            self.assertEqual(vehicle.key, expected[band.rung])
            self.assertEqual(vehicle.key, band.vehicle_key)

    def test_vehicle_yield_rises_with_the_rung(self):
        # Ladder intent stated as parameters: higher rungs
        # carry higher parameterized yield bands and monthly
        # rates, because the vehicle targets the next rung,
        # not capital preservation alone.
        rates = [
            ladder.vehicle_for(band).monthly_rate
            for band in ladder.BANDS
        ]
        self.assertEqual(rates, sorted(rates))
        self.assertLess(rates[0], rates[-1])
        for band in ladder.BANDS:
            vehicle = ladder.vehicle_for(band)
            self.assertLess(
                vehicle.annual_yield_low, vehicle.annual_yield_high)


def engine_with_member(declared="99000", **config):
    engine = make_engine(**config)
    add_participant(engine, "M1", {"A": 10})
    engine.registry.declare_surplus(
        "M1", Decimal(declared), 0, attested=True)
    return engine


class TestPositionAndCohorts(unittest.TestCase):
    def test_position_is_level_plus_accumulation(self):
        engine = engine_with_member()
        self.assertEqual(
            ladder.member_position(engine, "M1"), Decimal("99000"))
        engine.contribute_surplus(0, "M1", Decimal("2000"))
        # 2000 mints 2000 units at genesis NAV; the member
        # holds 1700 of them (the band took 300), worth 1700.
        self.assertEqual(
            ladder.member_position(engine, "M1"), Decimal("100700"))

    def test_cohort_reassignment_on_ascent(self):
        engine = engine_with_member()
        before = ladder.cohort_report(engine)
        self.assertEqual(before["members"]["M1"]["rung"], 2)
        self.assertEqual(before["members"]["M1"]["band"], "Builder")
        engine.contribute_surplus(0, "M1", Decimal("2000"))
        after = ladder.cohort_report(engine)
        self.assertEqual(after["members"]["M1"]["rung"], 3)
        self.assertEqual(after["members"]["M1"]["band"], "Climber")
        climber = next(
            c for c in after["cohorts"] if c["rung"] == 3)
        self.assertIn("M1", climber["members"])
        self.assertEqual(
            climber["vehicle"]["key"], "intermediate_bond_fund")

    def test_member_without_declaration_positions_on_units(self):
        engine = make_engine()
        add_participant(engine, "D1", {"A": 10})
        self.assertEqual(
            ladder.member_position(engine, "D1"), Decimal("0"))
        self.assertEqual(ladder.member_rung(engine, "D1").rung, 0)


class TestDelivery(unittest.TestCase):
    def test_crossing_a_rung_is_delivery(self):
        engine = engine_with_member()
        start = {"M1": ladder.member_position(engine, "M1")}
        engine.contribute_surplus(0, "M1", Decimal("2000"))
        records = ladder.ladder_delivery(engine, start)
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertTrue(record["delivered"])
        self.assertEqual(record["start_band"], "Builder")
        self.assertEqual(record["end_band"], "Climber")
        self.assertEqual(record["rungs_climbed"], 1)

    def test_partial_ascent_counts(self):
        # The design's own example: a member of the 100k band
        # who reaches the 200k band is delivered, even though
        # the ladder runs to 1M and beyond.
        engine = engine_with_member(declared="150000")
        start = {"M1": ladder.member_position(engine, "M1")}
        engine.contribute_surplus(0, "M1", Decimal("60000"))
        record = ladder.ladder_delivery(engine, start)[0]
        self.assertEqual(record["start_rung"], 3)
        self.assertEqual(record["end_rung"], 4)
        self.assertTrue(record["delivered"])

    def test_no_movement_no_delivery(self):
        engine = engine_with_member()
        start = {"M1": ladder.member_position(engine, "M1")}
        record = ladder.ladder_delivery(engine, start)[0]
        self.assertFalse(record["delivered"])
        self.assertEqual(record["rungs_climbed"], 0)


class TestProjection(unittest.TestCase):
    def test_projection_reaches_next_rung(self):
        vehicle = ladder.VEHICLES["money_market"]
        months = ladder.projected_months_to_next_rung(
            Decimal("99000"), Decimal("1000"), vehicle)
        self.assertEqual(months, 1)

    def test_projection_top_band_is_none(self):
        vehicle = ladder.VEHICLES["alternatives_blend"]
        self.assertIsNone(
            ladder.projected_months_to_next_rung(
                Decimal("2000000"), Decimal("1000"), vehicle))

    def test_projection_zero_pace_is_none(self):
        vehicle = ladder.VEHICLES["money_market"]
        self.assertIsNone(
            ladder.projected_months_to_next_rung(
                Decimal("0"), Decimal("0"), vehicle))


if __name__ == "__main__":
    unittest.main()
