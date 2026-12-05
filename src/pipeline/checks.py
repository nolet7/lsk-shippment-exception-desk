"""Weight, document, price and flat-rate freight checks."""
from decimal import Decimal


def reconcile(s: dict) -> dict:
    issues = {}
    net = None
    if not s["ticket"] or s["gross_kg"] is None or s["tare_kg"] is None:
        issues["TICKET"] = [s["order"], s["bol"]]
    else:
        net = s["gross_kg"] - s["tare_kg"]
        if net <= 0 or abs(net - s["bol_kg"]) > 100:
            issues["WEIGHT"] = [s["ticket"], s["bol"]]
    if Decimal(s["po_usd_per_t"]) != Decimal(s["contract_usd_per_t"]):
        issues["PRICE"] = [s["order"], "DEMO-SALES-CONTRACT"]
    variance = Decimal(s["freight_usd"]) - Decimal(s["rate_usd"])
    if variance:
        issues["FREIGHT"] = [s["invoice"], s["rate_card"]]
    return {"source_version": s["source_version"], "shipment": s["id"], "net_kg": net,
            "weight_delta_kg": None if net is None else net - s["bol_kg"],
            "freight_delta_usd": str(variance),
            "billing": "hold" if issues.keys() & {"TICKET", "WEIGHT", "PRICE"} else "ready_for_review",
            "carrier_invoice": "hold" if "FREIGHT" in issues else "ready_for_review",
            "exceptions": issues}
