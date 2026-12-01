"""Quantization: turning metered contribution into units.

A participant's contribution is continuous. It varies by what
data they register (category), how much of it (volume), how
current it is (freshness), and how often the market uses it
(licensed access events). Units are the discrete quantum of
that contribution:

    weight for one event and category =
        category weight x effective volume

    effective volume =
        registered volume x recency factor, if attested
        0, if unattested

    recency factor = 0.5 ** (months since refresh / half-life)

Freshness is the retention mechanism stated as arithmetic: a
participant who keeps data current keeps its full weight; a
participant who lets it go stale watches the same volume earn
less with every passing half-life, without any rule needing
to be enforced by hand.

Units are issued at the fund's current net asset value per
unit (see engine.py): an event priced c at NAV n mints c / n
units in total, so issuing units never dilutes the holders
who were already there. The platform's sweat equity share is
its band fraction of each mint, recorded in this same unit
ledger under the same rules (see equity.py).

The UnitLedger is the accounting of record for units: every
mint and every retirement, with the metering ledger sequence
it came from. Balances derive from it and from nothing else.
"""

from decimal import Decimal, ROUND_DOWN

from . import catalog

#: Units are recorded to this precision. Split arithmetic is
#: floored to this quantum, and the remainder of every split
#: routes to the rounding reserve holder, so the units an
#: event mints sum exactly (see engine.py).
UNIT_QUANTUM = Decimal("0.00000001")

#: The platform's holder id in the unit ledger. Defined here
#: so every module agrees on it; equity.py owns its meaning.
PLATFORM_HOLDER_ID = "platform"

#: The rounding reserve's holder id. Split remainders accrue
#: here so conservation holds to the exact unit.
RESERVE_HOLDER_ID = "rounding_reserve"

#: The full-weight freshness window: 90 logical days at 30
#: days per logical month. Inside the window the recency
#: factor is exactly 1; decay is measured from its end. The
#: window is the deterministic re-verification contract
#: participants and buyers share: this is how long a verified
#: attribute stays at full weight.
FULL_WEIGHT_WINDOW_MONTHS = 3


def recency_factor(months_since_window_start, half_life_months,
                   window_months=FULL_WEIGHT_WINDOW_MONTHS):
    """The freshness multiplier for a volume.

    Exactly 1 inside the full-weight window (the first 90
    logical days after attestation or refresh), exactly 0.5
    one half-life after the window ends, exactly 0.25 two
    half-lives after.
    """
    if months_since_window_start <= window_months:
        return Decimal("1")
    exponent = Decimal(
        months_since_window_start - window_months
    ) / Decimal(half_life_months)
    return Decimal("0.5") ** exponent


def effective_volume(volume, at_month, half_life_months):
    """The volume a registered volume counts as in a month.

    Unattested volume counts as zero: provenance is the gate,
    and volume whose provenance is unverified earns nothing
    until it is attested. The freshness window runs from the
    most recent of the volume's attestation and its last
    refresh.
    """
    if volume is None or not volume.attested:
        return Decimal("0")
    window_start = volume.last_refreshed_month
    if volume.attested_month is not None:
        window_start = max(window_start, volume.attested_month)
    months_since = at_month - window_start
    factor = recency_factor(months_since, half_life_months)
    return Decimal(volume.records) * factor


def event_weights(registry, reach, purpose, at_month, half_life_months):
    """Quantization weights for one access event.

    reach: a list of (participant_id, [category codes]) pairs,
    already filtered by the engine to granted categories.
    Returns {participant_id: Decimal weight}. A participant
    whose grant was revoked before the event month has weight
    zero here regardless of the reach list, so revocation
    stops minting even if a stale reach list names them.

    Canary participants are filtered out before weights are
    normalized: they receive zero units, and the participant
    pool divides across real participants only, so a canary
    in a reached set can never absorb yield or dilute the
    NAV of anyone else.
    """
    weights = {}
    for participant_id, categories in reach:
        participant = registry.participants.get(participant_id)
        if participant is not None and participant.canary:
            continue
        total = Decimal("0")
        for code in categories:
            if not registry.has_active_grant(
                participant_id, code, purpose, at_month
            ):
                continue
            volume = registry.volume(participant_id, code)
            eff = effective_volume(volume, at_month, half_life_months)
            total += catalog.get(code).weight * eff
        weights[participant_id] = total
    return weights


class UnitLedger:
    """Mints and retirements of units, per holder, in order."""

    def __init__(self):
        self.records = []
        self._balances = {}
        self._minted = {}

    def _append(self, month, holder_id, kind, units_delta, ref):
        record = {
            "seq": len(self.records),
            "month": month,
            "holder_id": holder_id,
            "kind": kind,
            "units": str(units_delta),
            "ref": ref,
        }
        self.records.append(record)
        return record

    def mint(self, holder_id, units, month, ref):
        units = Decimal(units).quantize(UNIT_QUANTUM, rounding=ROUND_DOWN)
        if units <= 0:
            return Decimal("0")
        self._append(month, holder_id, "mint", units, ref)
        self._balances[holder_id] = (
            self._balances.get(holder_id, Decimal("0")) + units
        )
        self._minted[holder_id] = (
            self._minted.get(holder_id, Decimal("0")) + units
        )
        return units

    def retire(self, holder_id, units, month, ref):
        units = Decimal(units).quantize(UNIT_QUANTUM, rounding=ROUND_DOWN)
        balance = self._balances.get(holder_id, Decimal("0"))
        if units > balance:
            units = balance
        if units <= 0:
            return Decimal("0")
        self._append(month, holder_id, "retire", -units, ref)
        self._balances[holder_id] = balance - units
        return units

    def balance(self, holder_id):
        return self._balances.get(holder_id, Decimal("0"))

    def total_minted(self, holder_id):
        return self._minted.get(holder_id, Decimal("0"))

    def holders(self):
        return sorted(
            holder
            for holder, balance in self._balances.items()
            if balance > 0
        )

    def total_units(self):
        total = Decimal("0")
        for balance in self._balances.values():
            total += balance
        return total

    def total_minted_all(self):
        total = Decimal("0")
        for minted in self._minted.values():
            total += minted
        return total
