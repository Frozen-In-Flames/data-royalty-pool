# Data Royalty Pool

A royalty collection, pooling, and distribution platform
for personal data: a consent registry, a pseudonymous
metering ledger, a quantization engine that turns metered
contribution into units, a pooled fund kept as double-entry
accounts, and a distribution engine that pays out of growth
in exact proportion to contribution.

Version 1 is the platform and its accounting engine, proven
on a deterministic synthetic population. The fund's growth
is simulated at a stated rate, every participant and buyer
is synthetic, no real data is collected or licensed, and no
real money moves.

## Problem statement

Privacy policies across the data economy disclose, in
substantially identical language, that personal information
in statutory categories is sold or licensed to third
parties: identifiers (Category A), personal information
categories established by applicable state laws (Category
B), protected classification characteristics (Category C),
internet or other similar network activities (Category F),
professional or employment-related information (Category
I), and sensitive personal information (Category L).

Every party to those transactions is compensated except the
party the asset describes. The person whose identifiers,
browsing, and employment history are traded receives no
royalty, no accounting, and no auditable record of the
trade.

## Root cause

The defect is not the transaction. Data licensing is a
legitimate market, and metered, consented access is the
form of it that privacy law is making scarce and therefore
valuable. The defect is structural, in three parts:

1. Consent is extracted once, as a waiver embedded in terms
   of service, and functions as an uncompensated,
   irrevocable-in-practice transfer of a revenue-bearing
   asset. There is no licensing layer between the data
   subject and the buyer.
2. Paid individually at the moment of each transaction, a
   person's royalty rounds to zero. Per-person amounts are
   negligible and aggregate amounts are large, and any
   system that pays per transaction inherits the negligible
   side of that split. There is no pooling layer.
3. Without metering, there is nothing to divide by. A pool
   with no per-person accounting of what was used cannot be
   distributed in proportion to contribution, only by
   assertion. There is no unit layer.

## Design

The platform composes three mechanisms that are each proven
in another domain, directed at an asset class that has
never had them:

- A collection society, on the performing rights model, to
  license and meter access and to collect the revenue.
- A pooled fund, on the permanent fund model, to aggregate
  individually negligible royalties into a balance large
  enough to grow and to distribute from its growth.
- Unit accounting, on the cooperative patronage model, to
  distribute proceeds in exact proportion to metered
  contribution.

Each mechanism covers the weakness of the others. Metering
without pooling produces micropayments too small to matter.
Pooling without metering produces a fund no one can divide
fairly. Units without a ledger are unverifiable. A fund
without growth-based distribution is a pass-through with
extra steps. A platform paid in cash fees has an incentive
opposed to its participants; a platform paid in units of
the same fund has the same incentive, stated in the same
arithmetic. The fund is also the trust surface: one pool,
one ledger, one unit price, auditable by every participant
whose money it is.

Two properties are load-bearing throughout:

- Consent is a revocable license, never a waiver.
  Revocation stops future licensed access and future unit
  minting immediately, from whatever channel it arrives,
  and reaches nothing already accrued: units and earnings
  recorded while the license stood are permanent.
- The platform takes no cash skim. Its compensation is a
  band fraction (default 0.15, inside the established 10 to
  20 percent band) of every unit mint, issued in the same
  ledger, at the same NAV, on the same schedule as every
  participant's units.

## Methods

The package is pure Python 3, standard library only. Money
is Decimal throughout and exact to the cent on every
posting; time is a logical clock of months, so every run is
deterministic. Modules by responsibility:

- `catalog.py`: the six disclosed categories as the schema
  of record, each with a quantization weight and a pricing
  tier multiplier. Categories A, B, F, and I are licensable
  in v1. Categories C and L are in the schema and are not
  licensable: the registry refuses grants for them and the
  engine rejects any event that names them.
- `registry.py`: the consent registry. Registration is age
  gated (an attested age below 16 is rejected before any
  data is recorded). Grants are signed, timestamped records
  carrying the consumer-directed instruction the participant
  affirmed; revocations are signed records carrying their
  source channel (dashboard, gpc, drop, direct). Registered
  volume is a set of content-hashed items, so registering
  the same item twice credits zero additional volume. Each
  volume carries its last refresh month and its provenance
  attestation.
- `ledger.py`: the append-only metering ledger. Every row
  is hash-chained to the previous row, so altering any
  recorded field breaks verification. Rows contain no raw
  participant identifiers: a participant appears as a
  commitment, a salted hash under the epoch salt, which the
  participant can verify and no one else can resolve. Every
  event carries an idempotency key (a replayed submission
  is a no-op) and an output lease TTL in hours, recorded as
  metadata.
- `quantize.py`: the quantization engine. An event's weight
  for a participant is the sum over categories of category
  weight times effective volume. Effective volume is
  registered volume times a recency factor, and zero when
  the volume is unattested: provenance is the gate. The
  recency factor is exactly 1 inside the full-weight window
  (90 logical days after attestation or refresh) and decays
  with a six month half-life measured from the end of the
  window. Canary participants are filtered out before
  weights are normalized and receive zero units.
- `fund.py`: the pooled fund as double-entry accounts.
  Asset accounts are Unallocated Cash, Custodied Principal,
  and Accrued Yield. A liability sub-ledger tracks the
  Licensing Patronage Pool (credited by collections) and
  the Treasury Yield Pool (credited by growth accruals)
  separately from day one, because the two sources are
  treated differently; every payout records its composition
  across the pools pro-rata and debits them by those parts.
  A reconciliation function recomputes the claim accounts
  (participant NAV liability, platform sweat-equity value)
  from the unit ledger and reports the residual.
- `distribute.py`: distributions and settlement. A round
  divides the Treasury Yield Pool strictly by units and
  releases a share only when it crosses the payout floor;
  paying retires units worth the payment at current NAV.
  When a participant's cumulative payouts in a logical year
  would cross the reporting threshold and the participant
  is not verified for payout, the distribution is held with
  its reason recorded (state: compliance hold) while the
  units stay invested and keep earning. A periodic
  settlement sweep pays exited accounts whose whole balance
  sits below the floor, at NAV, and retires their units, so
  small exited balances are never stranded.
- `equity.py`: the sweat equity split of each mint.
- `engine.py`: the gates, in order: idempotency, category
  scope, consent, the cohort floor (an event reaching fewer
  than K = 40 participants is rejected), the differencing
  guard (an event whose reached set differs from any prior
  event by the same buyer in the same epoch by fewer than K
  participants is rejected), the per-buyer per-epoch event
  budget, tiered pricing (a base query fee plus a per-record
  reach fee times tier multiplier times volume, a pure
  function of the event), and minting at NAV. Minting is
  floored to the unit quantum at every split, and the
  remainder routes to a rounding reserve account, so the
  units an event mints sum exactly.
- `reporting.py`: the disclosure export (categories
  licensed with event counts and attributed revenue, buyers
  with totals, revocations by source with turnaround,
  distribution totals, the pool split, reconciliation
  status, the lease policy) and the canary report (every
  event whose reached set included a canary, with buyer and
  event identified).
- `scenario.py`: the proof scenario, described below.

## Verification

The v1 proof obligation is the ledger arithmetic, end to
end, and it is discharged by an 80-test unittest suite plus
the scenario record. The suite proves, among the full list
in `tests/`:

- Conservation: collections plus growth equals
  distributions plus settlements plus residual value, to
  the cent, in unit tests and in the scenario.
- Every distribution divides strictly by units, recomputed
  independently in the test.
- Pool composition: after a distribution, both liability
  pool balances match an independently recomputed pro-rata
  decomposition, and reconciliation shows the split.
- Rounding reserve: the units an event mints equal
  participant units plus platform units plus reserve units,
  exactly.
- Mint-at-NAV non-dilution: a late mint does not change an
  early participant's value, and NAV is identical with and
  without canaries in the reached set.
- Revocation: no minting after revocation; accrued units
  and value unchanged; a held participant who revokes keeps
  the held position intact and remains under the settlement
  rule on schedule.
- Freshness: hand-computed cases inside the window (factor
  exactly 1) and outside it (exactly one half-life), and a
  stale participant minting exactly half a refreshed twin's
  units at a one half-life distance.
- Provenance: unattested volume mints zero; after
  attestation the same reach mints normally.
- Sweat equity: platform units minted are the band fraction
  of all units minted, in the same ledger.
- Payout floor and settlement: nothing pays below the
  floor; a below-floor exited account settles to zero; an
  above-floor exited account and a below-floor active
  account are untouched by the sweep.
- Compliance hold: an unverified participant crossing the
  reporting threshold is held, a verified one pays, and a
  held participant's units keep gaining value as yield
  accrues.
- Ledger integrity and privacy: tampering breaks the hash
  chain; no raw participant identifier appears in any
  serialized row; commitment verification succeeds for the
  owner and fails for anyone else; category C and L grants
  fail and events naming them are rejected without a row.
- Engine gates: replayed events change nothing; sub-floor
  cohorts and differencing cohorts are rejected without a
  row or a mint; buyer budgets bind per epoch; a buyer's
  invoice equals the recomputed sum of its rows.

The scenario (`scripts/run_scenario.py`, record at
`results/scenario_run.json`) runs 54 synthetic participants
(52 real profiles and 2 canaries) and 4 synthetic buyers
through 40 licensed events over twelve logical months, and
asserts reconciliation at every month end. Headline
figures, all simulated: collections $46,378.24; growth
$5,918.40 at the stated 2 percent monthly simulation rate;
distributions $21,131.33; one settlement of $9.55; residual
fund value $31,155.76; NAV per unit from the genesis 1.00
to 1.2530. The refreshed participant ends with 1.39 times
the units of an identical participant who never refreshed.
The unverified high-volume participant accumulates 8 held
distributions totaling $1,427.12. The demo page
(`docs/index.html`, generated by `scripts/make_demo.py`)
renders the full record, including the complete ledger.

## Limits of v1

Stated plainly:

- The fund is simulated. Growth is a stated rate applied to
  principal, not market return; no assets are held and no
  yield is earned.
- All participants, buyers, volumes, and events are
  synthetic. No real data is collected, licensed, or sold,
  and no real money moves.
- The fund's legal wrapper (cooperative patronage
  structure, patronage versus non-patronage yield
  treatment), production buyer pricing, data broker
  registration, and identity verification at payout are
  launch decisions recorded in the design sheet. They are
  not implemented here, and nothing in this repository is a
  fund product or an investment.
- Categories C and L are excluded from licensing in v1 by
  design; they return in a later version as an isolated
  sub-pool.
- The differencing guard compares reached sets exactly.
  Production replaces it with sketches over a rolling
  window, and adds compute-to-data execution and
  differential privacy on top of the floor this version
  enforces. Those are architecture, recorded in the design
  sheet, and are not v1 code.
- The output lease TTL is recorded metadata in v1; there
  are no outputs to expire, and no purge or webhook
  machinery is implemented.

## Running

```sh
python3 -m unittest discover -s tests     # the proof suite
python3 scripts/run_scenario.py           # write results/scenario_run.json
python3 scripts/make_demo.py              # write docs/index.html
python3 -m data_royalty_pool demo         # scenario, with a summary
python3 -m data_royalty_pool statement fund
python3 -m data_royalty_pool statement participant P06
```

## Layout

```
data_royalty_pool/   the package (registry, catalog, ledger,
                     quantize, fund, distribute, equity,
                     engine, reporting, scenario, CLI)
tests/               the unittest proof suite (80 tests)
scripts/             run_scenario.py, make_demo.py
results/             scenario_run.json, the proof record
docs/                index.html, the generated demo
```

## License

Apache-2.0. See `LICENSE`.
