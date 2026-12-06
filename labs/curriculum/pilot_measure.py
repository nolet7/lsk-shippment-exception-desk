"""Summarize observed or explicitly synthetic manual and assisted review measurements."""

import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal
from statistics import median


def summarize(rows, monthly_cases, adoption, loaded_rate, operating_cost):
    pairs = defaultdict(dict)
    for row in rows:
        mode = row["mode"]
        active = Decimal(row["active_seconds"])
        false_clearance = int(row["false_clearance"])
        if mode not in {"manual", "assisted"} or active < 0 or false_clearance not in {0, 1}:
            raise ValueError("Invalid review measurement")
        key = (row["case"], row["reviewer"])
        if mode in pairs[key]:
            raise ValueError("Each matched review must have one measurement per mode")
        pairs[key][mode] = (active, false_clearance)
    if not pairs or any(set(pair) != {"manual", "assisted"} for pair in pairs.values()):
        raise ValueError("Supply complete matched case/reviewer pairs")
    if not 0 <= adoption <= 1 or min(monthly_cases, loaded_rate, operating_cost) < 0:
        raise ValueError("Adoption or business assumptions are out of range")
    savings = median(pair["manual"][0] - pair["assisted"][0] for pair in pairs.values())
    capacity = monthly_cases * adoption * savings / 3600
    return {
        "pairs": len(pairs),
        "median_paired_seconds_saved": str(savings),
        "manual_false_clearances": sum(pair["manual"][1] for pair in pairs.values()),
        "assisted_false_clearances": sum(pair["assisted"][1] for pair in pairs.values()),
        "modeled_monthly_hours": f"{capacity:.2f}",
        "modeled_monthly_net_usd": f"{capacity * loaded_rate - operating_cost:.2f}",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=argparse.FileType("r"))
    parser.add_argument("--mode", choices=("synthetic", "observed"), default="synthetic")
    parser.add_argument("--monthly-cases", type=Decimal, required=True)
    parser.add_argument("--adoption", type=Decimal, required=True)
    parser.add_argument("--loaded-rate", type=Decimal, required=True)
    parser.add_argument("--operating-cost", type=Decimal, required=True)
    args = parser.parse_args()
    with args.csv:
        metrics = summarize(
            csv.DictReader(args.csv), args.monthly_cases, args.adoption, args.loaded_rate, args.operating_cost
        )
    print(json.dumps({"measurement_source": args.mode, **metrics}, indent=2))
