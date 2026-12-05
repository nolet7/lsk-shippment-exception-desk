"""LSK departmental registers. Each edit appends a revision to one department's ledger."""
import json
import os
import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Text = Annotated[str, Field(min_length=1, max_length=120)]
Mass = Annotated[int, Field(ge=0)]
Money = Annotated[Decimal, Field(ge=0, decimal_places=2, max_digits=14)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Sales(Record):
    order: Text
    product: Text
    ordered_kg: Annotated[int, Field(gt=0)]
    po_usd_per_t: Money
    contract_usd_per_t: Money
    hours_to_cutoff: Mass


class Dispatch(Record):
    bol: Text
    bol_kg: Annotated[int, Field(gt=0)]


class Scale(Record):
    ticket: Text | None
    gross_kg: Mass | None
    tare_kg: Mass | None
    ticket_age_h: Mass

    @model_validator(mode="after")
    def validate_ticket(self):
        fields = (self.ticket, self.gross_kg, self.tare_kg)
        if any(v is None for v in fields) and any(v is not None for v in fields):
            raise ValueError("Enter the ticket, gross and tare together")
        if self.ticket and self.gross_kg <= self.tare_kg:
            raise ValueError("Gross weight must exceed tare")
        return self


class Freight(Record):
    rate_card: Text
    rate_usd: Money
    invoice: Text
    freight_usd: Money


class Accounting(Record):
    billing: Literal["unreviewed", "hold", "ready_for_review"]
    payable: Literal["unreviewed", "hold", "ready_for_review"]
    note: Annotated[str, Field(max_length=1000)]


REGISTERS = {"sales": Sales, "dispatch": Dispatch, "scales": Scale, "freight": Freight, "accounting": Accounting}
TITLES = {"sales": "Sales order book", "dispatch": "Dispatch and bills of lading", "scales": "Weighbridge tickets",
          "freight": "Carrier rates and invoices", "accounting": "Accounting review journal"}
SOURCE_REGISTERS = ("sales", "dispatch", "scales", "freight")
DATA = Path(__file__).resolve().parents[2] / "data" / "registers.json"
DDL = """CREATE TABLE IF NOT EXISTS entries(
 register TEXT, shipment TEXT, revision INTEGER, body TEXT NOT NULL,
 recorded_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(register,shipment,revision))"""


def connect():
    return sqlite3.connect(os.getenv("DB_PATH", "lsk-operations.db"), timeout=12)


def initialize():
    with closing(connect()) as db, db:
        db.execute(DDL)
        if db.execute("SELECT 1 FROM entries LIMIT 1").fetchone():
            return
        for register, records in json.loads(DATA.read_text()).items():
            for case_id, raw in records.items():
                body = REGISTERS[register].model_validate(raw).model_dump_json()
                db.execute("INSERT OR IGNORE INTO entries(register,shipment,revision,body) VALUES (?,?,1,?)",
                           (register, case_id, body))


def history(register, case_id):
    with closing(connect()) as db:
        rows = db.execute("SELECT revision,body,recorded_at FROM entries WHERE register=? AND shipment=? ORDER BY revision DESC",
                          (register, case_id)).fetchall()
    return [{"revision": v, "record": json.loads(body), "recorded_at": t} for v, body, t in rows]


def cases(register):
    with closing(connect()) as db:
        return [row[0] for row in db.execute("SELECT DISTINCT shipment FROM entries WHERE register=? ORDER BY shipment", (register,))]


class Conflict(Exception):
    pass


def save(register, case_id, expected_revision, record):
    body = REGISTERS[register].model_validate(record).model_dump_json()
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("SELECT COALESCE(MAX(revision),0) FROM entries WHERE register=? AND shipment=?",
                             (register, case_id)).fetchone()[0]
        if expected_revision != version:
            raise Conflict("Record changed. Reload before saving.")
        db.execute("INSERT INTO entries(register,shipment,revision,body) VALUES(?,?,?,?)",
                   (register, case_id, version + 1, body))
    return version + 1


def source_packet(case_id):
    """One SQLite statement reads the current revisions consistently across ledgers."""
    with closing(connect()) as db:
        rows = db.execute("""SELECT e.register,e.revision,e.body FROM entries e JOIN
            (SELECT register,MAX(revision) AS revision FROM entries WHERE shipment=? GROUP BY register) x
            ON e.register=x.register AND e.revision=x.revision WHERE e.shipment=? AND e.register!='accounting'""",
                          (case_id, case_id)).fetchall()
    return {r: {"revision": v, "record": json.loads(body)} for r, v, body in rows}
