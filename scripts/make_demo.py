"""Generate the demo page, docs/index.html, from the scenario
record at results/scenario_run.json.

The page renders the proof scenario: a royalty entering,
pooling, growing, and paying out; the NAV path; the unit
table; the freshness, revocation, attestation, compliance
hold, and idempotency cases; the disclosure summary; and the
complete metering ledger. The v1.1 page adds the second
contribution source: surplus contributions flowing into the
same fund, the surplus band and vehicle tables, the cohorts
as they stand at scenario end, and the ladder deliveries,
including the climber case and the unattested surplus case.
Every figure is embedded at generation time and labeled
simulated and synthetic.
"""

import html
import json
import os
import sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def money(value):
    return "$" + format(Decimal(value), ",.2f")


def num(value, places=2):
    return format(Decimal(value), ",.%df" % places)


def esc(value):
    return html.escape(str(value))


def bar(value, maximum, width=100):
    value = Decimal(value)
    maximum = Decimal(maximum)
    pct = 0.0 if maximum <= 0 else float(value / maximum * width)
    return (
        '<div class="bar-track"><div class="bar" '
        'style="width:%.1f%%"></div></div>' % pct
    )


def main():
    with open(os.path.join(ROOT, "results", "scenario_run.json"),
              encoding="utf-8") as handle:
        record = json.load(handle)
    fund = record["fund"]
    cases = record["cases"]
    disclosure = record["disclosure"]
    participants = record["participants"]
    max_units = max(Decimal(p["units"]) for p in participants)
    max_nav = max(Decimal(row["nav"]) for row in record["nav_path"])

    parts = []
    parts.append("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Data Royalty Pool: v1.1 demo (simulated)</title>
<style>
body { font-family: Georgia, serif; margin: 2em auto; max-width: 62em;
       padding: 0 1em; color: #1a1a1a; line-height: 1.45; }
h1 { font-size: 1.9em; margin-bottom: 0.1em; }
h2 { margin-top: 1.8em; border-bottom: 1px solid #999; padding-bottom: 0.2em; }
.banner { background: #fff3cd; border: 1px solid #d6a419; padding: 0.7em 1em;
          font-weight: bold; }
table { border-collapse: collapse; margin: 0.8em 0; width: 100%;
        font-size: 0.92em; }
th, td { border: 1px solid #bbb; padding: 0.3em 0.5em; text-align: left; }
th { background: #eee; }
td.n, th.n { text-align: right; }
.flow { display: flex; gap: 0.6em; flex-wrap: wrap; margin: 1em 0; }
.step { flex: 1 1 10em; border: 1px solid #888; padding: 0.6em 0.8em;
        background: #f7f7f7; }
.step .big { font-size: 1.25em; font-weight: bold; display: block; }
.case { border-left: 4px solid #446; padding: 0.4em 0 0.4em 0.9em;
        margin: 0.9em 0; background: #fafafa; }
.bar-track { background: #e4e4e4; height: 0.7em; width: 9em; }
.bar { background: #446; height: 0.7em; }
.small { font-size: 0.85em; color: #444; }
code { font-size: 0.85em; }
</style>
</head>
<body>
<h1>Data Royalty Pool</h1>
<p>A royalty collection, pooling, and distribution platform
for personal data, with a second contribution source: the
Surplus Ladder Fund. This page is the v1.1 demonstration.</p>
<p class="banner">SIMULATED AND SYNTHETIC. Every figure on
this page comes from the scripted proof scenario. Every
person and buyer is synthetic, the fund's growth is a stated
simulation rate, no real data was collected or licensed, and
no real money moved.</p>

<h2>What v1.1 is</h2>
<p>V1 is the platform and its accounting engine: a consent
registry, a pseudonymous metering ledger, a quantization
engine that turns metered contribution into units, a pooled
fund kept as double-entry accounts, and a distribution
engine that pays out of growth. V1.1 adds the Surplus Ladder
Fund as a second contribution source into the same machine:
participants contribute attested surplus cash, grouped into
cohorts by surplus band, each rung carrying a stated
(simulated) vehicle, with delivery measured as rung ascent.
It is not a fund product and not an investment. The legal
form of a production fund wrapper is a launch decision and
is not implemented here.</p>
""")

    parts.append("<h2>Two sources, one fund</h2><div class=\"flow\">")
    parts.append(
        '<div class="step">Licensed data access is metered'
        '<span class="big">%s</span>licensing collections in</div>'
        % money(fund["licensing_collections"])
    )
    parts.append(
        '<div class="step">Attested surplus is contributed'
        '<span class="big">%s</span>surplus contributions in</div>'
        % money(fund["surplus_contributions"])
    )
    parts.append(
        '<div class="step">Both sources mint units at one NAV'
        '<span class="big">%s</span>total collections in</div>'
        % money(fund["collections"])
    )
    parts.append(
        '<div class="step">Growth pays out by units, either source'
        '<span class="big">%s</span>distributed, %s settled</div>'
        % (money(fund["distributions"]), money(fund["settlements"]))
    )
    parts.append("</div>")
    parts.append(
        "<p class=\"small\">Once collected, a dollar from "
        "either source is indistinguishable in the accounts: "
        "same fund, same NAV, same sweat equity split, same "
        "distribution arithmetic. The disclosure export "
        "separates the two sources; the accounts do not.</p>"
    )

    parts.append("<h2>The flow of one royalty</h2><div class=\"flow\">")
    parts.append(
        '<div class="step">Licensed access is metered'
        '<span class="big">%s</span>collections in</div>'
        % money(fund["collections"])
    )
    parts.append(
        '<div class="step">Revenue pools into one fund'
        '<span class="big">%s</span>residual value held</div>'
        % money(fund["residual_value"])
    )
    parts.append(
        '<div class="step">The pool grows at the simulated rate'
        '<span class="big">%s</span>growth accrued</div>'
        % money(fund["growth"])
    )
    parts.append(
        '<div class="step">Growth pays out by units'
        '<span class="big">%s</span>distributed, %s settled</div>'
        % (money(fund["distributions"]), money(fund["settlements"]))
    )
    parts.append("</div>")

    parts.append("<h2>Fund accounts (double entry)</h2><table>")
    parts.append("<tr><th>Account</th><th class=\"n\">Balance</th></tr>")
    account_names = {
        "unallocated_cash": "Unallocated Cash",
        "custodied_principal": "Custodied Principal",
        "accrued_yield": "Accrued Yield",
    }
    for key, label in account_names.items():
        parts.append(
            "<tr><td>%s</td><td class=\"n\">%s</td></tr>"
            % (label, money(fund["accounts"][key]))
        )
    parts.append(
        "<tr><td>Participant NAV Liability (units x NAV)</td>"
        "<td class=\"n\">%s</td></tr>"
        % money(record["reconciliation"]["participant_nav_liability"])
    )
    parts.append(
        "<tr><td>Platform Sweat-Equity Units (value)</td>"
        "<td class=\"n\">%s</td></tr>"
        % money(record["reconciliation"]["platform_sweat_equity_value"])
    )
    parts.append(
        "<tr><td>Licensing Patronage Pool (liability, by source)</td>"
        "<td class=\"n\">%s</td></tr>"
        % money(fund["licensing_patronage_pool"])
    )
    parts.append(
        "<tr><td>Treasury Yield Pool (liability, by source)</td>"
        "<td class=\"n\">%s</td></tr>"
        % money(fund["treasury_yield_pool"])
    )
    parts.append("</table>")
    parts.append(
        "<p class=\"small\">The liability sub-ledger separates "
        "the Licensing Patronage Pool (buyer collections) from "
        "the Treasury Yield Pool (growth), because the two "
        "sources are treated differently. Every distribution "
        "records its composition across the two pools pro-rata. "
        "Split remainders from unit arithmetic, %s units, sit "
        "in a rounding reserve so the unit accounts conserve "
        "exactly.</p>" % num(fund["rounding_reserve_units"], 8)
    )
    parts.append(
        "<p>Reconciliation at scenario end: <strong>%s</strong> "
        "(residual %s, below the one cent bound set by unit "
        "quantization). The accounts reconciled at every one of "
        "the twelve month ends: <strong>%s</strong>.</p>"
        % (
            "clean" if record["reconciliation"]["clean"] else "FAILED",
            record["reconciliation"]["residual"],
            "yes" if record["all_months_reconciled"] else "no",
        )
    )
    parts.append(
        "<p>The platform holds <strong>%s units</strong> of %s "
        "total, a share of %s, taken as sweat equity in the same "
        "ledger and under the same rules as every participant. "
        "It took no cash from collections.</p>"
        % (
            num(fund["platform_units"]),
            num(fund["total_units"]),
            num(fund["platform_share_of_units"], 4),
        )
    )

    parts.append("<h2>NAV path</h2><table>")
    parts.append(
        "<tr><th>Month</th><th class=\"n\">Fund value</th>"
        "<th class=\"n\">Units</th><th class=\"n\">NAV per unit</th>"
        "<th></th></tr>"
    )
    for row in record["nav_path"]:
        parts.append(
            "<tr><td>%d</td><td class=\"n\">%s</td>"
            "<td class=\"n\">%s</td><td class=\"n\">%s</td>"
            "<td>%s</td></tr>"
            % (
                row["month"],
                money(row["fund_value"]),
                num(row["total_units"]),
                num(row["nav"], 4),
                bar(row["nav"], max_nav),
            )
        )
    parts.append("</table>")
    parts.append(
        "<p class=\"small\">Units are minted and retired at NAV, "
        "so issuance and distribution never move the price; only "
        "growth does. NAV began at the genesis price of 1.00 and "
        "ended at %s.</p>" % num(fund["nav_end"], 4)
    )

    parts.append("<h2>Cases the scenario proves</h2>")

    fresh = cases["freshness"]
    parts.append(
        '<div class="case"><strong>Freshness.</strong> Two '
        "participants registered identical data. %s refreshed "
        "monthly and holds %s units; %s never refreshed and "
        "holds %s units, a ratio of %s to 1. The difference is "
        "the recency factor in the quantization formula, not a "
        "penalty anyone imposed. Under the freshness contract, "
        "verified data holds full weight for 90 days after "
        "attestation or refresh, and its weight halves every "
        "six months after that window ends.</div>"
        % (
            fresh["refreshed_participant"],
            num(fresh["refreshed_units"]),
            fresh["stale_participant"],
            num(fresh["stale_units"]),
            num(fresh["ratio"], 2),
        )
    )
    small = cases["revocation_small"]
    parts.append(
        '<div class="case"><strong>Revocation and settlement.'
        "</strong> %s exited in month %d with a balance below "
        "the payout floor. The settlement sweep paid the full "
        "balance of %s at NAV and retired the units to zero, "
        "so the small exited balance was not stranded.</div>"
        % (
            small["participant"],
            small["exited_month"],
            money(small["settlement_amount"] or "0"),
        )
    )
    large = cases["revocation_large"]
    parts.append(
        '<div class="case"><strong>Revocation is not forfeiture.'
        "</strong> %s exited in month %d holding %s units, above "
        "the floor, and was untouched by the sweep. The units "
        "kept compounding and paid %s in distributions after "
        "the exit.</div>"
        % (
            large["participant"],
            large["exited_month"],
            num(large["units_retained"]),
            money(large["distributions_after_exit"]),
        )
    )
    attest = cases["attestation"]
    parts.append(
        '<div class="case"><strong>Provenance gate.</strong> %s '
        "was reached by licensed events in months 1 and 2 with "
        "unattested volume and minted %s and %s units: "
        "unattested volume earns nothing. After attesting in "
        "month %d, the same reach minted %s units in month 4."
        "</div>"
        % (
            attest["participant"],
            num(attest["units_minted_month_1"]),
            num(attest["units_minted_month_2"]),
            attest["attested_month"],
            num(attest["units_minted_month_4"]),
        )
    )
    hold = cases["compliance_hold"]
    parts.append(
        '<div class="case"><strong>Compliance hold.</strong> %s '
        "is not verified for payout. When cumulative payouts "
        "would have crossed the reporting threshold, the "
        "distribution engine held the distributions instead of "
        "paying them: %d held, totaling %s, each recorded with "
        "its reason. Verified participants were paid normally."
        "</div>"
        % (hold["participant"], hold["held_count"], money(hold["held_total"]))
    )
    replay = cases["idempotency_replay"]
    if replay:
        parts.append(
            '<div class="case"><strong>Idempotency.</strong> The '
            "first event of month 3 was submitted twice under "
            "the key %s. The replay was recognized and returned "
            "the original receipt; units, fund value, invoice "
            "totals, and ledger length were unchanged: "
            "<strong>%s</strong>.</div>"
            % (
                esc(replay["idempotency_key"]),
                "yes" if replay["totals_unchanged"] else "NO",
            )
        )
    parts.append(
        '<div class="case"><strong>Canaries.</strong> Two '
        "synthetic canary participants sat inside the cohorts, "
        "indistinguishable in the ledger. They are filtered out "
        "before quantization weights are normalized, so they "
        "hold zero units, absorb no yield, and dilute no one's "
        "NAV. The canary report identifies %d access events "
        "whose reached sets included a canary, naming buyer "
        "and event.</div>" % len(record["canary_report"])
    )
    climb = cases["surplus_climb"]
    parts.append(
        '<div class="case"><strong>Surplus climb.</strong> %s '
        "declared an attested annual surplus of %s and "
        "contributed a twelfth of it monthly. Their ladder "
        "position, the declared level plus everything the "
        "fund accumulated for them, moved from %s to %s: out "
        "of the %s band and into the %s band. That crossing "
        "is a delivery, recorded as one.</div>"
        % (
            climb["participant_id"],
            money(
                next(
                    p["surplus"]["declared_annual"]
                    for p in participants
                    if p["participant_id"] == climb["participant_id"]
                )
            ),
            money(climb["start_position"]),
            money(climb["end_position"]),
            esc(climb["start_band"]),
            esc(climb["end_band"]),
        )
    )
    unatt = cases["surplus_unattested"]
    parts.append(
        '<div class="case"><strong>Surplus provenance gate.'
        "</strong> %s declared an annual surplus of %s and "
        "never attested it. All %d attempted contributions "
        "were recorded with their reason and minted zero "
        "units, while the same participant's attested data "
        "minted %s units over the year. The gate is per "
        "source.</div>"
        % (
            unatt["participant"],
            money(unatt["declared_annual"]),
            unatt["contributions_attempted"],
            num(unatt["data_units_minted_total"]),
        )
    )

    ladder_record = record["ladder"]
    parts.append("<h2>The surplus ladder</h2>")
    parts.append(
        "<p>Members are grouped by surplus band, not gross "
        "income. A member's ladder position is their attested "
        "annual surplus level plus everything the fund has "
        "accumulated for them. Each rung carries a stated "
        "vehicle, chosen to target the next rung up; the "
        "vehicle changes by level and the machinery does not. "
        "Vehicles are simulated parameter sets: no real "
        "instrument is bought and no real money moves.</p>"
    )
    parts.append("<table>")
    parts.append(
        "<tr><th>Rung</th><th>Band (annual surplus)</th>"
        "<th>Vehicle</th><th class=\"n\">Yield band (per year)</th>"
        "<th>Risk</th></tr>"
    )
    for band in ladder_record["bands"]:
        vehicle = band["vehicle"]
        upper = (
            money(band["upper"]) if band["upper"] is not None
            else "and up"
        )
        parts.append(
            "<tr><td>%d</td><td>%s (%s to %s)</td><td>%s</td>"
            "<td class=\"n\">%s%% to %s%%</td><td>%s</td></tr>"
            % (
                band["rung"],
                esc(band["name"]),
                money(band["lower"]),
                upper,
                esc(vehicle["name"]),
                num(Decimal(vehicle["annual_yield_low"]) * 100, 1),
                num(Decimal(vehicle["annual_yield_high"]) * 100, 1),
                esc(vehicle["risk_label"]),
            )
        )
    parts.append("</table>")

    parts.append("<h3>Cohorts at scenario end</h3><table>")
    parts.append(
        "<tr><th>Rung</th><th>Band</th><th>Vehicle</th>"
        "<th class=\"n\">Members</th>"
        "<th class=\"n\">Total ladder position</th></tr>"
    )
    for cohort in ladder_record["cohorts"]:
        parts.append(
            "<tr><td>%d</td><td>%s</td><td>%s</td>"
            "<td class=\"n\">%d</td><td class=\"n\">%s</td></tr>"
            % (
                cohort["rung"],
                esc(cohort["band"]),
                esc(cohort["vehicle"]["name"]),
                cohort["member_count"],
                money(cohort["total_position"]),
            )
        )
    parts.append("</table>")

    parts.append("<h3>Ladder deliveries</h3>")
    parts.append(
        "<p>Delivery is rung ascent: a member whose position "
        "crosses into the next band has been delivered, "
        "whether or not they reach the ladder's top. Partial "
        "ascent counts. %d of %d members crossed a rung "
        "boundary in the twelve month run.</p>"
        % (
            ladder_record["delivered_count"],
            len(ladder_record["deliveries"]),
        )
    )
    parts.append("<table>")
    parts.append(
        "<tr><th>Member</th><th>From</th><th>To</th>"
        "<th class=\"n\">Position, start</th>"
        "<th class=\"n\">Position, end</th>"
        "<th>Delivered</th></tr>"
    )
    for delivery in ladder_record["deliveries"]:
        if not delivery["delivered"] and delivery["rungs_climbed"] == 0 \
                and Decimal(delivery["start_position"]) == 0:
            continue
        parts.append(
            "<tr><td>%s</td><td>%s</td><td>%s</td>"
            "<td class=\"n\">%s</td><td class=\"n\">%s</td>"
            "<td>%s</td></tr>"
            % (
                esc(delivery["participant_id"]),
                esc(delivery["start_band"]),
                esc(delivery["end_band"]),
                money(delivery["start_position"]),
                money(delivery["end_position"]),
                "yes" if delivery["delivered"] else "not yet",
            )
        )
    parts.append("</table>")

    parts.append("<h2>Participants and units</h2><table>")
    parts.append(
        "<tr><th>Participant</th><th>Profile</th>"
        "<th class=\"n\">Units</th><th></th>"
        "<th class=\"n\">Position value</th>"
        "<th class=\"n\">Paid</th><th>Status</th></tr>"
    )
    for p in participants:
        status = []
        if p["canary"]:
            status.append("canary")
        if p["settled"]:
            status.append("settled month 12")
        elif p["exited_month"] is not None:
            status.append("exited month %d" % p["exited_month"])
        if p["distributions_held_count"]:
            status.append("held x%d" % p["distributions_held_count"])
        if not status:
            status.append("active")
        profile = ", ".join(
            "%s %s" % (code, format(v, ","))
            for code, v in sorted(p["volumes"].items())
        )
        if p["surplus"]["declared_annual"] is not None:
            profile += "; surplus %s declared, %s contributed" % (
                money(p["surplus"]["declared_annual"]),
                money(p["surplus"]["contributed_total"]),
            )
        status.append("rung %d (%s)" % (p["surplus"]["rung_end"],
                                        p["surplus"]["band_end"]))
        parts.append(
            "<tr><td>%s</td><td class=\"small\">%s</td>"
            "<td class=\"n\">%s</td><td>%s</td>"
            "<td class=\"n\">%s</td><td class=\"n\">%s</td>"
            "<td>%s</td></tr>"
            % (
                esc(p["participant_id"]),
                esc(profile),
                num(p["units"]),
                bar(p["units"], max_units),
                money(p["position_value_end"]),
                money(p["distributions_paid_total"]),
                esc(", ".join(status)),
            )
        )
    parts.append("</table>")

    parts.append("<h2>Disclosure summary</h2>")
    parts.append(
        "<p>The audit summary the platform publishes, computed "
        "from the ledger alone. %s</p>" % esc(disclosure["lease_policy"])
    )
    parts.append("<table><tr><th>Category</th>"
                 "<th class=\"n\">Events</th>"
                 "<th class=\"n\">Attributed revenue</th></tr>")
    for code, bucket in disclosure["categories_licensed"].items():
        parts.append(
            "<tr><td>%s</td><td class=\"n\">%d</td>"
            "<td class=\"n\">%s</td></tr>"
            % (code, bucket["events"], money(bucket["revenue"]))
        )
    parts.append(
        "<tr><td>Base query fees (unattributed)</td><td></td>"
        "<td class=\"n\">%s</td></tr>" % money(disclosure["base_fees_total"])
    )
    parts.append("</table>")
    parts.append("<table><tr><th>Buyer</th>"
                 "<th class=\"n\">Events</th>"
                 "<th class=\"n\">Invoice total</th></tr>")
    for buyer in disclosure["buyers"]:
        name = next(
            b["display_name"] for b in record["buyers"]
            if b["buyer_id"] == buyer["buyer_id"]
        )
        parts.append(
            "<tr><td>%s (%s)</td><td class=\"n\">%d</td>"
            "<td class=\"n\">%s</td></tr>"
            % (esc(name), esc(buyer["buyer_id"]), buyer["events"],
               money(buyer["total"]))
        )
    parts.append("</table>")
    rev = disclosure["revocations"]
    parts.append(
        "<p>Revocations: %d total, by source %s. Turnaround: %s</p>"
        % (
            rev["total"],
            esc(json.dumps(rev["by_source"])),
            esc(rev["turnaround_note"]),
        )
    )

    parts.append("<h2>The metering ledger</h2>")
    parts.append(
        "<p class=\"small\">Every licensed access event, in "
        "order. Participants appear only as commitments "
        "(salted hashes), never as identifiers. The chain of "
        "hashes verifies: <strong>%s</strong>.</p>"
        % ("yes" if record["ledger_chain_verified"] else "NO")
    )
    parts.append("<table><tr><th>Seq</th><th>Month</th><th>Buyer</th>"
                 "<th>Purpose</th><th class=\"n\">Reached</th>"
                 "<th class=\"n\">Price</th><th class=\"n\">Lease (h)</th>"
                 "<th>Hash</th></tr>")
    for row in record["ledger"]:
        parts.append(
            "<tr><td>%d</td><td>%d</td><td>%s</td><td>%s</td>"
            "<td class=\"n\">%d</td><td class=\"n\">%s</td>"
            "<td class=\"n\">%d</td><td><code>%s</code></td></tr>"
            % (
                row["seq"], row["month"], esc(row["buyer_id"]),
                esc(row["purpose"]), len(row["entries"]),
                money(row["price"]), row["lease_ttl_hours"],
                esc(row["hash"][:12]) + "...",
            )
        )
    parts.append("</table>")

    parts.append(
        "<h2>Limits of v1.1</h2><p>Simulated fund growth at a "
        "stated rate; synthetic participants and buyers; no real "
        "data collected, licensed, or sold; no real money moved. "
        "Categories C and L are in the schema and are not "
        "licensable in v1. Surplus declarations are attested in "
        "the same provenance sense as registered data volume: "
        "the platform records the attestation; it does not "
        "verify income or expenses against external records. "
        "Ladder vehicles are simulated parameter sets, not real "
        "instruments, and vehicle rates drive projections only; "
        "the fund accrues at the engine's single stated rate. "
        "The fund's legal wrapper (a pooled cash vehicle raises "
        "securities questions a data royalty pool does not), "
        "buyer pricing in production, and identity verification "
        "at payout are launch decisions, recorded in the design "
        "sheet, and are not implemented here.</p>"
    )
    parts.append("</body></html>")

    out = os.path.join(ROOT, "docs", "index.html")
    with open(out, "w", encoding="utf-8") as handle:
        handle.write("\n".join(parts))
    nojekyll = os.path.join(ROOT, "docs", ".nojekyll")
    if not os.path.exists(nojekyll):
        open(nojekyll, "w").close()
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
