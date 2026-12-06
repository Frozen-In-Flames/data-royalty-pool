"""The engine: one access event in, one ledger row and one
mint out; one month tick, one sweep, one accrual, one round.

The engine is where the platform's rules are enforced, in
this order, for every access event:

1. Idempotency. An event whose idempotency key already
   exists in the ledger is a no-op: the original receipt is
   returned, and nothing is written, minted, or charged a
   second time. Buyers supply keys; a key is derived from the
   event content when they do not.
2. Category scope. Any event naming a category that is not
   licensable in v1 (Categories C and L) is rejected whole.
3. Consent. A participant is reached only in categories they
   have actively granted for the event's purpose in the
   event's month. Revoked and ungranted categories contribute
   nothing.
4. Anti-triangulation floor. An event whose reached
   participant set is smaller than the minimum cohort size K
   is rejected and writes no row: below K, a cohort is small
   enough to triangulate individuals, and the platform does
   not sell that. Each buyer also has a per-epoch event
   budget; events beyond it are rejected.
5. Differencing guard. An event is also rejected when the
   symmetric difference between its reached participant set
   and the reached set of any prior event by the same buyer
   in the same epoch is smaller than K: two large cohorts
   that differ by a handful of participants isolate exactly
   those participants, which is the same leak as a small
   cohort, one step removed. (V1 compares sets exactly;
   production uses sketches over a rolling window.)
6. Pricing. The price is a pure function of the event:
   a base query fee, plus, for each participant reached and
   each category touched for them, the per-record reach fee
   times the category tier multiplier times the registered
   volume reached. A buyer's invoice is the sum of its
   ledger rows, exactly.
7. Minting at NAV. The price enters the fund and mints
   price / NAV units, floored to the unit quantum. The
   platform's sweat equity band comes off the mint; the rest
   splits among the reached participants in proportion to
   their quantization weights. Every split is floored, and
   the remainder of the mint, at most one quantum per
   recipient, routes to the rounding reserve, so the units
   an event mints sum to the exact floored total.

A month tick sweeps unallocated cash into custodied
principal, accrues simulated growth on principal, runs a
distribution round, and, on the settlement interval, runs
the settlement sweep. Every month end reconciles the fund
accounts against the unit ledger.

Surplus contributions are the second contribution source
(see ladder.py). A participant contributes declared surplus
cash into the same fund; the contribution is collected by
the fund and mints units at the same NAV, split by the same
sweat equity band, floored the same way, with the remainder
to the same rounding reserve, so a dollar of surplus and a
dollar of licensing revenue are indistinguishable in the
accounts once minted. The gate is provenance, as it is for
data: only a participant whose surplus declaration is
attested in the contribution month mints. Unattested or
revoked-attestation surplus is recorded in the surplus log
with its reason and mints zero, and canary participants
mint zero on this source as on the data source. Surplus
contributions carry no buyer, no cohort floor, and no
metering ledger row: they are not licensed access. They are
recorded in the engine's surplus log, and the fund journal
carries them as collections with a surplus memo.
"""

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

from . import catalog, equity, quantize
from .distribute import PayoutTracker, distribution_round, settlement_sweep
from .fund import CENT, Fund
from .ledger import Ledger


class EngineError(Exception):
    """Raised when an access event is rejected by a platform rule."""


@dataclass
class EngineConfig:
    band: Decimal = equity.DEFAULT_BAND
    half_life_months: int = 6
    base_query_fee: Decimal = Decimal("2.00")
    per_record_fee: Decimal = Decimal("0.01")
    growth_rate_monthly: Decimal = Decimal("0.02")
    payout_floor: Decimal = Decimal("25.00")
    settlement_interval_months: int = 12
    min_cohort_size: int = 40
    max_events_per_buyer_per_epoch: int = 40
    lease_ttl_hours: int = 72
    reporting_threshold: Decimal = Decimal("600.00")

    def as_dict(self):
        return {
            "band": str(self.band),
            "half_life_months": self.half_life_months,
            "base_query_fee": str(self.base_query_fee),
            "per_record_fee": str(self.per_record_fee),
            "growth_rate_monthly": str(self.growth_rate_monthly),
            "payout_floor": str(self.payout_floor),
            "settlement_interval_months": self.settlement_interval_months,
            "min_cohort_size": self.min_cohort_size,
            "max_events_per_buyer_per_epoch":
                self.max_events_per_buyer_per_epoch,
            "lease_ttl_hours": self.lease_ttl_hours,
            "reporting_threshold": str(self.reporting_threshold),
        }


def price_event(entries, base_fee, reach_fee):
    """The price of an event from its reached entries.

    entries: [{"categories": {code: registered volume}}, ...]
    A pure function: the same entries always price the same,
    which is what makes a buyer invoice exactly recomputable
    from the ledger rows.
    """
    total = Decimal(base_fee)
    for entry in entries:
        for code, volume in entry["categories"].items():
            total += (
                Decimal(reach_fee)
                * catalog.get(code).tier_multiplier
                * Decimal(volume)
            )
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def _derive_key(buyer_id, month, purpose, reach):
    canonical = json.dumps(
        {
            "buyer_id": buyer_id,
            "month": month,
            "purpose": purpose,
            "reach": sorted(
                [pid, sorted(codes)] for pid, codes in reach
            ),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return "derived:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class Engine:
    def __init__(self, registry, config=None):
        self.registry = registry
        self.config = config or EngineConfig()
        self.ledger = Ledger()
        self.units = quantize.UnitLedger()
        self.fund = Fund()
        self.tracker = PayoutTracker()
        self.distribution_log = []
        self.settlement_log = []
        self.surplus_log = []
        self._reached_history = []

    # -- derived values -------------------------------------------

    def nav(self):
        return self.fund.nav(self.units.total_units())

    def reconcile(self):
        return self.fund.reconcile(self.units, equity.HOLDER_ID)

    @property
    def surplus_total(self):
        """Total surplus cash accepted into the fund (minted
        contributions only; refused contributions move no
        money). A part of the fund's cumulative collections,
        reported separately in the disclosure export."""
        return sum(
            (
                Decimal(record["amount"])
                for record in self.surplus_log
                if record["minted"]
            ),
            Decimal("0"),
        )

    # -- access events ----------------------------------------------

    def process_access(self, month, buyer_id, purpose, reach,
                       idempotency_key=None):
        """Process one licensed access event. Returns a receipt.

        reach: a list of (participant_id, [category codes]).
        Raises EngineError when a platform rule rejects the
        event; a rejected event writes nothing.
        """
        cfg = self.config
        if idempotency_key is None:
            idempotency_key = _derive_key(buyer_id, month, purpose, reach)
        existing = self.ledger.find_by_key(idempotency_key)
        if existing is not None:
            return {
                "seq": existing["seq"],
                "month": existing["month"],
                "buyer_id": buyer_id,
                "purpose": purpose,
                "price": existing["price"],
                "idempotency_key": idempotency_key,
                "participants_reached": len(existing["entries"]),
                "replayed": True,
            }
        if buyer_id not in self.registry.buyers:
            raise EngineError("unknown buyer: %s" % buyer_id)
        for _pid, codes in reach:
            for code in codes:
                entry = None
                try:
                    entry = catalog.get(code)
                except KeyError:
                    raise EngineError("unknown category: %s" % code)
                if not entry.licensable:
                    raise EngineError(
                        "category %s is not licensable in v1" % code
                    )
        entries = []
        granted_reach = []
        for participant_id, codes in reach:
            if participant_id not in self.registry.participants:
                raise EngineError(
                    "unknown participant: %s" % participant_id
                )
            categories = {}
            kept = []
            for code in codes:
                if not self.registry.has_active_grant(
                    participant_id, code, purpose, month
                ):
                    continue
                volume = self.registry.volume(participant_id, code)
                records = volume.records if volume is not None else 0
                if records <= 0:
                    continue
                categories[code] = records
                kept.append(code)
            if categories:
                entries.append(
                    {
                        "commitment": self.registry.commitment(
                            participant_id, month
                        ),
                        "categories": categories,
                    }
                )
                granted_reach.append((participant_id, kept))
        if len(entries) < cfg.min_cohort_size:
            raise EngineError(
                "cohort of %d is below the minimum cohort size %d"
                % (len(entries), cfg.min_cohort_size)
            )
        reached_set = frozenset(
            participant_id for participant_id, _kept in granted_reach
        )
        for prior_buyer, prior_month, prior_set in self._reached_history:
            if prior_buyer == buyer_id and prior_month == month:
                difference = len(reached_set.symmetric_difference(prior_set))
                if difference < cfg.min_cohort_size:
                    raise EngineError(
                        "differencing guard: reached set differs from a "
                        "prior event by %d, below the minimum cohort "
                        "size %d" % (difference, cfg.min_cohort_size)
                    )
        if (
            self.ledger.buyer_event_count(buyer_id, month)
            >= cfg.max_events_per_buyer_per_epoch
        ):
            raise EngineError(
                "buyer %s exceeds its per-epoch event budget" % buyer_id
            )
        price = price_event(entries, cfg.base_query_fee, cfg.per_record_fee)
        nav_at_event = self.nav()
        row = self.ledger.append(
            month, buyer_id, purpose, entries,
            cfg.base_query_fee, cfg.per_record_fee, price,
            idempotency_key, cfg.lease_ttl_hours,
        )
        self._reached_history.append((buyer_id, month, reached_set))
        self.fund.collect(price, month, memo="event:%d" % row["seq"])
        ref = "event:%d" % row["seq"]
        mint_total = (price / nav_at_event).quantize(
            quantize.UNIT_QUANTUM, rounding=ROUND_DOWN
        )
        platform_raw, _pool_raw = equity.split_mint(mint_total, cfg.band)
        platform_minted = self.units.mint(
            equity.HOLDER_ID, platform_raw, month, ref
        )
        pool_units = mint_total - platform_minted
        weights = quantize.event_weights(
            self.registry, granted_reach, purpose, month,
            cfg.half_life_months,
        )
        total_weight = sum(weights.values(), Decimal("0"))
        participants_minted = Decimal("0")
        if total_weight > 0:
            for participant_id, weight in weights.items():
                if weight <= 0:
                    continue
                share = pool_units * (weight / total_weight)
                participants_minted += self.units.mint(
                    participant_id, share, month, ref
                )
        reserve = mint_total - platform_minted - participants_minted
        if reserve > 0:
            self.units.mint(
                quantize.RESERVE_HOLDER_ID, reserve, month, ref
            )
        return {
            "seq": row["seq"],
            "month": month,
            "buyer_id": buyer_id,
            "purpose": purpose,
            "price": str(price),
            "idempotency_key": idempotency_key,
            "participants_reached": len(entries),
            "replayed": False,
        }

    # -- surplus contributions --------------------------------------

    def contribute_surplus(self, month, participant_id, amount):
        """Contribute declared surplus cash into the fund.

        Returns a receipt. An attested contribution is
        collected by the fund and mints amount / NAV units,
        split exactly as an access event's mint is split:
        the sweat equity band to the platform, the rest to
        the contributor, split remainders to the rounding
        reserve, so the mint sums exactly. A contribution
        whose declaration is missing, unattested, or revoked
        in the month is recorded in the surplus log with its
        reason and mints zero; no money moves. Canary
        participants mint zero, as on the data source.
        """
        cfg = self.config
        amount = Decimal(amount)
        if amount <= 0:
            raise EngineError("surplus contribution must be positive")
        if participant_id not in self.registry.participants:
            raise EngineError("unknown participant: %s" % participant_id)
        participant = self.registry.participants[participant_id]
        profile = self.registry.surplus_profile(participant_id)
        record = {
            "month": month,
            "participant_id": participant_id,
            "amount": str(amount),
            "nav": None,
            "units_minted": "0",
            "platform_units": "0",
            "minted": False,
            "reason": None,
        }
        if participant.canary:
            record["reason"] = "canary"
            self.surplus_log.append(record)
            return dict(record)
        if profile is None:
            record["reason"] = "no_declaration"
            self.surplus_log.append(record)
            return dict(record)
        if not profile.attested_at(month):
            record["reason"] = (
                "attestation_revoked"
                if profile.attestation_revoked_month is not None
                and month >= profile.attestation_revoked_month
                else "unattested"
            )
            self.surplus_log.append(record)
            return dict(record)
        nav_at_contribution = self.nav()
        self.fund.collect(
            amount, month, memo="surplus:%s" % participant_id
        )
        ref = "surplus:%s" % participant_id
        mint_total = (amount / nav_at_contribution).quantize(
            quantize.UNIT_QUANTUM, rounding=ROUND_DOWN
        )
        platform_raw, _pool_raw = equity.split_mint(mint_total, cfg.band)
        platform_minted = self.units.mint(
            equity.HOLDER_ID, platform_raw, month, ref
        )
        remainder = mint_total - platform_minted
        participant_minted = self.units.mint(
            participant_id, remainder, month, ref
        )
        reserve = mint_total - platform_minted - participant_minted
        if reserve > 0:
            self.units.mint(
                quantize.RESERVE_HOLDER_ID, reserve, month, ref
            )
        record.update(
            {
                "nav": str(nav_at_contribution),
                "units_minted": str(participant_minted),
                "platform_units": str(platform_minted),
                "minted": True,
            }
        )
        self.surplus_log.append(record)
        return dict(record)

    # -- month tick ---------------------------------------------------

    def month_tick(self, month):
        """Close a logical month: sweep, accrue, distribute,
        settle if due, reconcile. Returns the month summary."""
        cfg = self.config
        swept = self.fund.sweep_to_custody(month)
        growth = self.fund.accrue_growth(cfg.growth_rate_monthly, month)
        nav = self.nav()
        distributions = distribution_round(
            self.fund, self.units, self.registry, nav, month,
            cfg.payout_floor, cfg.reporting_threshold, self.tracker,
        )
        self.distribution_log.extend(distributions)
        settlements = []
        if (
            cfg.settlement_interval_months > 0
            and month > 0
            and month % cfg.settlement_interval_months == 0
        ):
            settlements = settlement_sweep(
                self.fund, self.units, self.registry, self.nav(), month,
                cfg.payout_floor,
            )
            self.settlement_log.extend(settlements)
        reconciliation = self.reconcile()
        return {
            "month": month,
            "swept": str(swept),
            "growth": str(growth),
            "surplus_contributions": str(
                sum(
                    (
                        Decimal(record["amount"])
                        for record in self.surplus_log
                        if record["month"] == month and record["minted"]
                    ),
                    Decimal("0"),
                )
            ),
            "fund_value": str(self.fund.value),
            "total_units": str(self.units.total_units()),
            "nav": str(self.nav()),
            "distributions": distributions,
            "settlements": settlements,
            "reconciliation_clean": reconciliation["clean"],
            "reconciliation_residual": reconciliation["residual"],
        }
