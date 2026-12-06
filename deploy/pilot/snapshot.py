"""Build a new synthetic or approved Operations snapshot for Cloud Run."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from src.operations import store

CASES = ("S-1042", "S-1043", "S-1044", *(f"DEMO-A-{n}" for n in range(2001, 2008)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Approved demo ledger copy. Default: seed synthetic fixtures.")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file.")
    if args.source is None:
        os.environ["DB_PATH"] = str(args.output)
        store.initialize()
        return
    with closing(sqlite3.connect(args.source.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        placeholders = ",".join("?" for _ in CASES)
        rows = source.execute(f"""SELECT register,shipment,revision,body,recorded_at
                              FROM entries WHERE shipment IN ({placeholders})""", CASES).fetchall()
    if not rows:
        parser.error("No allowlisted training cases in the source ledger.")
    with closing(sqlite3.connect(args.output)) as output, output:
        output.execute(store.DDL)
        output.executemany("INSERT INTO entries VALUES (?,?,?,?,?)", rows)


if __name__ == "__main__":
    main()
