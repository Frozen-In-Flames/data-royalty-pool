"""Reporting: the disclosure export and the canary report.

The disclosure export is the audit summary the platform owes
its participants and its buyers, computed from the ledger
and the fund accounts alone: what categories were licensed,
who bought access and what they paid, how consent was
withdrawn, what was distributed, and whether the accounts
reconcile. It also separates the fund's collections by
contribution source, licensing revenue versus participants'
own surplus contributions (see ladder.py), from the
engine's surplus log. It mirrors, in the platform's favor, the
disclosure the data economy already publishes about selling
the data, with the difference that every figure here is
recomputable from the ledger rows.

The canary report is the misuse-detection surface. Canary
participants are synthetic and flagged in the registry only;
their ledger commitments are indistinguishable from anyone
else's. The registry can nevertheless recompute their
commitments, and this report lists every access event whose
reached set included a canary, with the buyer and the event,
so unexpected use of the licensed data has somewhere visible
to surface.
"""

from decimal import Decimal

from . import catalog


def _category_revenue(row):
    """Revenue attributable to each category in one row: the
    reach-fee component, category by category. The base query
    fee is not attributable to any category and is reported
    separately, so the parts sum exactly to collections."""
    reach_fee = Decimal(row["reach_fee"])
    revenue = {}
    for entry in row["entries"]:
        for code, volume in entry["categories"].items():
            part = (
                reach_fee
                * catalog.get(code).tier_multiplier
                * Decimal(volume)
            )
            revenue[code] = revenue.get(code, Decimal("0")) + part
    return revenue


def disclosure_export(engine):
    """The audit summary, computed from the ledger and fund."""
    rows = engine.ledger.rows
    categories = {}
    buyers = {}
    base_fees = Decimal("0")
    for row in rows:
        base_fees += Decimal(row["base_fee"])
        buyer = buyers.setdefault(
            row["buyer_id"], {"events": 0, "total": Decimal("0")}
        )
        buyer["events"] += 1
        buyer["total"] += Decimal(row["price"])
        touched = set()
        for entry in row["entries"]:
            touched.update(entry["categories"].keys())
        for code, part in _category_revenue(row).items():
            bucket = categories.setdefault(
                code, {"events": 0, "revenue": Decimal("0")}
            )
            bucket["revenue"] += part
        for code in touched:
            categories.setdefault(
                code, {"events": 0, "revenue": Decimal("0")}
            )["events"] += 1
    revocations_by_source = {}
    for grant in engine.registry.revocations():
        source = grant.revocation_source
        revocations_by_source[source] = (
            revocations_by_source.get(source, 0) + 1
        )
    paid = sum(
        (Decimal(r["amount"]) for r in engine.distribution_log
         if r["status"] == "paid"),
        Decimal("0"),
    )
    held = sum(
        (Decimal(r["amount"]) for r in engine.distribution_log
         if r["status"] == "held"),
        Decimal("0"),
    )
    settlements = sum(
        (Decimal(r["amount"]) for r in engine.settlement_log),
        Decimal("0"),
    )
    reconciliation = engine.reconcile()
    surplus_total = engine.surplus_total
    return {
        "categories_licensed": {
            code: {
                "events": bucket["events"],
                "revenue": str(bucket["revenue"]),
            }
            for code, bucket in sorted(categories.items())
        },
        "base_fees_total": str(base_fees),
        "buyers": [
            {
                "buyer_id": buyer_id,
                "events": bucket["events"],
                "total": str(bucket["total"]),
            }
            for buyer_id, bucket in sorted(buyers.items())
        ],
        "total_events": len(rows),
        "total_collections": str(engine.fund.cumulative_collections),
        "contribution_sources": {
            "licensing_collections": str(
                engine.fund.cumulative_collections - surplus_total
            ),
            "surplus_contributions": str(surplus_total),
            "note": (
                "Collections enter the fund from two sources: "
                "buyer licensing of metered data, and "
                "participants' own attested surplus "
                "contributions (see ladder.py). Once collected, "
                "a dollar from either source is indistinguishable "
                "in the accounts and mints under the same rules."
            ),
        },
        "surplus": {
            "contributions_accepted": sum(
                1 for r in engine.surplus_log if r["minted"]
            ),
            "contributions_refused": sum(
                1 for r in engine.surplus_log if not r["minted"]
            ),
            "total_contributed": str(surplus_total),
            "contributors": len(
                {
                    r["participant_id"]
                    for r in engine.surplus_log
                    if r["minted"]
                }
            ),
        },
        "revocations": {
            "by_source": revocations_by_source,
            "total": sum(revocations_by_source.values()),
            "turnaround_months": 0,
            "turnaround_note": (
                "A revocation is effective in the same logical "
                "month it is recorded; turnaround in v1 is zero "
                "by construction."
            ),
        },
        "distributions": {
            "paid_total": str(paid),
            "held_total": str(held),
            "settlements_total": str(settlements),
        },
        "pools": {
            "licensing_patronage_pool": str(engine.fund.patronage_pool),
            "treasury_yield_pool": str(engine.fund.yield_pool),
        },
        "lease_policy": (
            "Licensed outputs are leased for %d hours. The lease "
            "is recorded on every ledger row as metadata; v1 "
            "produces no outputs to expire, so nothing is "
            "enforced." % engine.config.lease_ttl_hours
        ),
        "reconciliation_clean": reconciliation["clean"],
        "reconciliation_residual": reconciliation["residual"],
    }


def canary_report(engine):
    """Every access event whose reached set included a canary,
    with the buyer and event identified."""
    canary_ids = engine.registry.canaries()
    if not canary_ids:
        return []
    report = []
    for row in engine.ledger.rows:
        epoch = row["month"]
        commitments = {
            entry["commitment"] for entry in row["entries"]
        }
        included = [
            pid
            for pid in canary_ids
            if engine.registry.commitment(pid, epoch) in commitments
        ]
        if included:
            report.append(
                {
                    "seq": row["seq"],
                    "month": row["month"],
                    "buyer_id": row["buyer_id"],
                    "purpose": row["purpose"],
                    "canary_participants": included,
                }
            )
    return report
