# v1.0.0: The Data Royalty Pool platform and accounting engine

## What is new

- A consent registry (`registry.py`): age-gated
  registration, signed grant records carrying the
  consumer-directed instruction the participant affirmed,
  signed revocation records carrying their source channel,
  and content-hash-deduplicated registered volume with
  provenance attestation and refresh timestamps.
- A category catalog (`catalog.py`): the six disclosed
  personal information categories as the schema of record.
  Categories A, B, F, and I are licensable; Categories C
  and L are in the schema and refused everywhere in v1.
- A pseudonymous metering ledger (`ledger.py`): append-only
  and hash-chained, with participants represented only by
  per-epoch salted commitments, an idempotency key on every
  event, and an output lease TTL recorded on every row.
- A quantization engine (`quantize.py`): contribution
  becomes units by category weight times effective volume,
  where effective volume is attested volume under a
  deterministic freshness contract (full weight for 90
  logical days after attestation or refresh, then a six
  month half-life decay). Canaries are filtered before
  normalization and receive zero units.
- A pooled fund (`fund.py`): double-entry asset accounts
  (Unallocated Cash, Custodied Principal, Accrued Yield)
  and a liability sub-ledger separating the Licensing
  Patronage Pool from the Treasury Yield Pool, with
  pro-rata payout composition and a reconciliation function
  that reports its residual.
- Distributions and settlement (`distribute.py`): payouts
  measured against the yield pool, divided strictly by
  units, released above a payout floor, held under a
  recorded compliance hold when an unverified participant
  would cross the reporting threshold, and a settlement
  sweep that clears below-floor exited balances at NAV.
- The engine (`engine.py`): idempotency, category scope,
  consent filtering, the cohort floor at K = 40, an
  exact-set differencing guard, per-buyer epoch budgets,
  tiered metered pricing as a pure function of the event,
  and minting at NAV with split remainders routed to a
  rounding reserve so unit conservation is exact.
- Reporting (`reporting.py`): a disclosure export whose
  every figure recomputes from the ledger, and a canary
  report attributing canary-reaching events to buyers.
- A proof scenario and demo: 54 synthetic participants and
  4 synthetic buyers over twelve logical months, the full
  record at `results/scenario_run.json`, and a generated
  demo page rendering it.

## Why

The data economy already sells the categories this
platform licenses; its own privacy policies disclose the
sales. What does not exist is the royalty layer: consent as
a revocable license instead of a waiver, metering that
makes contribution countable, pooling that makes per-person
royalties worth paying, and unit accounting that divides
the proceeds exactly. Each of those mechanisms is proven in
another domain (performing rights collection, permanent
funds, cooperative patronage). V1 builds the composition as
software and proves its arithmetic, because the arithmetic
is the part that must be right before anything else about
the system matters: if the ledger does not conserve, no
claim built on it means anything.

The amendments folded in during design review exist
because each one closes a hole the plainer version left
open. Minting at NAV closes dilution of early participants.
The rounding reserve closes unit conservation to the exact
quantum. The differencing guard closes the two-cohort
isolation attack that a cohort floor alone leaves open.
The patronage and yield pools are separated from day one
because the cooperative's tax treatment distinguishes the
sources, and retrofitting that split after money moves is
not possible. Canaries receive zero units, rather than
units whose distributions are suppressed, because a canary
that holds units is a leak in the NAV denominator whether
or not it is ever paid.

## Verification

- 80 unittest tests pass (`python3 -m unittest discover -s
  tests`), covering conservation to the cent, strictly
  by-units division recomputed independently, pro-rata pool
  composition, rounding reserve exactness, non-dilution,
  NAV identity with and without canaries, revocation and
  hold state transitions, freshness hand cases inside and
  outside the window, the provenance gate, the payout floor
  and settlement sweep in all branches, ledger tamper
  evidence and pseudonymity, category scope rejection, and
  every engine gate.
- The scenario asserts fund reconciliation at each of its
  twelve month ends and the money identity at the end, and
  writes the full record. Headline simulated figures:
  collections $46,378.24, growth $5,918.40, distributions
  $21,131.33, settlements $9.55, residual value $31,155.76,
  NAV per unit 1.00 to 1.2530.
- The generated demo was checked figure by figure against
  the scenario record.

## Limits

The fund is simulated at a stated rate; all participants
and buyers are synthetic; no real data is collected and no
real money moves. The legal wrapper, production pricing,
broker registration, and payout identity verification are
launch decisions, not code in this release. Categories C
and L are not licensable. The differencing guard is
exact-set; production privacy machinery (sketches,
compute-to-data execution, differential privacy) and the
revocation webhook protocol are specified in the design
sheet as architecture and are not implemented here.
