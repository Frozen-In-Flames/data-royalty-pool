# Data Royalty Pool

A royalty collection, pooling, and distribution platform
for personal data: a consent registry, a pseudonymous
metering ledger, a quantization engine that turns metered
contribution into units, a pooled fund kept as double-entry
accounts, and a distribution engine that pays out of growth
in exact proportion to contribution.

Version 1.1 adds a second contribution source into the same
machine: the Surplus Ladder Fund. Participants contribute
attested surplus cash (what is left after expenses), grouped
into cohorts by surplus band, each rung carrying a stated
vehicle, with delivery measured as rung ascent. One fund,
one unit ledger, one NAV: a dollar of surplus and a dollar
of licensing revenue are indistinguishable in the accounts
once minted.

The fund's growth is simulated at a stated rate, every
participant and buyer is synthetic, no real data is
collected or licensed, and no real money moves.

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

The surplus source runs on the same two properties, pointed
at cash instead of data. A surplus declaration is a
provenance record, attested in the same sense as registered
data volume, and its attestation is revocable with the same
prospective-only effect. What the ladder adds on top is
grouping and intent: members are grouped by what they can
spare rather than what they earn, each cohort's vehicle is
chosen to target the next rung up, and the system counts a
member as delivered when they climb at all. The full claim
record for the ladder is stated in its own section below.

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
  attestation. The registry also holds surplus declarations:
  a declared annual surplus with an attestation flag and
  month, attestable after declaration, with attestation
  revocation, following the volume pattern exactly.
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
  units an event mints sum exactly. The engine also takes
  surplus contributions: an attested contribution is
  collected by the fund and mints at NAV under the same
  split; an unattested, revoked, undeclared, or canary
  contribution is recorded in the surplus log with its
  reason and mints zero.
- `ladder.py`: the surplus ladder. A seven-rung band table
  in annual surplus equivalents, a simulated vehicle per
  rung (a yield band, a risk label, and a monthly rate used
  for projections), member ladder positions (attested
  surplus level plus fund accumulation), cohort reports,
  the rung-ascent delivery metric, and pace projections to
  the next rung. The tables are stated in the ladder
  section below.
- `reporting.py`: the disclosure export (categories
  licensed with event counts and attributed revenue, buyers
  with totals, revocations by source with turnaround,
  distribution totals, the pool split, reconciliation
  status, the lease policy), the separation of collections
  by contribution source (licensing versus surplus) with a
  surplus activity summary, and the canary report (every
  event whose reached set included a canary, with buyer and
  event identified).
- `scenario.py`: the proof scenario, described below.

## The Surplus Ladder Fund: claims and record

The ladder's five claims, each stated as it was given, as
it is implemented, by what method, and with what proof.

**Claim 1: cohort pooling by surplus.**

- As stated: members are grouped by surplus income band,
  not gross income, so contributions are sized to what each
  person can actually spare after expenses.
- As implemented: a participant declares an annual surplus;
  the ladder position that determines their cohort is that
  attested level plus everything the fund has accumulated
  for them (unit value at NAV, distributions paid,
  settlements paid). Cohorts are the bands of current
  position, recomputed on demand, so membership follows the
  member as the position climbs.
- Method: `registry.declare_surplus` and the band table in
  `ladder.py`; `ladder.cohort_report` groups every member by
  current band.
- Proof: band table integrity and boundary tests, and the
  cohort reassignment test in `tests/test_ladder.py`; the
  scenario's cohort table at month 12 (five rungs populated)
  in the demo record.

**Claim 2: ladder intent.**

- As stated: each cohort's vehicle is chosen to target the
  next rung up for its members, not maximum abstract
  return.
- As implemented: each rung carries exactly one stated
  vehicle, and the parameterized yield bands and monthly
  rates rise with the rung, from capital preservation at
  the base to an alternatives blend at the top. A pace
  projection states, per member, the months to the next
  rung at their vehicle's rate and contribution pace.
- Method: the vehicle table in `ladder.py`;
  `ladder.projected_months_to_next_rung`.
- Proof: vehicle assignment and rising-rate tests in
  `tests/test_ladder.py`. The vehicles are simulated
  parameter sets; no real instrument is bought, and the
  projection is arithmetic on stated parameters, not a
  forecast. That limit is stated, not hidden.

**Claim 3: level invariance.**

- As stated: the same system operates at every earning
  average, from 20k earners to 200k earners and beyond;
  only the vehicle and parameters change.
- As implemented: one contribution path, one mint split,
  one distribution rule, for every band. The band table is
  the only level-dependent structure, and it is data, not
  code paths: seven contiguous bands from zero to an open
  top at 1,000,000.
- Method: `engine.contribute_surplus` has no band
  conditional anywhere in it; bands live only in
  `ladder.py`.
- Proof: boundary tests place positions from 0 to
  1,000,000,000,000 in the table with no gaps
  (`tests/test_ladder.py`), and the scenario runs declarants
  at 24,000 and at 600,000 annual surplus through the same
  monthly contribution call.

**Claim 4: partial ascent counts.**

- As stated: the delivery succeeds when members move up at
  all (100k to 200k), not only on the full target (100k to
  1M).
- As implemented: the delivery metric is rung ascent. A
  member whose end rung is above their start rung is
  delivered, by one rung or by five; the record shows start
  and end band and position for every member.
- Method: `ladder.ladder_delivery` against a starting
  position snapshot.
- Proof: the delivery tests in `tests/test_ladder.py`,
  including the design's own example (a member of the 100k
  band reaching the 200k band counts as delivered), and the
  scenario record: 8 of 56 members crossed a rung boundary
  in twelve months, each listed in the demo's deliveries
  table.

**Claim 5: ethical bank shape.**

- As stated: pooled custody and compounding like a bank,
  with the growth directed back to the members who funded
  it.
- As implemented: surplus enters the same double-entry fund
  as licensing revenue, compounds under the same accrual,
  and distributes strictly by units under the same floor,
  hold, and settlement rules. The platform's only
  compensation remains its unit band on each mint, on this
  source as on the data source. There is no spread kept
  from contributors: the fund's accounts reconcile to the
  unit ledger to below one cent, with surplus in them.
- Method: `engine.contribute_surplus` collects through
  `fund.collect` and mints through the same split as
  `engine.process_access`; distributions are
  `distribute.distribution_round`, unchanged.
- Proof: the pool separation and mixed-source tests in
  `tests/test_surplus.py` (patronage and yield tracked with
  the new source; licensing plus surplus equals total
  collections), and monthly reconciliation across the
  scenario, which now carries $1,440,000 of surplus through
  the same accounts.

### Band and vehicle tables

Bands are annual surplus equivalents. Lower bounds are
inclusive, upper bounds exclusive; the top band is open.

| Rung | Band | Annual surplus | Vehicle | Yield band (per year) | Risk |
| --- | --- | --- | --- | --- | --- |
| 0 | Seed | 0 to 20,000 | Money market fund | 3.8% to 4.6% | capital preservation |
| 1 | Starter | 20,000 to 50,000 | Treasury bill ladder | 4.0% to 4.9% | capital preservation |
| 2 | Builder | 50,000 to 100,000 | Short-term bond fund | 4.4% to 5.6% | low |
| 3 | Climber | 100,000 to 200,000 | Intermediate bond fund | 4.9% to 6.3% | low to moderate |
| 4 | Established | 200,000 to 500,000 | REIT index fund | 6.0% to 8.5% | moderate |
| 5 | Advanced | 500,000 to 1,000,000 | Diversified equity fund | 7.0% to 10.0% | moderate to high |
| 6 | Summit | 1,000,000 and up | Alternatives blend | 8.0% to 12.0% | high |

The yield bands and the monthly rates behind the
projections (0.35%, 0.37%, 0.42%, 0.47%, 0.58%, 0.67%,
0.75% per month, rung 0 to rung 6) are stated simulation
parameters. They are not market data and not a promise of
return.

## Verification

The proof obligation is the ledger arithmetic, end to
end, and it is discharged by a 108-test unittest suite plus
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
- Surplus gate: attested surplus mints at NAV; unattested
  surplus mints zero; a declaration attested after the fact
  mints from then on; a canary's surplus mints zero; and,
  as the negative control, a revoked surplus attestation
  stops surplus minting from the revocation month while
  accrued units stand.
- Surplus minting: a mint at a later NAV mints the
  recomputed amount and does not dilute earlier holders;
  the split sums exactly under quantization dust; patronage
  and yield stay separately tracked with the new source in
  the fund, and licensing plus surplus collections equal
  total collections when both sources flow.
- Ladder: the band table is contiguous from zero to an open
  top and boundaries fall as tabled; each rung's vehicle is
  the tabled one and parameterized rates rise with the
  rung; a member's position is level plus accumulation; a
  contribution that crosses a boundary reassigns the
  member's cohort; crossing any rung is a delivery,
  including the partial ascent case; projections return the
  tabled pace and None at the top band and at a zero pace.

The scenario (`scripts/run_scenario.py`, record at
`results/scenario_run.json`) runs 58 synthetic participants
(56 profiles and 2 canaries) and 4 synthetic buyers through
40 licensed events over twelve logical months, with surplus
contributions attempted monthly by every declarant, and
asserts reconciliation at every month end. Headline
figures, all simulated: collections $1,489,197.99, of which
licensing $49,197.99 and attested surplus $1,440,000.00
(168 accepted contributions from 14 contributors; 12
refused, all from the one unattested declarant); growth
$157,418.16 at the stated 2 percent monthly simulation
rate; distributions $639,277.71; one settlement of $9.52;
residual fund value $1,007,328.92; NAV per unit from the
genesis 1.00 to 1.2542. The refreshed participant ends with
1.38 times the units of an identical participant who never
refreshed. The unverified high-volume participant
accumulates 8 held distributions totaling $1,318.79. On the
ladder, 8 of 56 members crossed a rung boundary: the
scripted climber moved from a position of $96,000.00 in the
Builder band to $186,486.94 in the Climber band, and the
high earner from $180,000.00 to $350,216.58, into
Established. The demo page (`docs/index.html`, generated
by `scripts/make_demo.py`) renders the full record,
including the complete ledger, the band and vehicle tables,
the cohorts at scenario end, and the deliveries table.

## Limits

Stated plainly:

- The fund is simulated. Growth is a stated rate applied to
  principal, not market return; no assets are held and no
  yield is earned.
- All participants, buyers, volumes, surplus declarations,
  and events are synthetic. No real data is collected,
  licensed, or sold, and no real money moves.
- The fund's legal wrapper (cooperative patronage
  structure, patronage versus non-patronage yield
  treatment), production buyer pricing, data broker
  registration, and identity verification at payout are
  launch decisions recorded in the design sheet. They are
  not implemented here, and nothing in this repository is a
  fund product or an investment.
- The surplus source sharpens the wrapper question rather
  than settling it. A pooled cash investment vehicle is
  regulated in ways a data royalty pool is not: a mutual
  fund or investment company structure, or a cooperative
  with a licensed manager, are the candidate routes. Which
  one carries the surplus source is an open launch
  question, recorded in the surplus design seed, and is not
  assumed anywhere in this code.
- Surplus attestation is provenance in the same sense as
  data volume attestation: the platform records that the
  declaration was attested, and gates minting on it. It
  does not verify income, expenses, or spare capacity
  against external records, and a member's declared level
  is taken as declared.
- Ladder vehicles are simulated parameter sets. The yield
  bands and monthly rates are stated parameters for
  projections, not market data, not quotes, and not a
  promise of return; the fund itself accrues at the
  engine's single stated simulation rate regardless of
  rung, so in this version the vehicle differentiates
  reporting and projection, not accrual. Wiring per-rung
  accrual to the vehicle table is a production step, and
  claiming otherwise would overstate what is built.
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
                     engine, ladder, reporting, scenario,
                     CLI)
tests/               the unittest proof suite (108 tests)
scripts/             run_scenario.py, make_demo.py
results/             scenario_run.json, the proof record
docs/                index.html, the generated demo
```

## License

Apache-2.0. See `LICENSE`.
