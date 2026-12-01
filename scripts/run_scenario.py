"""Run the proof scenario and write results/scenario_run.json.

The scenario record is the v1 proof artifact: the full
accounting of a deterministic synthetic population run
through the platform for twelve logical months. Every figure
in it is simulated and every person and buyer is synthetic.
"""

import json
import os
import sys

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

from data_royalty_pool.scenario import run_scenario


def main():
    record = run_scenario()
    out = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "results", "scenario_run.json",
    )
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2)
    fund = record["fund"]
    print("collections:    %s" % fund["collections"])
    print("growth:         %s" % fund["growth"])
    print("distributions:  %s" % fund["distributions"])
    print("settlements:    %s" % fund["settlements"])
    print("residual value: %s" % fund["residual_value"])
    print("platform units: %s of %s" % (
        fund["platform_units"], fund["total_units"]))
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
