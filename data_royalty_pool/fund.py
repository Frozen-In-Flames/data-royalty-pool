"""The pooled fund: double-entry accounts over one pool.

All licensing revenue is collected into a single fund. This
module is that fund's book of account, kept as named
double-entry accounts:

Asset accounts (what the fund holds):
- Unallocated Cash: collections not yet swept.
- Custodied Principal: value swept into custody (the
  money-market and treasury-bill position, in production).
- Accrued Yield: growth earned and not yet distributed.

Liability pools (where the value came from), tracked in a
sub-ledger from day one because the cooperative's tax
treatment distinguishes the two sources:
- Licensing Patronage Pool: credited by buyer collections
  (patronage-sourced income).
- Treasury Yield Pool: credited by growth accruals
  (non-patronage investment income).

The two decompositions coincide: Accrued Yield the asset
and the Treasury Yield Pool the liability are credited by
the same accruals and debited by the same yield parts, so
they are equal at all times, and the patronage pool equals
cash plus custodied principal. Every payout records its
composition across the two pools pro-rata to their current
shares of fund value, and the pools are debited by those
parts, so a unit redemption extinguishes patronage and
yield claims in the fund's own proportions.

Claim accounts (whose the value is):
- Participant NAV Liability: participant units x NAV.
- Platform Sweat-Equity Units (value): platform units x NAV.

Every operation posts a journal entry: the asset-account
movements and the change in claims, recorded together.
Money is Decimal, exact to the cent on every posting.
Growth is simulated in v1: a stated monthly rate applied to
principal (Unallocated Cash plus Custodied Principal), so
yield does not compound on itself inside a period.

Net asset value per unit is total value over total units,
with a genesis NAV of 1.00 while no units exist. Units are
minted and retired at NAV (see engine.py and distribute.py),
which leaves NAV unchanged by issuance and distribution;
only growth moves it.

Reconciliation is a function, not an assertion: reconcile()
recomputes the claim accounts from the unit ledger and
reports the residual against the asset accounts. Unit
quantization (see quantize.py) bounds that residual below
one cent; the report shows it rather than hiding it.
"""

from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP

CENT = Decimal("0.01")
GENESIS_NAV = Decimal("1.00")

ACCOUNT_UNALLOCATED_CASH = "unallocated_cash"
ACCOUNT_CUSTODIED_PRINCIPAL = "custodied_principal"
ACCOUNT_ACCRUED_YIELD = "accrued_yield"

ASSET_ACCOUNTS = (
    ACCOUNT_UNALLOCATED_CASH,
    ACCOUNT_CUSTODIED_PRINCIPAL,
    ACCOUNT_ACCRUED_YIELD,
)


class FundError(Exception):
    """Raised when a fund operation would break the accounts."""


class Fund:
    def __init__(self):
        self.accounts = {name: Decimal("0") for name in ASSET_ACCOUNTS}
        self.journal = []
        self.patronage_pool = Decimal("0")
        self.yield_pool = Decimal("0")
        self.cumulative_collections = Decimal("0")
        self.cumulative_growth = Decimal("0")
        self.cumulative_distributions = Decimal("0")
        self.cumulative_settlements = Decimal("0")

    # -- derived values -------------------------------------------

    @property
    def value(self):
        """Total fund value: the sum of the asset accounts."""
        total = Decimal("0")
        for name in ASSET_ACCOUNTS:
            total += self.accounts[name]
        return total

    @property
    def principal(self):
        """Cash plus custodied principal: the base growth
        accrues on, excluding yield already accrued."""
        return (
            self.accounts[ACCOUNT_UNALLOCATED_CASH]
            + self.accounts[ACCOUNT_CUSTODIED_PRINCIPAL]
        )

    @property
    def growth_available(self):
        """Growth not yet distributed: the Treasury Yield Pool
        balance, equal at all times to the Accrued Yield asset
        account (both are credited by the same accruals and
        debited by the same yield parts)."""
        return self.yield_pool

    def nav(self, total_units):
        """Net asset value per unit at a unit count."""
        if total_units <= 0:
            return GENESIS_NAV
        return self.value / total_units

    # -- journal ----------------------------------------------------

    def _post(self, month, operation, postings, claims_delta, memo):
        entry = {
            "seq": len(self.journal),
            "month": month,
            "operation": operation,
            "postings": {k: str(v) for k, v in postings.items()},
            "claims_delta": str(claims_delta),
            "memo": memo,
        }
        self.journal.append(entry)
        return entry

    # -- operations ---------------------------------------------------

    def collect(self, amount, month, memo=""):
        """Record licensing revenue in: Unallocated Cash rises,
        and claims rise by the same amount (units are minted
        against it at NAV by the engine)."""
        amount = Decimal(amount)
        if amount < 0:
            raise FundError("collection cannot be negative")
        self.accounts[ACCOUNT_UNALLOCATED_CASH] += amount
        self.patronage_pool += amount
        self.cumulative_collections += amount
        self._post(
            month, "collect",
            {ACCOUNT_UNALLOCATED_CASH: amount}, amount, memo,
        )

    def sweep_to_custody(self, month, memo=""):
        """Move all Unallocated Cash into Custodied Principal.
        An asset-to-asset posting; total value is unchanged."""
        amount = self.accounts[ACCOUNT_UNALLOCATED_CASH]
        if amount == 0:
            return Decimal("0")
        self.accounts[ACCOUNT_UNALLOCATED_CASH] = Decimal("0")
        self.accounts[ACCOUNT_CUSTODIED_PRINCIPAL] += amount
        self._post(
            month, "sweep_to_custody",
            {
                ACCOUNT_UNALLOCATED_CASH: -amount,
                ACCOUNT_CUSTODIED_PRINCIPAL: amount,
            },
            Decimal("0"), memo,
        )
        return amount

    def accrue_growth(self, rate, month, memo=""):
        """Accrue one period of simulated growth on principal.

        The increment is rounded to the cent when posted, and
        the posted increment is what every later figure uses,
        so the accounts conserve exactly.
        """
        rate = Decimal(rate)
        increment = (self.principal * rate).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if increment == 0:
            return Decimal("0")
        self.accounts[ACCOUNT_ACCRUED_YIELD] += increment
        self.yield_pool += increment
        self.cumulative_growth += increment
        self._post(
            month, "accrue_growth",
            {ACCOUNT_ACCRUED_YIELD: increment}, increment, memo,
        )
        return increment

    def composition(self, amount):
        """Split a payout into (patronage_part, yield_part),
        pro-rata to the two liability pools' current shares of
        fund value. The patronage part is floored to the cent
        and the yield part takes the remainder, so the parts
        always sum to the amount exactly."""
        amount = Decimal(amount)
        if self.value <= 0 or amount <= 0:
            return Decimal("0"), amount
        patronage_part = (
            amount * self.patronage_pool / self.value
        ).quantize(CENT, rounding=ROUND_DOWN)
        return patronage_part, amount - patronage_part

    def _pay_out(self, amount, month, operation, memo):
        """Post a payout of the amount: debit the liability
        pools by the payout's composition, and debit the asset
        accounts by the same parts (yield part against Accrued
        Yield; patronage part against Unallocated Cash first
        and Custodied Principal second). Returns the
        composition (patronage_part, yield_part)."""
        patronage_part, yield_part = self.composition(amount)
        self.patronage_pool -= patronage_part
        self.yield_pool -= yield_part
        postings = {}
        if yield_part:
            self.accounts[ACCOUNT_ACCRUED_YIELD] -= yield_part
            postings[ACCOUNT_ACCRUED_YIELD] = -yield_part
        remaining = patronage_part
        from_cash = min(
            remaining, self.accounts[ACCOUNT_UNALLOCATED_CASH]
        )
        if from_cash:
            self.accounts[ACCOUNT_UNALLOCATED_CASH] -= from_cash
            postings[ACCOUNT_UNALLOCATED_CASH] = -from_cash
            remaining -= from_cash
        if remaining:
            self.accounts[ACCOUNT_CUSTODIED_PRINCIPAL] -= remaining
            postings[ACCOUNT_CUSTODIED_PRINCIPAL] = -remaining
        self._post(month, operation, postings, -amount, memo)
        return patronage_part, yield_part

    def pay_distribution(self, amount, month, memo=""):
        """Pay a distribution, measured against the Treasury
        Yield Pool. Returns the payout's composition across
        the patronage and yield pools."""
        amount = Decimal(amount)
        if amount < 0:
            raise FundError("distribution cannot be negative")
        if amount > self.yield_pool:
            raise FundError("distribution exceeds the yield pool")
        parts = self._pay_out(amount, month, "pay_distribution", memo)
        self.cumulative_distributions += amount
        return parts

    def pay_settlement(self, amount, month, memo=""):
        """Settle an exited account's full balance at NAV.
        Returns the payout's composition across the patronage
        and yield pools."""
        amount = Decimal(amount)
        if amount < 0:
            raise FundError("settlement cannot be negative")
        if amount > self.value:
            raise FundError("settlement exceeds fund value")
        parts = self._pay_out(amount, month, "pay_settlement", memo)
        self.cumulative_settlements += amount
        return parts

    # -- reconciliation ---------------------------------------------

    def reconcile(self, unit_ledger, platform_holder_id):
        """Recompute the claim accounts from the unit ledger and
        compare them against the asset accounts.

        Returns a report dict. clean is True when the residual
        is below one cent: the bound set by unit quantization
        dust (see quantize.py), reported rather than hidden.
        """
        total_units = unit_ledger.total_units()
        nav = self.nav(total_units)
        platform_units = unit_ledger.balance(platform_holder_id)
        platform_value = platform_units * nav
        participant_liability = (total_units - platform_units) * nav
        claims_total = participant_liability + platform_value
        residual = self.value - claims_total
        identity = (
            self.cumulative_collections
            + self.cumulative_growth
            - self.cumulative_distributions
            - self.cumulative_settlements
        )
        pools_total = self.patronage_pool + self.yield_pool
        return {
            "accounts": {k: str(v) for k, v in self.accounts.items()},
            "total_value": str(self.value),
            "total_units": str(total_units),
            "nav": str(nav),
            "participant_nav_liability": str(participant_liability),
            "platform_sweat_equity_value": str(platform_value),
            "claims_total": str(claims_total),
            "residual": str(residual),
            "licensing_patronage_pool": str(self.patronage_pool),
            "treasury_yield_pool": str(self.yield_pool),
            "pools_total": str(pools_total),
            "pools_residual": str(self.value - pools_total),
            "collections_growth_identity": str(identity),
            "identity_residual": str(self.value - identity),
            "clean": abs(residual) < CENT
            and self.value == identity
            and pools_total == self.value,
        }
