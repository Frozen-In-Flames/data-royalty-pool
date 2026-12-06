"""Command line interface.

Usage:
    python -m data_royalty_pool demo [--out PATH]
        Run the proof scenario and write its record.
    python -m data_royalty_pool statement participant ID [--results PATH]
        Print one participant's statement from a scenario record.
    python -m data_royalty_pool statement fund [--results PATH]
        Print the fund statement from a scenario record.

All figures in every statement are simulated and synthetic.
"""

import argparse
import json
import os
import sys
from decimal import Decimal

DEFAULT_RESULTS = os.path.join("results", "scenario_run.json")


def _money(value):
    return "$%s" % format(Decimal(value), ",.2f")


def cmd_demo(args):
    from .scenario import run_scenario

    record = run_scenario()
    out = args.out or DEFAULT_RESULTS
    directory = os.path.dirname(out)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2)
    fund = record["fund"]
    print("Scenario complete (simulated, synthetic).")
    print("  collections:      %s" % _money(fund["collections"]))
    print("    from licensing: %s" % _money(fund["licensing_collections"]))
    print("    from surplus:   %s" % _money(fund["surplus_contributions"]))
    print("  growth:           %s" % _money(fund["growth"]))
    print("  distributions:    %s" % _money(fund["distributions"]))
    print("  settlements:      %s" % _money(fund["settlements"]))
    print("  residual value:   %s" % _money(fund["residual_value"]))
    print("  NAV per unit:     %s -> %s" % (fund["nav_start"], fund["nav_end"]))
    print(
        "  ladder deliveries: %d member(s) crossed a rung boundary"
        % record["ladder"]["delivered_count"]
    )
    print("  wrote %s" % out)
    return 0


def _load_results(args):
    path = args.results or DEFAULT_RESULTS
    if not os.path.exists(path):
        print(
            "no scenario record at %s; run the demo first" % path,
            file=sys.stderr,
        )
        return None
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def cmd_statement(args):
    record = _load_results(args)
    if record is None:
        return 1
    if args.subject == "fund":
        fund = record["fund"]
        print("Fund statement (simulated, synthetic)")
        for name, value in fund["accounts"].items():
            print("  %-22s %s" % (name, _money(value)))
        print("  %-22s %s" % ("collections", _money(fund["collections"])))
        print("  %-22s %s" % ("growth", _money(fund["growth"])))
        print("  %-22s %s" % ("distributions", _money(fund["distributions"])))
        print("  %-22s %s" % ("settlements", _money(fund["settlements"])))
        print("  %-22s %s" % ("residual value", _money(fund["residual_value"])))
        print("  total units:        %s" % fund["total_units"])
        print("  platform units:     %s" % fund["platform_units"])
        print(
            "  platform share:     %s"
            % format(Decimal(fund["platform_share_of_units"]), ".4f")
        )
        print("  NAV per unit:       %s" % fund["nav_end"])
        print(
            "  reconciliation:     %s"
            % ("clean" if record["reconciliation"]["clean"] else "FAILED")
        )
        return 0
    for participant in record["participants"]:
        if participant["participant_id"] == args.participant_id:
            print(
                "Participant statement (simulated, synthetic): %s"
                % participant["participant_id"]
            )
            print("  name:               %s" % participant["display_name"])
            print("  units held:         %s" % participant["units"])
            print(
                "  units minted total: %s"
                % participant["units_minted_total"]
            )
            print(
                "  accrued position:   %s"
                % _money(participant["position_value_end"])
            )
            print(
                "  distributions paid: %s"
                % _money(participant["distributions_paid_total"])
            )
            print(
                "  distributions held: %d"
                % participant["distributions_held_count"]
            )
            if participant["settled"]:
                print(
                    "  settled:            %s"
                    % _money(participant["settlement_amount"])
                )
            surplus = participant.get("surplus") or {}
            if surplus.get("declared_annual") is not None:
                print(
                    "  surplus declared:   %s per year (attested: %s)"
                    % (
                        _money(surplus["declared_annual"]),
                        "yes" if surplus["attested"] else "no",
                    )
                )
                print(
                    "  surplus contributed: %s"
                    % _money(surplus["contributed_total"])
                )
                print(
                    "  ladder position:    %s (rung %d, %s)"
                    % (
                        _money(surplus["ladder_position_end"]),
                        surplus["rung_end"],
                        surplus["band_end"],
                    )
                )
            if participant["exited_month"] is not None:
                print(
                    "  exited:             month %s"
                    % participant["exited_month"]
                )
            return 0
    print("unknown participant: %s" % args.participant_id, file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="data_royalty_pool")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="run the proof scenario")
    demo.add_argument("--out", default=None)
    demo.set_defaults(func=cmd_demo)

    statement = sub.add_parser("statement", help="print a statement")
    statement.add_argument("subject", choices=["participant", "fund"])
    statement.add_argument("participant_id", nargs="?", default=None)
    statement.add_argument("--results", default=None)
    statement.set_defaults(func=cmd_statement)

    args = parser.parse_args(argv)
    if args.command == "statement" and args.subject == "participant" \
            and not args.participant_id:
        parser.error("statement participant requires a participant id")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
