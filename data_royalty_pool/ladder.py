"""The surplus ladder: cohorts, vehicles, and rung ascent.

The Data Royalty Pool began with one contribution source:
metered data, licensed to buyers, whose royalties are
individually negligible and collectively large. The Surplus
Ladder Fund is the second source into the same machine. A
participant declares a surplus: the cash left after expenses,
the amount they can actually spare. Attested surplus is
contributed into the same fund, mints units at the same NAV
under the same split, and is distributed back by the same
arithmetic as data royalties (see engine.py). What the
ladder adds is grouping and intent:

- Cohorts. Members are grouped by surplus band, not by gross
  income, so contributions are sized to what each person can
  spare. A member's ladder position is their attested annual
  surplus level plus everything the fund has accumulated for
  them: the value of their units, plus distributions paid,
  plus settlements. The cohort a member sits in is the band
  their current position falls in, and it updates as the
  position climbs.
- Vehicles. Each rung carries a stated investment vehicle,
  chosen to target the next rung up rather than maximum
  abstract return. The vehicle changes by level; the
  machinery does not. Vehicles in this version are simulated
  parameter sets (a yield band, a risk label, a monthly rate
  used for projections). No real instrument is bought and no
  real money moves; the fund itself accrues at the engine's
  single stated simulation rate, and the vehicle rate is used
  only to project a member's pace to the next rung.
- Delivery. The delivery metric is rung ascent. A member
  whose position crosses into the next band has been
  delivered, whether or not they reach the cohort's full
  target: a member who climbs from the 100k band to the 200k
  band counts, even when the ladder's top is 1M and beyond.
  Partial ascent counts, by design.

The same system operates at every level, from a 20k earner
to a 200k earner and, in the table's own terms, past a
million: only the band thresholds and the vehicle parameters
change. That level invariance is the claim, and the band and
vehicle tables below are its entire mechanism.
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Vehicle:
    """A simulated investment vehicle for one rung.

    annual_yield_low and annual_yield_high state the yield
    band the vehicle is parameterized with; monthly_rate is
    the single simulated monthly rate used for projections.
    All three are stated simulation parameters, not market
    data and not a promise of return.
    """

    key: str
    name: str
    annual_yield_low: Decimal
    annual_yield_high: Decimal
    monthly_rate: Decimal
    risk_label: str

    def as_dict(self):
        return {
            "key": self.key,
            "name": self.name,
            "annual_yield_low": str(self.annual_yield_low),
            "annual_yield_high": str(self.annual_yield_high),
            "monthly_rate": str(self.monthly_rate),
            "risk_label": self.risk_label,
        }


@dataclass(frozen=True)
class Band:
    """One rung of the ladder: an annual surplus band and the
    vehicle assigned to the cohort that sits in it.

    lower is inclusive, upper is exclusive; the top band has
    no upper bound.
    """

    rung: int
    name: str
    lower: Decimal
    upper: Decimal
    vehicle_key: str

    def contains(self, position):
        if position < self.lower:
            return False
        if self.upper is not None and position >= self.upper:
            return False
        return True

    def as_dict(self):
        return {
            "rung": self.rung,
            "name": self.name,
            "lower": str(self.lower),
            "upper": str(self.upper) if self.upper is not None else None,
            "vehicle_key": self.vehicle_key,
        }


#: The simulated vehicle ladder. The vehicle changes by
#: level; the machinery does not.
VEHICLES = {
    "money_market": Vehicle(
        key="money_market",
        name="Money market fund",
        annual_yield_low=Decimal("0.038"),
        annual_yield_high=Decimal("0.046"),
        monthly_rate=Decimal("0.0035"),
        risk_label="capital preservation",
    ),
    "treasury_bills": Vehicle(
        key="treasury_bills",
        name="Treasury bill ladder",
        annual_yield_low=Decimal("0.040"),
        annual_yield_high=Decimal("0.049"),
        monthly_rate=Decimal("0.0037"),
        risk_label="capital preservation",
    ),
    "short_bond_fund": Vehicle(
        key="short_bond_fund",
        name="Short-term bond fund",
        annual_yield_low=Decimal("0.044"),
        annual_yield_high=Decimal("0.056"),
        monthly_rate=Decimal("0.0042"),
        risk_label="low",
    ),
    "intermediate_bond_fund": Vehicle(
        key="intermediate_bond_fund",
        name="Intermediate bond fund",
        annual_yield_low=Decimal("0.049"),
        annual_yield_high=Decimal("0.063"),
        monthly_rate=Decimal("0.0047"),
        risk_label="low to moderate",
    ),
    "reit_index": Vehicle(
        key="reit_index",
        name="REIT index fund",
        annual_yield_low=Decimal("0.060"),
        annual_yield_high=Decimal("0.085"),
        monthly_rate=Decimal("0.0058"),
        risk_label="moderate",
    ),
    "diversified_equity": Vehicle(
        key="diversified_equity",
        name="Diversified equity fund",
        annual_yield_low=Decimal("0.070"),
        annual_yield_high=Decimal("0.100"),
        monthly_rate=Decimal("0.0067"),
        risk_label="moderate to high",
    ),
    "alternatives_blend": Vehicle(
        key="alternatives_blend",
        name="Alternatives blend",
        annual_yield_low=Decimal("0.080"),
        annual_yield_high=Decimal("0.120"),
        monthly_rate=Decimal("0.0075"),
        risk_label="high",
    ),
}


def _band(rung, name, lower, upper, vehicle_key):
    return Band(
        rung=rung,
        name=name,
        lower=Decimal(lower),
        upper=Decimal(upper) if upper is not None else None,
        vehicle_key=vehicle_key,
    )


#: The surplus band table, in annual surplus equivalents.
#: Bands are contiguous and cover every non-negative
#: position; the top band is open.
BANDS = (
    _band(0, "Seed", "0", "20000", "money_market"),
    _band(1, "Starter", "20000", "50000", "treasury_bills"),
    _band(2, "Builder", "50000", "100000", "short_bond_fund"),
    _band(3, "Climber", "100000", "200000", "intermediate_bond_fund"),
    _band(4, "Established", "200000", "500000", "reit_index"),
    _band(5, "Advanced", "500000", "1000000", "diversified_equity"),
    _band(6, "Summit", "1000000", None, "alternatives_blend"),
)


def band_for(position):
    """The band a ladder position falls in."""
    position = Decimal(position)
    for band in BANDS:
        if band.contains(position):
            return band
    raise ValueError("no band contains position %s" % position)


def vehicle_for(band):
    """The vehicle assigned to a band's cohort."""
    return VEHICLES[band.vehicle_key]


def band_table():
    """The full ladder: every band with its vehicle, as
    records for reporting and the demo."""
    return [
        dict(band.as_dict(), vehicle=vehicle_for(band).as_dict())
        for band in BANDS
    ]


def member_position(engine, participant_id):
    """A member's ladder position: their attested annual
    surplus level plus everything the fund has accumulated
    for them (unit value at current NAV, distributions paid,
    settlements paid). A member with no surplus declaration
    has a level of zero, so their position is their fund
    accumulation alone."""
    profile = engine.registry.surplus_profile(participant_id)
    level = (
        profile.annual_surplus
        if profile is not None and profile.attested
        else Decimal("0")
    )
    units_value = engine.units.balance(participant_id) * engine.nav()
    paid = engine.tracker.paid_total(participant_id)
    settled = sum(
        (
            Decimal(record["amount"])
            for record in engine.settlement_log
            if record["participant_id"] == participant_id
        ),
        Decimal("0"),
    )
    return level + units_value + paid + settled


def member_rung(engine, participant_id):
    """The band a member currently sits in."""
    return band_for(member_position(engine, participant_id))


def cohort_report(engine):
    """Cohorts as they stand: every participant grouped by
    current band, with the vehicle each cohort carries.

    Returns {"cohorts": [...], "members": {...}}. Cohorts
    with no members are omitted from the cohort list; every
    participant appears in the member map.
    """
    members = {}
    grouped = {}
    for participant_id in sorted(engine.registry.participants):
        participant = engine.registry.participants[participant_id]
        if participant.canary:
            continue
        position = member_position(engine, participant_id)
        band = band_for(position)
        members[participant_id] = {
            "position": str(position),
            "rung": band.rung,
            "band": band.name,
            "vehicle_key": band.vehicle_key,
        }
        grouped.setdefault(band.rung, []).append(participant_id)
    cohorts = []
    for band in BANDS:
        ids = grouped.get(band.rung, [])
        if not ids:
            continue
        total_position = sum(
            (Decimal(members[pid]["position"]) for pid in ids),
            Decimal("0"),
        )
        total_units = sum(
            (engine.units.balance(pid) for pid in ids), Decimal("0")
        )
        cohorts.append(
            {
                "rung": band.rung,
                "band": band.name,
                "lower": str(band.lower),
                "upper": (
                    str(band.upper) if band.upper is not None else None
                ),
                "vehicle": vehicle_for(band).as_dict(),
                "member_count": len(ids),
                "members": ids,
                "total_position": str(total_position),
                "total_units": str(total_units),
            }
        )
    return {"cohorts": cohorts, "members": members}


def ladder_delivery(engine, start_positions):
    """Rung ascent against a starting snapshot.

    start_positions: {participant_id: position} captured at
    the start of the horizon. Returns one record per member
    whose starting position is known: start and end rung,
    rungs climbed, and delivered, which is true when the end
    rung is above the start rung. Partial ascent counts: any
    crossing into a higher band is a delivery, regardless of
    the distance to the ladder's top.
    """
    records = []
    for participant_id in sorted(start_positions):
        if participant_id not in engine.registry.participants:
            continue
        if engine.registry.participants[participant_id].canary:
            continue
        start = Decimal(start_positions[participant_id])
        end = member_position(engine, participant_id)
        start_band = band_for(start)
        end_band = band_for(end)
        records.append(
            {
                "participant_id": participant_id,
                "start_position": str(start),
                "end_position": str(end),
                "start_rung": start_band.rung,
                "end_rung": end_band.rung,
                "start_band": start_band.name,
                "end_band": end_band.name,
                "rungs_climbed": end_band.rung - start_band.rung,
                "delivered": end_band.rung > start_band.rung,
            }
        )
    return records


def projected_months_to_next_rung(position, monthly_contribution,
                                  vehicle, cap_months=1200):
    """Projected months for a position to reach the next
    band, contributing monthly_contribution each month and
    compounding at the vehicle's simulated monthly rate.

    A projection from stated simulation parameters, not a
    forecast. Returns None when the position is already in
    the top band, or when the stated pace never reaches the
    next band within cap_months (for example a zero
    contribution at a zero or negative position).
    """
    position = Decimal(position)
    monthly_contribution = Decimal(monthly_contribution)
    band = band_for(position)
    if band.upper is None:
        return None
    target = band.upper
    balance = position
    rate = vehicle.monthly_rate
    for month in range(1, cap_months + 1):
        balance = balance * (1 + rate) + monthly_contribution
        if balance >= target:
            return month
    return None
