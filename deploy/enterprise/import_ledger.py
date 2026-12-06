"""Import one site's approved SQLite export into the enterprise read model."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from src.operations.store import REGISTERS


def publish(connection, site, rows):
    with connection.transaction():
        for register, case, revision, raw in rows:
            body = REGISTERS[register].model_validate(json.loads(raw)).model_dump(mode="json")
            connection.execute("INSERT INTO shipments VALUES (%s,%s) ON CONFLICT DO NOTHING", (case, site))
            owner = connection.execute("SELECT site_id FROM shipments WHERE id=%s", (case,)).fetchone()
            if owner != (site,):
                raise ValueError(f"Shipment ID belongs to another site: {case}")
            inserted = connection.execute("""INSERT INTO shipment_entries VALUES (%s,%s,%s,%s)
                ON CONFLICT DO NOTHING RETURNING revision""", (case, register, revision, Jsonb(body))).fetchone()
            if inserted is None:
                prior = connection.execute("""SELECT body FROM shipment_entries
                    WHERE shipment_id=%s AND register=%s AND revision=%s""", (case, register, revision)).fetchone()
                if prior != (body,):
                    raise ValueError(f"Source reused a revision with different values: {case}/{register}/{revision}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.source.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        rows = source.execute("SELECT register,shipment,revision,body FROM entries ORDER BY shipment,register,revision")
        with psycopg.connect(os.environ["LSK_INGEST_DSN"]) as target:
            publish(target, args.site, rows)


if __name__ == "__main__":
    main()
