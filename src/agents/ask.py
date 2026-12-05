"""Route shipment questions to read-only capabilities and cite live evidence."""
import re

from src.agents.coordinator import investigation_slot
from src.agents.specialists import specialist
from src.ml.cutoff_risk import priority
from src.pipeline.checks import reconcile

ROLES = {
    "finance": ("Financial Accounting Coordinator", {"billing", "freight", "weight", "price", "risk"}),
    "billing": ("Customer Billing Reviewer", {"billing", "weight", "price", "risk"}),
    "freight": ("Freight Sourcing Analyst", {"freight", "risk"}),
    "scales": ("Chief Scales Clerk", {"weight", "risk"}),
    "sales": ("Sales & Planning Coordinator", {"price", "risk"}),
}

TOPICS = {
    "freight": r"\b(freight|carrier|payable|rate card|overcharge|accessorial|pay|payment)\b",
    "weight": r"\b(weight|scale|ticket|tare|gross|kilograms|kg|shortfall|weighbridge|bol)\b",
    "price": r"\b(price|contract price|commercial|purchase order|po)\b",
    "billing": r"\b(bill|billing|customer invoice|customer hold)\b",
    "risk": r"\b(cutoff|risk|urgency|priorit\w*)\b",
}
CODES = {"freight": {"FREIGHT"}, "weight": {"WEIGHT", "TICKET"}, "price": {"PRICE"},
         "billing": {"WEIGHT", "TICKET", "PRICE"}, "risk": set()}
ACTIONS = re.compile(r"\b(approve|release|post|override|clear|update|edit|delete|change|write|send|mark)\b", re.IGNORECASE)


def answer(s, role, question, journal, context=""):
    _, allowed = ROLES[role]
    if ACTIONS.search(question):
        return {"message": "I can explain the evidence and recommend a next step. Record corrections or approvals in "
                           "the appropriate departmental register. Finance owns billing and payable decisions.",
                "facts": [], "lines": [], "reports": []}
    topics = {name for name, pattern in TOPICS.items() if re.search(pattern, question, re.IGNORECASE)}
    if not topics and re.fullmatch(r"(why|what evidence (?:supports that|should i check)|what should i do next)[?.! ]*",
                                   question, re.IGNORECASE):
        topics = {name for name, pattern in TOPICS.items() if re.search(pattern, context, re.IGNORECASE)}
    if not topics or topics - allowed:
        return {"message": "Ask about a supported topic for this role: " + ", ".join(sorted(allowed)) + ".",
                "facts": [], "lines": [], "reports": []}
    with investigation_slot():
        return review(s, topics, journal, question)


def review(s, topics, journal, question):
    checks = reconcile(s)
    lines = []
    if "freight" in topics:
        lines.append(f"Carrier invoice {s['invoice']}: USD {s['freight_usd']}; rate card {s['rate_card']}: "
                     f"USD {s['rate_usd']}; difference USD {checks['freight_delta_usd']}. "
                     f"Proposal: {label(checks['carrier_invoice'])}. Finance: {label(journal.get('payable'))}.")
    if "billing" in topics:
        lines.append(f"Customer billing proposal: {label(checks['billing'])}. "
                     f"Finance: {label(journal.get('billing'))}. Purchase order: {s['order']}.")
    if "weight" in topics:
        net = checks["net_kg"]
        if net is None:
            lines.append(f"Scale ticket or readings are incomplete; dispatch record {s['bol']} needs a supporting ticket.")
        else:
            lines.append(f"Scale ticket {s['ticket']}: {net:,} kg net; bill of lading {s['bol']}: {s['bol_kg']:,} kg; "
                         f"difference {checks['weight_delta_kg']:,} kg.")
    if "price" in topics:
        lines.append(f"Purchase order {s['order']}: USD {s['po_usd_per_t']} per tonne; "
                     f"contract: USD {s['contract_usd_per_t']} per tonne.")
    risk = priority(s)["probability_open_at_cutoff"]
    if "risk" in topics:
        lines.append(f"Estimated cutoff risk: {risk:.0%} from the synthetic triage model. "
                     f"Time to cutoff: {s['hours_to_cutoff']} hours.")
    requested = set.union(*(CODES[topic] for topic in topics))
    scoped = {**checks, "exceptions": {code: refs for code, refs in checks["exceptions"].items() if code in requested}}
    s = {**s, "_triage": risk}
    reports = []
    for domain, codes in (("billing", CODES["billing"]), ("freight", CODES["freight"])):
        if codes & scoped["exceptions"].keys():
            reports.append(specialist(domain, scoped, s, domain, question))
    return {"lines": lines, "facts": [fact for report in reports for fact in report["facts"]],
            "reports": reports, "message": ""}


def label(value):
    return {"hold": "Hold", "ready_for_review": "Ready for review"}.get(value, "No comparable decision recorded")
