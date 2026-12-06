# v1.1.0: The Surplus Ladder Fund, a second contribution source

## What is new

- A surplus ladder module (`ladder.py`): a seven-rung band
  table in annual surplus equivalents (Seed, Starter,
  Builder, Climber, Established, Advanced, Summit), a
  simulated vehicle assigned to each rung (money market
  fund, Treasury bill ladder, short-term and intermediate
  bond funds, REIT index fund, diversified equity fund,
  alternatives blend), member ladder positions, cohort
  reports, the rung-ascent delivery metric, and pace
  projections to the next rung at a vehicle's stated
  simulated rate.
- Surplus declarations in the consent registry
  (`registry.py`): a participant declares an annual surplus
  (the cash left after expenses), with the same provenance
  pattern as registered data volume: an attestation flag and
  month, attestation after declaration, and attestation
  revocation.
- Surplus contributions in the engine (`engine.py`):
  attested surplus is collected by the fund and mints units
  at current NAV under the same sweat equity split,
  flooring, and rounding reserve as a licensing event.
  Unattested, revoked, undeclared, and canary contributions
  are recorded in the surplus log with their reason and mint
  zero. No parallel accounting exists: one fund, one unit
  ledger, one NAV.
- Source separation in reporting (`reporting.py`): the
  disclosure export now separates collections by source
  (licensing versus surplus) and summarizes surplus
  activity, while total collections and reconciliation are
  unchanged in meaning.
- The scenario, the demo, and the CLI now run both sources:
  a scripted surplus cast (a climber, a high earner, a
  steady contributor, and an unattested declarant) plus
  surplus declarations across a quarter of the randomized
  cast. The demo page renders the band and vehicle tables,
  the cohorts at scenario end, and the ladder deliveries.
- 28 new tests (108 total): the surplus provenance gate
  including the revoked-attestation negative control,
  minting at NAV without dilution, exact split arithmetic
  with quantization dust, patronage and yield separation
  with the new source, band table integrity and boundaries,
  vehicle assignment by rung, cohort reassignment on
  ascent, the delivery metric including partial ascent, and
  the scenario's surplus cases.

## Scenario headline figures (all simulated)

- Collections $1,489,197.99, of which licensing $49,197.99
  and attested surplus $1,440,000.00.
- Growth $157,418.16 at the stated 2 percent monthly
  simulation rate; distributions $639,277.71; settlements
  $9.52; residual fund value $1,007,328.92; NAV per unit
  from the genesis 1.00 to 1.2542.
- 8 of 56 members crossed a rung boundary in twelve months.
  The scripted climber moved from a position of $96,000.00
  (Builder) to $186,486.94 (Climber). The unattested
  declarant attempted 12 contributions, minted zero surplus
  units, and minted 386.33 units from attested data in the
  same year.
- The compliance hold case is unchanged in kind: 8 held
  distributions totaling $1,318.79.

## Limits

Everything in v1's limits section still holds. In
addition: surplus declarations are attested in the same
provenance sense as registered data volume (the platform
records the attestation; it does not verify income or
expenses against external records); ladder vehicles are
simulated parameter sets, not real instruments, and vehicle
rates drive projections only, while the fund accrues at the
engine's single stated rate; and a pooled cash vehicle
raises securities questions a data royalty pool does not,
so the production legal wrapper for the surplus source
(mutual fund or investment company structure, or a
cooperative with a licensed manager) is an open launch
question, recorded in the design seed and not settled here.
