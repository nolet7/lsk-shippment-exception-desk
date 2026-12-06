"""Emit idempotent SQL for the approved synthetic staging cohort."""
import json
import os
from pathlib import Path


def literal(value):
    return "'" + value.replace("'", "''") + "'"


def main():
    if os.getenv("LSK_SEED_DEMO") != "1":
        return
    source = Path(__file__).resolve().parents[2] / "data" / "registers.json"
    fixture = json.loads(source.read_text())
    reviewer = os.getenv("DEMO_REVIEWER_SUBJECT")
    print("BEGIN; INSERT INTO sites VALUES ('demo') ON CONFLICT DO NOTHING;")
    if reviewer:
        print(f"INSERT INTO reviewer_sites VALUES ({literal(reviewer)}, 'demo') ON CONFLICT DO NOTHING;")
    for register, entries in fixture.items():
        for shipment, record in entries.items():
            case = literal(shipment)
            payload = literal(json.dumps(record))
            print(f"INSERT INTO shipments VALUES ({case}, 'demo') ON CONFLICT DO NOTHING;")
            print("INSERT INTO shipment_entries (shipment_id,register,revision,body) "
                  f"SELECT {case},{literal(register)},1,{payload}::jsonb "
                  f"FROM shipments WHERE id={case} AND site_id='demo' ON CONFLICT DO NOTHING;")
    print("COMMIT;")


if __name__ == "__main__":
    main()
