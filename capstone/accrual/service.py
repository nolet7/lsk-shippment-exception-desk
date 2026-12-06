"""Reproduce a month-end freight accrual from evidence known by the close cutoff."""

import argparse
import json
import os
import secrets
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

Money = Annotated[Decimal, Field(ge=0, decimal_places=2, max_digits=14)]
DATA = Path(__file__).with_name("fixtures.json")


class FreightRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    shipment: Annotated[str, Field(min_length=1, max_length=80)]
    revision: Annotated[int, Field(ge=1)]
    observed_on: date
    delivered_on: date | None = None
    bol: str | None = None
    rate_card: str | None = None
    agreed_usd: Money | None = None
    invoice: str | None = None
    invoiced_on: date | None = None
    cancelled: bool = False

    @model_validator(mode="after")
    def validate_invoice(self):
        if (self.invoice is None) != (self.invoiced_on is None):
            raise ValueError("Invoice ID and received date must be present together")
        if self.invoiced_on and self.invoiced_on > self.observed_on:
            raise ValueError("An invoice cannot be known before its received date")
        return self


class CloseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cutoff: date
    records: Annotated[list[FreightRevision], Field(max_length=2000)]


def close(request):
    revisions = {}
    known = {}
    for record in request.records:
        key = (record.shipment, record.revision)
        if key in revisions and revisions[key] != record:
            raise ValueError(f"Conflicting shipment revision {record.shipment}/{record.revision}")
        revisions[key] = record
        if record.observed_on <= request.cutoff and (
            record.shipment not in known or known[record.shipment].revision < record.revision
        ):
            known[record.shipment] = record

    total = Decimal(0)
    results = []
    for shipment, record in sorted(known.items()):
        amount = Decimal(0)
        if record.cancelled or record.delivered_on is None or record.delivered_on > request.cutoff:
            status = "out_of_period_or_cancelled"
        elif record.invoice:
            status = "already_invoiced"
        elif not (record.bol and record.rate_card and record.agreed_usd is not None):
            status = "manual_review_missing_evidence"
        else:
            status = "proposed_accrual"
            amount = record.agreed_usd
        total += amount
        results.append(
            {
                "shipment": shipment,
                "revision": record.revision,
                "status": status,
                "proposed_usd": f"{amount:.2f}",
                "evidence": [ref for ref in (record.bol, record.rate_card, record.invoice) if ref],
            }
        )
    return {
        "cutoff": str(request.cutoff),
        "proposed_usd": f"{total:.2f}",
        "shipments": results,
        "authority": "Finance approves and posts in the source system.",
    }


app = FastAPI(title="LSK Freight Accrual Capstone", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.post("/v1/accrual/preview")
def preview(request: CloseRequest, x_api_key: Annotated[str | None, Header()] = None):
    key = os.getenv("LSK_ACCRUAL_API_KEY")
    if not key or not secrets.compare_digest(x_api_key or "", key):
        raise HTTPException(401, "Valid demo API key required")
    try:
        return close(request)
    except ValueError as exc:
        raise HTTPException(409, "Conflicting source revision") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DATA)
    args = parser.parse_args()
    print(json.dumps(close(CloseRequest.model_validate_json(args.input.read_text())), indent=2))


if __name__ == "__main__":
    main()
