"""The proof scenario: a deterministic synthetic population
run through the platform for twelve logical months.

The scenario is the proof artifact. It is fully scripted:
synthetic participants with varied category profiles,
volumes, freshness habits, and verification states; three
synthetic buyers; licensed access events across ten months;
one participant attesting late; two participants exiting, one
small enough to be settled by the sweep and one large enough
to be untouched by it; one participant driven into a
compliance hold; two canary participants inside the cohorts;
and one event replayed under its idempotency key to show the
replay is a no-op.

The v1.1 scenario adds the second contribution source, the
Surplus Ladder Fund (see ladder.py): a cast of participants
who declare annual surplus at several levels of the band
table and contribute a twelfth of it every month; one
climber whose fund accumulation carries them across a rung
boundary inside the year; and one participant whose surplus
declaration is never attested, whose attempted contributions
mint zero all year while their attested data earns normally,
proving the provenance gate is per source. The ladder record
snapshots every member's position at month 0 and reports
rung movement and deliveries at the end.

The scenario asserts its own invariants as it runs: the fund
accounts reconcile at every month end, the money identity
(collections plus growth equals distributions plus
settlements plus residual value) holds exactly at the end,
and the metering ledger's hash chain verifies. A scenario
run that fails an invariant raises instead of writing a
proof file.
"""

import random
from decimal import Decimal

from . import catalog, ladder, reporting
from .engine import Engine, EngineConfig
from .registry import Registry

SECRET = b"data-royalty-pool-v1-scenario-secret"
MASTER_SALT = b"data-royalty-pool-v1-scenario-salt"

PURPOSE_ADVERTISING = "advertising"
PURPOSE_RESEARCH = "research"
BOTH_PURPOSES = (PURPOSE_ADVERTISING, PURPOSE_RESEARCH)

#: Scenario parameters. The reporting threshold is set lower
#: than the production default so the compliance hold state
#: is reachable inside a twelve month synthetic run; it is a
#: parameter, and the default stands in EngineConfig.
SCENARIO_CONFIG = EngineConfig(
    reporting_threshold=Decimal("120.00"),
)

FRESH_ID = "P01"
STALE_ID = "P02"
SMALL_EXITER_ID = "P03"
LARGE_EXITER_ID = "P04"
LATE_ATTEST_ID = "P05"
HOLD_ID = "P06"
CANARY_IDS = ("P07", "P08")
CLIMBER_ID = "P55"
HIGH_EARNER_ID = "P56"
STEADY_ID = "P57"
UNATTESTED_SURPLUS_ID = "P58"

#: Annual surplus levels the randomized cast draws from, in
#: money units per logical year. Every level divides by
#: twelve exactly, so the monthly contribution is exact.
_SURPLUS_LEVELS = (24000, 48000, 96000, 150000, 240000, 600000)

_VOLUME_RANGES = {
    "A": (100, 1600),
    "B": (80, 1200),
    "F": (300, 4200),
    "I": (60, 900),
}


def _items(participant_id, category, count):
    return [
        "%s/%s/%d" % (participant_id, category, i) for i in range(count)
    ]


def _add_participant(engine, pid, name, age, volumes, purposes,
                     attested=True, verified=True, canary=False):
    registry = engine.registry
    registry.add_participant(
        pid, name, age_years=age, verified_for_payout=verified,
        canary=canary,
    )
    for purpose in purposes:
        for category in volumes:
            registry.grant(pid, category, purpose, 0)
    for category, count in volumes.items():
        registry.register_items(
            pid, category, _items(pid, category, count), 0,
            attested=attested,
        )


def build_engine():
    """Construct the engine and the month 0 registrations."""
    registry = Registry(secret=SECRET, master_salt=MASTER_SALT)
    engine = Engine(registry, SCENARIO_CONFIG)
    registry.add_buyer("BUYER-1", "Synthetic Ad Network")
    registry.add_buyer("BUYER-2", "Synthetic Research Buyer")
    registry.add_buyer("BUYER-3", "Synthetic Analytics Buyer")
    registry.add_buyer("BUYER-4", "Synthetic Media Buyer")

    twin_volumes = {"A": 900, "B": 600, "F": 2400, "I": 450}
    _add_participant(
        engine, FRESH_ID, "Synthetic Participant 01 (refreshes monthly)",
        41, twin_volumes, BOTH_PURPOSES,
    )
    _add_participant(
        engine, STALE_ID, "Synthetic Participant 02 (never refreshes)",
        41, dict(twin_volumes), BOTH_PURPOSES,
    )
    _add_participant(
        engine, SMALL_EXITER_ID, "Synthetic Participant 03 (exits small)",
        35, {"A": 40, "F": 120}, (PURPOSE_ADVERTISING,),
    )
    _add_participant(
        engine, LARGE_EXITER_ID, "Synthetic Participant 04 (exits large)",
        52, {"A": 1500, "B": 1100, "F": 3600, "I": 800}, BOTH_PURPOSES,
    )
    _add_participant(
        engine, LATE_ATTEST_ID, "Synthetic Participant 05 (attests late)",
        29, {"A": 700, "B": 500, "F": 1800}, BOTH_PURPOSES,
        attested=False,
    )
    _add_participant(
        engine, HOLD_ID, "Synthetic Participant 06 (compliance hold)",
        47, {"A": 2200, "B": 1600, "F": 5200, "I": 1200}, BOTH_PURPOSES,
        verified=False,
    )
    _add_participant(
        engine, CANARY_IDS[0], "Synthetic Participant 07", 33,
        {"A": 500, "F": 1500, "I": 300}, BOTH_PURPOSES, canary=True,
    )
    _add_participant(
        engine, CANARY_IDS[1], "Synthetic Participant 08", 58,
        {"B": 700, "F": 2000}, BOTH_PURPOSES, canary=True,
    )

    rng = random.Random(20261130)
    categories = ["A", "B", "F", "I"]
    for n in range(9, 55):
        pid = "P%02d" % n
        chosen = rng.sample(categories, rng.randint(2, 4))
        volumes = {
            code: rng.randint(*_VOLUME_RANGES[code]) for code in chosen
        }
        roll = rng.random()
        if roll < 0.6:
            purposes = BOTH_PURPOSES
        elif roll < 0.8:
            purposes = (PURPOSE_ADVERTISING,)
        else:
            purposes = (PURPOSE_RESEARCH,)
        _add_participant(
            engine, pid, "Synthetic Participant %02d" % n,
            rng.randint(19, 68), volumes, purposes,
            verified=(n % 13 != 0),
        )
        if n % 4 == 0:
            # A quarter of the randomized cast also declares
            # surplus, spread across the band table, and
            # contributes a twelfth of it monthly.
            registry.declare_surplus(
                pid, Decimal(rng.choice(_SURPLUS_LEVELS)), 0,
                attested=True,
            )

    # The scripted surplus cast. Each declares an annual
    # surplus at month 0 and contributes a twelfth of it in
    # every month of the run (see _surplus_plan).
    _add_participant(
        engine, CLIMBER_ID,
        "Synthetic Participant 55 (surplus climber)",
        38, {"A": 300, "F": 900}, BOTH_PURPOSES,
    )
    registry.declare_surplus(
        CLIMBER_ID, Decimal("96000"), 0, attested=True
    )
    _add_participant(
        engine, HIGH_EARNER_ID,
        "Synthetic Participant 56 (surplus, high earner)",
        49, {"A": 800, "B": 600, "F": 2000, "I": 400},
        BOTH_PURPOSES,
    )
    registry.declare_surplus(
        HIGH_EARNER_ID, Decimal("180000"), 0, attested=True
    )
    _add_participant(
        engine, STEADY_ID,
        "Synthetic Participant 57 (surplus, steady)",
        31, {"A": 200, "F": 600}, BOTH_PURPOSES,
    )
    registry.declare_surplus(
        STEADY_ID, Decimal("30000"), 0, attested=True
    )
    _add_participant(
        engine, UNATTESTED_SURPLUS_ID,
        "Synthetic Participant 58 (surplus unattested)",
        44, {"A": 400, "F": 1200}, BOTH_PURPOSES,
    )
    registry.declare_surplus(
        UNATTESTED_SURPLUS_ID, Decimal("60000"), 0, attested=False
    )
    return engine


def _surplus_plan(engine):
    """The monthly surplus contribution plan: a twelfth of
    each declared annual surplus, attempted every month for
    every declarant, attested or not. The engine's provenance
    gate decides what mints; the plan only attempts."""
    return {
        pid: profile.annual_surplus / 12
        for pid, profile in engine.registry.surplus_profiles.items()
    }


def _reach(engine, purpose, categories):
    """A reach list naming every participant for the categories
    of an event. The engine filters it to active grants."""
    return [
        (pid, list(categories)) for pid in engine.registry.participants
    ]


def _events_for_month(engine, month):
    """The scripted access events of a month, as
    (buyer, purpose, categories) triples: one event per buyer
    per month, so no buyer ever has two cohorts in an epoch
    for the differencing guard to compare. Category sets name
    three or four categories, so the reached set is the
    buyer's full purpose cohort."""
    plans = [
        ("BUYER-1", PURPOSE_ADVERTISING,
         [("A", "B", "F", "I"), ("A", "B", "F"), ("A", "F", "I"),
          ("B", "F", "I")][month % 4]),
        ("BUYER-2", PURPOSE_RESEARCH,
         [("B", "F", "I"), ("A", "B", "F", "I"), ("A", "B", "F"),
          ("A", "F", "I")][month % 4]),
        ("BUYER-3",
         PURPOSE_ADVERTISING if month % 2 == 0 else PURPOSE_RESEARCH,
         [("A", "F", "I"), ("B", "F", "I"), ("A", "B", "F", "I"),
          ("A", "B", "F")][month % 4]),
        ("BUYER-4",
         PURPOSE_RESEARCH if month % 2 == 0 else PURPOSE_ADVERTISING,
         [("A", "B", "F"), ("A", "F", "I"), ("B", "F", "I"),
          ("A", "B", "F", "I")][month % 4]),
    ]
    return plans


def run_scenario():
    """Run the full scenario and return the proof record."""
    engine = build_engine()
    registry = engine.registry
    month_summaries = []
    replay_check = None
    surplus_plan = _surplus_plan(engine)
    start_positions = {
        pid: ladder.member_position(engine, pid)
        for pid in registry.participants
    }

    for month in range(1, 13):
        # Month-start actions: freshness and attestation.
        if month >= 2:
            for category in ("A", "B", "F", "I"):
                registry.refresh_volume(FRESH_ID, category, month)
        if month % 3 == 0:
            for pid, participant in registry.participants.items():
                if pid.startswith("P") and int(pid[1:]) >= 21:
                    for category in ("A", "B", "F", "I"):
                        if registry.volume(pid, category) is not None:
                            registry.refresh_volume(pid, category, month)
        if month == 3:
            for category in ("A", "B", "F"):
                registry.attest_volume(LATE_ATTEST_ID, category, 3)

        # Access events, months 1 to 10.
        if month <= 10:
            for index, (buyer, purpose, cats) in enumerate(
                _events_for_month(engine, month)
            ):
                key = "%s-m%02d-%d" % (buyer, month, index)
                engine.process_access(
                    month, buyer, purpose,
                    _reach(engine, purpose, cats),
                    idempotency_key=key,
                )
                if month == 3 and index == 0:
                    before = (
                        engine.units.total_units(),
                        engine.fund.value,
                        engine.ledger.invoice_total(buyer),
                        len(engine.ledger),
                    )
                    receipt = engine.process_access(
                        month, buyer, purpose,
                        _reach(engine, purpose, cats),
                        idempotency_key=key,
                    )
                    after = (
                        engine.units.total_units(),
                        engine.fund.value,
                        engine.ledger.invoice_total(buyer),
                        len(engine.ledger),
                    )
                    replay_check = {
                        "idempotency_key": key,
                        "replayed": receipt["replayed"],
                        "totals_unchanged": before == after,
                    }

        # Exits land after their month's events.
        if month == 4:
            registry.revoke_all(SMALL_EXITER_ID, 4, source="dashboard")
        if month == 8:
            registry.revoke_all(LARGE_EXITER_ID, 8, source="gpc")

        # Surplus contributions land before the month tick,
        # so the month's sweep, accrual, and distribution
        # round all see them.
        for pid in sorted(surplus_plan):
            engine.contribute_surplus(month, pid, surplus_plan[pid])

        summary = engine.month_tick(month)
        if not summary["reconciliation_clean"]:
            raise AssertionError(
                "reconciliation failed at month %d" % month
            )
        month_summaries.append(summary)

    return _assemble(engine, month_summaries, replay_check,
                     start_positions)


def _units_str(value):
    """Render a unit quantity, with zero as a plain 0 (Decimal
    subtraction can otherwise produce a 0E-8 exponent form)."""
    return "0" if Decimal(value) == 0 else str(value)


def _assemble(engine, month_summaries, replay_check, start_positions):
    registry = engine.registry
    fund = engine.fund
    nav_end = engine.nav()

    if not engine.ledger.verify_chain():
        raise AssertionError("ledger hash chain failed verification")
    identity = (
        fund.cumulative_collections
        + fund.cumulative_growth
        - fund.cumulative_distributions
        - fund.cumulative_settlements
    )
    if fund.value != identity:
        raise AssertionError("money identity failed at scenario end")

    distributions_by_holder = {}
    for record in engine.distribution_log:
        distributions_by_holder.setdefault(record["holder_id"], []).append(
            record
        )
    settlements_by_participant = {
        record["participant_id"]: record for record in engine.settlement_log
    }
    minted_by_month = {}
    for record in engine.units.records:
        if record["kind"] == "mint":
            minted_by_month.setdefault(record["holder_id"], {}).setdefault(
                record["month"], Decimal("0")
            )
            minted_by_month[record["holder_id"]][record["month"]] += Decimal(
                record["units"]
            )

    surplus_by_participant = {}
    for record in engine.surplus_log:
        bucket = surplus_by_participant.setdefault(
            record["participant_id"],
            {"attempted": 0, "accepted": 0, "contributed": Decimal("0")},
        )
        bucket["attempted"] += 1
        if record["minted"]:
            bucket["accepted"] += 1
            bucket["contributed"] += Decimal(record["amount"])

    participants = []
    for pid in sorted(registry.participants):
        participant = registry.participants[pid]
        units = engine.units.balance(pid)
        paid_total = sum(
            (Decimal(r["amount"]) for r in
             distributions_by_holder.get(pid, []) if r["status"] == "paid"),
            Decimal("0"),
        )
        held = [
            r for r in distributions_by_holder.get(pid, [])
            if r["status"] == "held"
        ]
        settlement = settlements_by_participant.get(pid)
        profile = registry.surplus_profile(pid)
        surplus_bucket = surplus_by_participant.get(pid)
        end_band = ladder.band_for(ladder.member_position(engine, pid))
        participants.append(
            {
                "participant_id": pid,
                "display_name": participant.display_name,
                "canary": participant.canary,
                "verified_for_payout": participant.verified_for_payout,
                "exited_month": participant.exited_month,
                "volumes": {
                    code: registry.volume(pid, code).records
                    for code in ("A", "B", "F", "I")
                    if registry.volume(pid, code) is not None
                },
                "units": _units_str(units),
                "units_minted_total": _units_str(
                    engine.units.total_minted(pid)),
                "distributions_paid_total": str(paid_total),
                "distributions_held_count": len(held),
                "position_value_end": str(
                    (units * nav_end).quantize(Decimal("0.01"))
                ),
                "settled": settlement is not None,
                "settlement_amount": (
                    settlement["amount"] if settlement else None
                ),
                "surplus": {
                    "declared_annual": (
                        str(profile.annual_surplus)
                        if profile is not None else None
                    ),
                    "attested": (
                        profile.attested if profile is not None else None
                    ),
                    "contributions_attempted": (
                        surplus_bucket["attempted"] if surplus_bucket else 0
                    ),
                    "contributions_accepted": (
                        surplus_bucket["accepted"] if surplus_bucket else 0
                    ),
                    "contributed_total": str(
                        surplus_bucket["contributed"]
                        if surplus_bucket else Decimal("0")
                    ),
                    "ladder_position_end": str(
                        ladder.member_position(engine, pid)
                    ),
                    "rung_end": end_band.rung,
                    "band_end": end_band.name,
                },
            }
        )

    buyers = [
        {
            "buyer_id": buyer_id,
            "display_name": registry.buyers[buyer_id].display_name,
            "events": len(engine.ledger.rows_for_buyer(buyer_id)),
            "invoice_total": str(engine.ledger.invoice_total(buyer_id)),
        }
        for buyer_id in sorted(registry.buyers)
    ]

    platform_units = engine.units.balance("platform")
    total_units = engine.units.total_units()
    platform_minted = engine.units.total_minted("platform")
    total_minted = engine.units.total_minted_all()
    deliveries = ladder.ladder_delivery(engine, start_positions)
    deliveries_by_participant = {
        record["participant_id"]: record for record in deliveries
    }
    cohort_data = ladder.cohort_report(engine)
    unattested_surplus_records = [
        r for r in engine.surplus_log
        if r["participant_id"] == UNATTESTED_SURPLUS_ID
    ]
    fresh_units = engine.units.balance(FRESH_ID)
    stale_units = engine.units.balance(STALE_ID)
    late_mints = minted_by_month.get(LATE_ATTEST_ID, {})
    hold_records = [
        r for r in engine.distribution_log
        if r["holder_id"] == HOLD_ID and r["status"] == "held"
    ]
    large_paid_after_exit = sum(
        (Decimal(r["amount"]) for r in
         distributions_by_holder.get(LARGE_EXITER_ID, [])
         if r["status"] == "paid" and r["month"] > 8),
        Decimal("0"),
    )

    return {
        "simulated": True,
        "synthetic": True,
        "note": (
            "Every figure in this record is simulated and every "
            "person and buyer is synthetic. No real data was "
            "collected and no real money moved."
        ),
        "config": engine.config.as_dict(),
        "categories": [
            {
                "code": c.code,
                "name": c.name,
                "weight": str(c.weight),
                "tier_multiplier": str(c.tier_multiplier),
                "licensable": c.licensable,
            }
            for c in catalog.all_categories()
        ],
        "participants": participants,
        "buyers": buyers,
        "fund": {
            "accounts": {k: str(v) for k, v in fund.accounts.items()},
            "licensing_patronage_pool": str(fund.patronage_pool),
            "treasury_yield_pool": str(fund.yield_pool),
            "rounding_reserve_units": str(
                engine.units.balance("rounding_reserve")
            ),
            "collections": str(fund.cumulative_collections),
            "licensing_collections": str(
                fund.cumulative_collections - engine.surplus_total
            ),
            "surplus_contributions": str(engine.surplus_total),
            "growth": str(fund.cumulative_growth),
            "distributions": str(fund.cumulative_distributions),
            "settlements": str(fund.cumulative_settlements),
            "residual_value": str(fund.value),
            "total_units": str(total_units),
            "platform_units": str(platform_units),
            "platform_share_of_units": str(
                platform_units / total_units if total_units else Decimal("0")
            ),
            "platform_units_minted": str(platform_minted),
            "total_units_minted": str(total_minted),
            "platform_share_of_minted": str(
                platform_minted / total_minted
                if total_minted else Decimal("0")
            ),
            "nav_start": "1.00",
            "nav_end": str(nav_end),
            "journal_entries": len(fund.journal),
        },
        "nav_path": [
            {
                "month": s["month"],
                "fund_value": s["fund_value"],
                "total_units": s["total_units"],
                "nav": s["nav"],
                "growth": s["growth"],
                "surplus_contributions": s["surplus_contributions"],
            }
            for s in month_summaries
        ],
        "ledger": engine.ledger.serialized(),
        "ledger_chain_verified": True,
        "unit_ledger": engine.units.records,
        "distributions": engine.distribution_log,
        "settlements": engine.settlement_log,
        "surplus_log": engine.surplus_log,
        "ladder": {
            "bands": ladder.band_table(),
            "cohorts": cohort_data["cohorts"],
            "deliveries": deliveries,
            "delivered_count": sum(
                1 for record in deliveries if record["delivered"]
            ),
        },
        "disclosure": reporting.disclosure_export(engine),
        "canary_report": reporting.canary_report(engine),
        "cases": {
            "freshness": {
                "refreshed_participant": FRESH_ID,
                "stale_participant": STALE_ID,
                "refreshed_units": str(fresh_units),
                "stale_units": str(stale_units),
                "ratio": str(
                    fresh_units / stale_units
                    if stale_units else Decimal("0")
                ),
            },
            "revocation_small": {
                "participant": SMALL_EXITER_ID,
                "exited_month": 4,
                "settled": SMALL_EXITER_ID in settlements_by_participant,
                "settlement_amount": (
                    settlements_by_participant[SMALL_EXITER_ID]["amount"]
                    if SMALL_EXITER_ID in settlements_by_participant
                    else None
                ),
                "units_end": _units_str(
                    engine.units.balance(SMALL_EXITER_ID)),
            },
            "revocation_large": {
                "participant": LARGE_EXITER_ID,
                "exited_month": 8,
                "units_retained": _units_str(
                    engine.units.balance(LARGE_EXITER_ID)),
                "distributions_after_exit": str(large_paid_after_exit),
                "settled": LARGE_EXITER_ID in settlements_by_participant,
            },
            "attestation": {
                "participant": LATE_ATTEST_ID,
                "attested_month": 3,
                "units_minted_month_1": str(
                    late_mints.get(1, Decimal("0"))
                ),
                "units_minted_month_2": str(
                    late_mints.get(2, Decimal("0"))
                ),
                "units_minted_month_4": str(
                    late_mints.get(4, Decimal("0"))
                ),
                "units_total": str(engine.units.total_minted(LATE_ATTEST_ID)),
            },
            "compliance_hold": {
                "participant": HOLD_ID,
                "held_count": len(hold_records),
                "held_total": str(
                    sum(
                        (Decimal(r["amount"]) for r in hold_records),
                        Decimal("0"),
                    )
                ),
            },
            "idempotency_replay": replay_check,
            "surplus_climb": dict(
                deliveries_by_participant[CLIMBER_ID]
            ),
            "surplus_unattested": {
                "participant": UNATTESTED_SURPLUS_ID,
                "declared_annual": str(
                    registry.surplus_profile(
                        UNATTESTED_SURPLUS_ID
                    ).annual_surplus
                ),
                "contributions_attempted": len(
                    unattested_surplus_records
                ),
                "contributions_minted": sum(
                    1 for r in unattested_surplus_records if r["minted"]
                ),
                "surplus_units_minted": str(
                    sum(
                        (
                            Decimal(r["units_minted"])
                            for r in unattested_surplus_records
                        ),
                        Decimal("0"),
                    )
                ),
                "data_units_minted_total": str(
                    engine.units.total_minted(UNATTESTED_SURPLUS_ID)
                ),
            },
        },
        "reconciliation": engine.reconcile(),
        "all_months_reconciled": all(
            s["reconciliation_clean"] for s in month_summaries
        ),
    }
