"""Generate the demo page, docs/index.html, from the scenario
record at results/scenario_run.json.

The page renders the proof scenario: a royalty entering,
pooling, growing, and paying out; the NAV path; the unit
table; the freshness, revocation, attestation, compliance
hold, and idempotency cases; the disclosure summary; and the
complete metering ledger. Every figure is embedded at
generation time and labeled simulated and synthetic.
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
<title>Data Royalty Pool: v1 demo (simulated)</title>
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
for personal data. This page is the v1 demonstration.</p>
<p class="banner">SIMULATED AND SYNTHETIC. Every figure on
this page comes from the scripted proof scenario. Every
person and buyer is synthetic, the fund's growth is a stated
simulation rate, no real data was collected or licensed, and
no real money moved.</p>

<h2>What v1 is</h2>
<p>V1 is the platform and its accounting engine: a consent
registry, a pseudonymous metering ledger, a quantization
engine that turns metered contribution into units, a pooled
fund kept as double-entry accounts, and a distribution
engine that pays out of growth. It is not a fund product and
not an investment. The legal form of a production fund
wrapper is a launch decision and is not implemented here.</p>
""")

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
        "penalty anyone imposed.</div>"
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
        "<h2>Limits of v1</h2><p>Simulated fund growth at a "
        "stated rate; synthetic participants and buyers; no real "
        "data collected, licensed, or sold; no real money moved. "
        "Categories C and L are in the schema and are not "
        "licensable in v1. The fund's legal wrapper, buyer "
        "pricing in production, and identity verification at "
        "payout are launch decisions, recorded in the design "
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
