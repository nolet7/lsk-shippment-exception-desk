"""Validate tool selection and citations before accepting a model plan."""
from pydantic import BaseModel, ConfigDict, Field

TOOLS = {"TICKET": "request_scale_ticket", "WEIGHT": "compare_ticket_to_bol",
         "PRICE": "compare_po_to_contract", "FREIGHT": "compare_invoice_to_rate"}


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    tool: str
    procedure: str
    passage: str
    records: list[str]


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[Step] = Field(max_length=4)


class ReviewRequired(Exception):
    pass


def verified(plan, facts):
    if len(plan.steps) != len(facts) or {s.code for s in plan.steps} != set(facts):
        raise ReviewRequired("The plan did not cover every open exception exactly once.")
    for step in plan.steps:
        fact = facts[step.code]
        if step.tool != TOOLS[step.code]:
            raise ReviewRequired("Agent selected an unsupported evidence tool.")
        if step.procedure != fact["procedure"] or sorted(step.records) != sorted(fact["records"]):
            raise ReviewRequired("A source or procedure citation failed validation.")
        if step.passage not in {p["id"] for p in fact["passages"]}:
            raise ReviewRequired("Policy passage citation failed validation.")
    return [(step.code, step.passage) for step in plan.steps]
