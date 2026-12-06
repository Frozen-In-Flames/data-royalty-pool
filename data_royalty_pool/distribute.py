"""Distributions and settlement: paying out of growth.

A distribution round divides the fund's accrued yield among
unitholders strictly by units: each holder's share is their
units over total units, times the yield available at the
start of the round. A share is released only when it crosses
the payout floor, so no one is paid an amount smaller than
the dignity of receiving it. Paying retires units worth the
payment at current NAV, which leaves NAV unchanged and
reduces the holder's claim on future growth by exactly what
they were paid.

Each payment records its composition across the fund's two
liability pools, the Licensing Patronage Pool and the
Treasury Yield Pool, pro-rata to their shares of fund value
at the moment of payment (see fund.py).

Two rules qualify the round, both recorded on the
distribution record rather than applied silently:

- Compliance hold. When a participant's cumulative payouts
  within a logical year would cross the reporting threshold
  and the participant is not verified for payout, the
  distribution is held, with the reason recorded, instead of
  paid. A verified participant pays normally. The hold
  releases nothing and retires nothing: the units stay
  invested, keep earning yield as NAV rises, and the share
  is recomputed at the next round. A held participant who
  revokes keeps the held position intact; revocation stops
  future minting, not accrued value, and the settlement
  sweep still applies on schedule under its own rule.

- Exited participants are still paid. Revocation stops
  future licensing and future minting; it does not forfeit
  accrued units, which keep compounding and keep receiving
  distributions under the normal floor rule.

Canary participants never appear here: they hold zero units
by construction (see quantize.py), so there is nothing to
suppress at distribution time.

Settlement is the companion sweep for exited accounts. On
the settlement interval, an exited participant whose whole
balance at NAV sits below the payout floor is paid that
full balance and their units retire to zero, so a small
exited balance is never permanently stranded in the fund.
An exited participant above the floor is untouched by the
sweep; the normal distribution rule already serves them.
"""

from decimal import Decimal, ROUND_DOWN

from .fund import CENT
from .quantize import PLATFORM_HOLDER_ID

STATUS_PAID = "paid"
STATUS_HELD = "held"
REASON_COMPLIANCE_HOLD = "compliance_hold"


class PayoutTracker:
    """Cumulative paid amounts per holder per logical year.

    The compliance hold is computed against this. A logical
    year is twelve logical months: year = month // 12.
    """

    def __init__(self):
        self._paid = {}

    @staticmethod
    def year_of(month):
        return month // 12

    def paid_in_year(self, holder_id, month):
        return self._paid.get((holder_id, self.year_of(month)), Decimal("0"))

    def record(self, holder_id, month, amount):
        key = (holder_id, self.year_of(month))
        self._paid[key] = self._paid.get(key, Decimal("0")) + amount

    def totals(self):
        result = {}
        for (holder_id, _year), amount in sorted(self._paid.items()):
            result[holder_id] = result.get(holder_id, Decimal("0")) + amount
        return result

    def paid_total(self, holder_id):
        """Cumulative paid amount for one holder, all years."""
        return self.totals().get(holder_id, Decimal("0"))


def distribution_round(fund, unit_ledger, registry, nav, month, floor,
                       reporting_threshold, tracker):
    """Run one distribution round. Returns a list of records,
    one per holder whose computed share was positive, each
    marked paid, held, or suppressed."""
    floor = Decimal(floor)
    reporting_threshold = Decimal(reporting_threshold)
    available = fund.growth_available
    total_units = unit_ledger.total_units()
    records = []
    if available <= 0 or total_units <= 0:
        return records
    for holder_id in unit_ledger.holders():
        units = unit_ledger.balance(holder_id)
        if units <= 0:
            continue
        share = (units / total_units) * available
        amount = share.quantize(CENT, rounding=ROUND_DOWN)
        if amount <= 0:
            continue
        record = {
            "month": month,
            "holder_id": holder_id,
            "amount": str(amount),
            "status": None,
            "reason": None,
            "patronage_part": None,
            "yield_part": None,
        }
        participant = registry.participants.get(holder_id)
        if amount < floor:
            continue
        if participant is not None and not participant.verified_for_payout:
            already = tracker.paid_in_year(holder_id, month)
            if already + amount > reporting_threshold:
                record["status"] = STATUS_HELD
                record["reason"] = REASON_COMPLIANCE_HOLD
                records.append(record)
                continue
        patronage_part, yield_part = fund.pay_distribution(
            amount, month, memo="distribution:%s" % holder_id
        )
        unit_ledger.retire(holder_id, amount / nav, month, "distribution")
        tracker.record(holder_id, month, amount)
        record["status"] = STATUS_PAID
        record["patronage_part"] = str(patronage_part)
        record["yield_part"] = str(yield_part)
        records.append(record)
    return records


def settlement_sweep(fund, unit_ledger, registry, nav, month, floor):
    """Settle exited accounts whose full balance is below the
    floor. Returns a list of settlement records."""
    floor = Decimal(floor)
    records = []
    if fund.value <= 0:
        return records
    for participant_id in sorted(registry.participants):
        if not registry.exited(participant_id):
            continue
        participant = registry.participants[participant_id]
        if participant.canary:
            continue
        units = unit_ledger.balance(participant_id)
        if units <= 0:
            continue
        balance = (units * nav).quantize(CENT, rounding=ROUND_DOWN)
        if balance <= 0 or balance >= floor:
            continue
        patronage_part, yield_part = fund.pay_settlement(
            balance, month, memo="settlement:%s" % participant_id
        )
        unit_ledger.retire(participant_id, units, month, "settlement")
        records.append(
            {
                "month": month,
                "participant_id": participant_id,
                "amount": str(balance),
                "patronage_part": str(patronage_part),
                "yield_part": str(yield_part),
                "units_retired": str(units),
            }
        )
    return records
