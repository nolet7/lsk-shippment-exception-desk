"""Server-rendered operator screens; record selection and editing work without JavaScript."""
import hashlib
import hmac
import os
from html import escape
from pathlib import Path
from string import Template
from urllib.parse import urlencode

from src.operations import store

SHELL = Template((Path(__file__).parent / "register.html").read_text())
NAMES = dict(sales="Sales", dispatch="Dispatch", scales="Weighbridge", freight="Freight", accounting="Accounting")
TASKS = dict(sales="Orders and contract prices", dispatch="Bills of lading", scales="Gross and tare weights",
             freight="Carrier rates and invoices", accounting="Billing and payable reviews")
LABELS = dict(order="Purchase order", product="Product", ordered_kg="Ordered weight (kg)",
              po_usd_per_t="Order price (USD / metric tonne)", contract_usd_per_t="Contract price (USD / metric tonne)",
              hours_to_cutoff="Hours to cutoff", bol="Bill of lading", bol_kg="Declared weight (kg)", ticket="Scale ticket",
              gross_kg="Gross weight (kg)", tare_kg="Tare weight (kg)", ticket_age_h="Ticket age (hours)",
              rate_card="Rate card", rate_usd="Agreed freight (USD)", invoice="Carrier invoice",
              freight_usd="Billed freight (USD)", billing="Customer billing", payable="Carrier payable", note="Review note")


def h(value):
    return escape(str(value)) if value is not None else ""


def url(dept, case):
    return f'/apps/{dept}?' + urlencode({"case": case})


def token(dept, case, rev):
    return hmac.new(os.environ["OPERATIONS_PASSWORD"].encode(), f"{dept}/{case}/{rev}".encode(), hashlib.sha256).hexdigest()


def home():
    indexes = {d: set(store.cases(d)) for d in NAMES}
    cards = ''.join(f'<a class="card" href="/apps/{d}"><strong>{name} →</strong><small>{TASKS[d]}</small></a>'
                    for d, name in NAMES.items())
    rows = []
    for case in sorted(set().union(*indexes.values())):
        links = ''.join(f'<td><a href="{h(url(d, case))}">{"Open" if case in indexes[d] else "Create"}</a></td>'
                        for d in NAMES)
        rows.append(f'<tr><th scope="row">{h(case)}</th>{links}</tr>')
    heads = ''.join(f'<th>{name}</th>' for name in NAMES.values())
    body = (f'<h1>Shipment operations</h1><p class="intro">Choose a register or open a shipment across departments.</p>'
            f'<div class="cards">{cards}</div><section class="panel"><h2>Shipment directory</h2><div class="wrap">'
            f'<table><thead><tr><th>Shipment</th>{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>')
    return SHELL.substitute(title="Shipment operations", body=body)


def field(name, spec, value):
    label = LABELS[name]
    attrs = f'id="f-{name}" name="{name}"'
    if "enum" in spec:
        options = ''.join(f'<option value="{v}" {"selected" if v == value else ""}>{v.replace("_"," ").capitalize()}</option>'
                          for v in spec["enum"])
        widget = f'<select {attrs}>{options}</select>'
    elif name == "note":
        widget = f'<textarea {attrs} maxlength="1000">{h(value)}</textarea>'
    else:
        kinds = {p.get("type") for p in spec.get("anyOf", [spec])}
        required = "" if "null" in kinds else "required"
        amount = "integer" in kinds or "number" in kinds
        step = 'step="0.01"' if "number" in kinds else 'step="1"'
        control = f'type="number" min="0" {step}' if amount else 'type="text" maxlength="120"'
        widget = f'<input {attrs} {required} {control} value="{h(value)}">'
    return f'<label class="{"wide" if name == "note" else ""}">{label}{widget}</label>'


def register(dept, case, rows, values=None, message="", error=False, conflict=False):
    revision = rows[0]["revision"] if rows else 0
    values = values if values is not None else rows[0]["record"] if rows else {}
    nav = ''.join(f'<a href="{h(url(d, case))}" {"aria-current=page" if d == dept else ""}>{n}</a>' for d,n in NAMES.items())
    choices = ''.join(f'<li><a class="{"active" if x == case else ""}" href="{h(url(dept,x))}">{h(x)}</a></li>'
                      for x in store.cases(dept))
    notice = f'<p role="{"alert" if error else "status"}" class="{"error" if error else "notice"}">{h(message)}</p>' if message else ''
    props = store.REGISTERS[dept].model_json_schema()["properties"]
    inputs = ''.join(field(n, spec, values.get(n)) for n,spec in props.items())
    history = []
    for row in rows:
        items = ''.join(f'<dt>{LABELS[n]}</dt><dd>{h(v) or "—"}</dd>' for n,v in row["record"].items())
        history.append(f'<details class="history"><summary>Revision {row["revision"]} · {h(row["recorded_at"])} UTC</summary><dl>{items}</dl></details>')
    action = (f'<a class="linkbtn" href="{h(url(dept, case))}">Reload current revision</a>' if conflict else '<button>Save revision</button>')
    form_open = '<div>' if conflict else f'<form method="post" action="/apps/{dept}/{h(case)}">'
    form_close = "</div>" if conflict else "</form>"
    body = f'''<a href="/">← Shipment directory</a><nav aria-label="Registers">{nav}</nav><h1>{store.TITLES[dept]}</h1>
<div class="layout"><aside class="panel side"><h2>Shipments</h2><form method="get"><label>Shipment ID<input name="case" required pattern="[A-Za-z0-9_\\-]{{1,60}}" maxlength="60" placeholder="S-1042"></label><button>Open or create</button></form><ul>{choices}</ul></aside>
<div><section class="panel"><h2 class="case">{h(case)}</h2><p class="meta">{f"Current revision {revision}" if rows else "New record"}</p>{notice}
{form_open}<input type="hidden" name="revision" value="{revision}">
<input type="hidden" name="token" value="{token(dept,case,revision)}"><div class="fields">{inputs}</div><p></p>{action}{form_close}</section>
<section class="panel"><h2>Revision history</h2>{"".join(history) or "<p>Save the first revision to start the history.</p>"}</section></div></div>'''
    return SHELL.substitute(title=store.TITLES[dept], body=body)
