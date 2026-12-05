"""Run from the repository root: python -m demos.load_shipments load"""
import argparse
import getpass
import json
import os
import re
import sys
from urllib.error import URLError

from deploy.gcloud.smoke import LegacyClient


# ID, scenario, gross kg, carrier invoice USD, PO price USD/tonne
SCENARIOS = [
    ("2001", "Weight and freight discrepancies", 39750, "1025.00", "700.00"),
    ("2002", "Freight discrepancy only", 40000, "1025.00", "700.00"),
    ("2003", "Clean control", 40000, "950.00", "700.00"),
    ("2004", "PO price mismatch", 40000, "950.00", "725.00"),
    ("2005", "Missing scale ticket", None, "950.00", "700.00"),
    ("2006", "At weight tolerance (100 kg short)", 39900, "950.00", "700.00"),
    ("2007", "Outside tolerance (101 kg short)", 39899, "950.00", "700.00"),
]


def records(case, gross, freight, price):
    return {
        "sales": {"order": f"PO-{case}", "product": "Bulk granulated sugar", "ordered_kg": 24000,
                  "po_usd_per_t": price, "contract_usd_per_t": "700.00", "hours_to_cutoff": 4},
        "dispatch": {"bol": f"BL-{case}", "bol_kg": 24000},
        "scales": {"ticket": f"WT-{case}" if gross is not None else None, "gross_kg": gross,
                   "tare_kg": 16000 if gross is not None else None, "ticket_age_h": 1},
        "freight": {"invoice": f"FI-{case}", "rate_card": f"RC-{case}", "rate_usd": "950.00",
                    "freight_usd": freight},
        "accounting": {"billing": "unreviewed", "payable": "unreviewed", "note": ""},
    }


def run(client, mode, batch):
    added = kept = later = 0
    for number, title, gross, freight, price in SCENARIOS:
        case = f"DEMO-{batch}-{number}"
        print(f"{case}  {title}")
        if mode == "list":
            continue
        expected = records(case, gross, freight, price)
        paths = {dept: f"/api/registers/{dept}/{case}" for dept in expected}
        histories = {dept: json.loads(client.request(path)) for dept, path in paths.items()}
        for dept, rows in histories.items():
            if rows and rows[-1]["record"] != expected[dept]:
                raise RuntimeError(f"{case}/{dept}: original record differs. Choose a fresh --batch.")
        for dept, row in expected.items():
            rows = histories[dept]
            if not rows and mode == "load":
                client.request(paths[dept], {"expected_revision": 0, "record": row})
                rows = json.loads(client.request(paths[dept]))
                added += 1
            else:
                kept += 1
            if not rows or rows[-1]["revision"] != 1 or rows[-1]["record"] != row:
                raise RuntimeError(f"{case}/{dept}: demo record missing or verification failed.")
            if rows[0]["revision"] > 1:
                later += 1
        print(f"  Open: {client.url}/apps/accounting?case={case}")
    if mode != "list":
        print(f"Verified 7 shipments across 5 apps. Created {added}; already present {kept}; "
              f"registers with later revisions {later}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("list", "load", "verify"))
    parser.add_argument("--batch", default="A", help="Use a fresh name for another training cohort")
    parser.add_argument("--port", type=int, default=8100, help="Local SSH tunnel port")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,20}", args.batch):
        parser.error("--batch must be 1–20 letters, digits, underscores or hyphens")
    client = None
    if args.mode != "list":
        password = os.getenv("OPERATIONS_PASSWORD") or getpass.getpass("LSK operator password: ")
        client = LegacyClient(f"http://127.0.0.1:{args.port}", password)
    try:
        run(client, args.mode, args.batch)
    except URLError as exc:
        sys.exit(f"Could not reach the local portal: {exc.reason}. Check the SSH tunnel and --port.")
    except RuntimeError as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
