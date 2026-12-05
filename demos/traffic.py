"""Generate paced synthetic business activity against the legacy registers through the SSH tunnel."""
import argparse
import getpass
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from urllib.error import URLError
from uuid import uuid4

from demos.load_shipments import records
from deploy.gcloud.smoke import LegacyClient

SCENARIOS = ("clean", "freight dispute", "weight correction", "commercial mismatch",
             "missing ticket", "weight and freight")


def event_plan(batch, index):
    case = f"TRAFFIC-{batch}-{index:04d}"
    rng = random.Random(case)
    scenario = SCENARIOS[(index - 1) % len(SCENARIOS)]
    ordered = rng.choice((18000, 20000, 22000, 24000))
    tare = rng.randint(140, 180) * 100
    gross = tare + ordered
    weight_hold = scenario in ("weight correction", "weight and freight", "missing ticket")
    freight_hold = scenario in ("freight dispute", "weight and freight")
    price_hold = scenario == "commercial mismatch"
    load = records(case, gross, "1025.00" if freight_hold else "950.00",
                   "725.00" if price_hold else "700.00")
    load["sales"].update(ordered_kg=ordered, hours_to_cutoff=rng.randint(1, 12))
    load["dispatch"]["bol_kg"] = ordered
    load["scales"]["tare_kg"] = tare
    if scenario == "missing ticket":
        load["scales"].update(ticket=None, gross_kg=None, tare_kg=None)
    elif weight_hold:
        load["scales"]["gross_kg"] -= rng.randint(150, 400)
    events = list(load.items())
    review = {"billing": "hold" if weight_hold or price_hold else "ready_for_review",
              "payable": "hold" if freight_hold else "ready_for_review",
              "note": f"Synthetic review: {scenario}."}
    events.append(("accounting", review))
    if scenario in ("weight correction", "weight and freight"):
        events.append(("scales", {**load["scales"], "gross_kg": gross}))
        events.append(("accounting", {**review, "billing": "ready_for_review",
                                      "note": "Synthetic follow-up: corrected scale ticket matches the BOL."}))
    return case, scenario, events


def simulate(client, batch, index, verify):
    case, scenario, events = event_plan(batch, index)
    registers = dict.fromkeys(dept for dept, _ in events)
    paths = {dept: f"/api/registers/{dept}/{case}" for dept in registers}

    def history(dept):
        return list(reversed(json.loads(client.request(paths[dept]))))

    histories = {dept: history(dept) for dept in registers}
    for dept, rows in histories.items():
        planned = [record for department, record in events if department == dept]
        if any(i >= len(planned) or row["revision"] != i + 1 or row["record"] != planned[i]
               for i, row in enumerate(rows)):
            raise RuntimeError(f"{case}/{dept} contains another edit. Records preserved; use a fresh batch.")
    writes = 0
    seen = dict.fromkeys(registers, 0)
    for dept, record in events:
        revision = seen[dept]
        seen[dept] += 1
        if len(histories[dept]) > revision:
            continue
        if verify:
            raise RuntimeError(f"{case}/{dept}: missing revision {revision + 1}. Resume the batch to finish.")
        client.request(paths[dept], {"expected_revision": revision, "record": record})
        writes += 1
    for dept, expected in seen.items():
        rows = history(dept)
        planned = [r for d, r in events if d == dept]
        if len(rows) != expected or [row["record"] for row in rows] != planned:
            raise RuntimeError(f"{case}/{dept}: read-back differs; inspect revision history.")
    print(f"{case} | {scenario} | {writes} new revisions | {len(events)} verified", flush=True)
    return writes, len(events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", help="Reuse a name to resume; a fresh name generates new shipments")
    parser.add_argument("--count", type=int, default=12, help="Number of shipments (default 12)")
    parser.add_argument("--interval", type=float, default=2, help="Seconds between shipments")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--verify", action="store_true", help="Read and verify this batch without writing")
    args = parser.parse_args()
    if args.verify and not args.batch:
        parser.error("--verify requires --batch")
    batch = args.batch or datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:4]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", batch):
        parser.error("--batch must be 1–30 letters, digits, hyphens or underscores")
    if args.count < 1 or not 0 <= args.interval <= 86400 or not 1 <= args.port <= 65535:
        parser.error("Use a positive count, interval from 0 to 86400 seconds, and a valid port.")
    password = os.getenv("OPERATIONS_PASSWORD") or getpass.getpass("LSK operator password: ")
    client = LegacyClient(f"http://127.0.0.1:{args.port}", password)
    print(f"Batch {batch}; verify with --batch {batch} --count {args.count} --verify", flush=True)
    written = checked = 0
    try:
        for index in range(1, args.count + 1):
            added, total = simulate(client, batch, index, args.verify)
            written += added
            checked += total
            if not args.verify and index < args.count:
                time.sleep(args.interval)
    except (RuntimeError, URLError, TimeoutError, KeyboardInterrupt) as exc:
        sys.exit(f"Stopped at shipment {index}: {exc}. Reuse --batch {batch} --count {args.count} to resume.")
    print(f"{args.count} shipments; {written} revisions written; {checked} verified.")


if __name__ == "__main__":
    main()
