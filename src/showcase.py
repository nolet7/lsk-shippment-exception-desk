"""Read-only FDE showcase over explicitly selected training loads in the legacy ledger."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic
from typing import Annotated
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Form, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.concurrency import run_in_threadpool

from src.agents import ask
from src.agents import coordinator as investigation
from src.agents.specialists import DOMAINS, FOCUS
from src.enterprise import access, database
from src.ml.cutoff_risk import priority
from src.observability import agent_activity, telemetry
from src.operations import pilot_snapshot, store, views
from src.pipeline.checks import reconcile
from src.rag.evidence import PROCEDURES, evidence

login = HTTPBasic(auto_error=False)
DEFAULT_CASES = "S-1042,S-1043,S-1044," + ",".join(f"DEMO-A-{i}" for i in range(2001, 2008))
h = views.h


def reviewer(credentials: Annotated[HTTPBasicCredentials | None, Depends(login)]):
    if access.enabled() and access.principal.get():
        return
    password = os.environ.get("REVIEW_PASSWORD", "")
    if os.getenv("LSK_PILOT_SNAPSHOT") and os.getenv("K_SERVICE") == "lsk-pilot-desk" and password:
        return
    if credentials is None or not password or credentials.username != "viewer" or not secrets.compare_digest(credentials.password, password):
        raise HTTPException(401, "Viewer sign-in required", headers={"WWW-Authenticate": "Basic"})


app = FastAPI(title="LSK Shipment Review", dependencies=[Depends(reviewer)], docs_url=None,
              redoc_url=None, openapi_url=None)


@app.middleware("http")
async def protect_viewer_responses(request, call_next):
    if access.enabled() and request.url.path == "/healthz":
        return JSONResponse({"status": "ok"})
    if access.enabled():
        subject = await run_in_threadpool(access.verify, request.headers.get("X-Goog-IAP-JWT-Assertion"))
        if not subject:
            return JSONResponse({"detail": "Verified IAP identity required"}, status_code=401)
        token = access.principal.set(subject)
        try:
            response = await call_next(request)
        finally:
            access.principal.reset(token)
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/whoami")
def enterprise_identity():
    if not access.enabled():
        raise HTTPException(404)
    return {"subject": access.principal.get()}


def records(case=None):
    if access.enabled():
        try:
            scoped = database.records(access.principal.get(), case)
        except database.StoreUnavailable as exc:
            raise HTTPException(503, "Shipment read model unavailable") from exc
        if case and case not in scoped:
            raise HTTPException(404, "Shipment unavailable")
        return scoped
    allowed = {key.strip() for key in os.getenv("SHOWCASE_CASES", DEFAULT_CASES).split(",") if key.strip()}
    if case is not None and case not in allowed:
        raise HTTPException(404, "Shipment unavailable")
    keys = sorted(allowed) if case is None else [case]
    if not keys:
        return {}
    db_path = Path(os.getenv("DB_PATH", "lsk-operations.db")).resolve()
    try:
        connection = (pilot_snapshot.open_snapshot() if os.getenv("LSK_PILOT_SNAPSHOT") else
                      closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, timeout=4)))
        with connection as db:
            rows = db.execute(f"""WITH current AS (
                SELECT shipment,register,MAX(revision) AS revision FROM entries
                WHERE shipment IN ({','.join('?' for _ in keys)}) GROUP BY shipment,register)
                SELECT shipment,register,revision,body FROM entries JOIN current
                USING(shipment,register,revision)""", keys).fetchall()
    except sqlite3.Error as exc:
        raise HTTPException(503, "Legacy ledger unavailable. Use the established manual review process.") from exc
    cases = {}
    for shipment, register, revision, body in rows:
        cases.setdefault(shipment, {})[register] = (revision, json.loads(body))
    if case and case not in cases:
        raise HTTPException(404, "Shipment unavailable")
    return cases


def snapshot(case, packet):
    if not all(key in packet for key in store.SOURCE_REGISTERS):
        return None
    version = "/".join(f"{key}-{packet[key][0]}" for key in store.SOURCE_REGISTERS)
    result = {"id": case, "source_version": f"{case}/{version}"}
    for key in store.SOURCE_REGISTERS:
        result.update(packet[key][1])
    return result


def panel(title, body):
    return f'<section class="panel"><h2>{h(title)}</h2>{body}</section>'


def source_links(case):
    return '<nav aria-label="Legacy modules">' + ''.join(
        f'<a href="/legacy/{d}/{h(case)}">{h(views.NAMES[d])}</a>' for d in views.NAMES) + '</nav>'


def revision(s, packet):
    return s["source_version"] + f"/finance-{packet.get('accounting', (0,))[0]}" if s else None


def agent_rows(checks, version):
    activity = agent_activity.latest(version)
    rows = []
    for domain, (name, codes) in DOMAINS.items():
        if checks is None:
            detail = "Waiting for source records"
        else:
            issues = sorted(codes.intersection(checks["exceptions"]))
            detail = ", ".join(issues) if issues else "No open checks"
        rows.append({"domain": domain, "name": name, "detail": detail,
                     "state": activity.get(domain, "Ready to run" if checks is not None else "Waiting")})
    return rows


def agent_list(rows):
    return "".join(f'<div><strong>{h(row["name"])}</strong> · '
                   f'<span data-domain="{h(row["domain"])}">{h(row["state"])}</span>'
                   f' · {h(row["detail"])}</div>' for row in rows)


def disposition(value):
    return h(value.replace("_", " ").capitalize())


@app.get("/assets/portal.css")
def css():
    return FileResponse(Path(views.__file__).parent / "portal.css", media_type="text/css")


@app.get("/", response_class=HTMLResponse)
def queue():
    ranked = []
    for case, packet in records().items():
        s = snapshot(case, packet)
        checks = reconcile(s) if s else None
        risk = priority(s)["probability_open_at_cutoff"] if s else None
        ranked.append((case, risk, checks, revision(s, packet)))
    ranked.sort(key=lambda row: (row[1] is None, -(row[1] or 0), row[0]))
    rows = []
    for case, risk, checks, version in ranked:
        count = len(checks["exceptions"]) if checks else "Missing sources"
        score = f"{risk:.0%}" if risk is not None else "—"
        rows.append(f'<tr><th><a href="/case/{h(case)}">{h(case)}</a></th><td>{count}</td><td>{score}</td>'
                    f'<td>{agent_list(agent_rows(checks, version))}</td><td><a href="/legacy/sales/{h(case)}">Open legacy order</a></td></tr>')
    table = ('<div class="wrap"><table><tr><th>Shipment</th><th>Open checks</th><th>Cutoff risk</th>'
             '<th>Assigned agents</th><th>Legacy workflow</th></tr>' + ''.join(rows) + '</table></div>')
    body = (NAV + '<h1>Shipment exception desk</h1><p>Review permitted training shipments by estimated risk of remaining '
            'open at cutoff. The ranking model uses synthetic training data.</p>' +
            panel("Review queue", table if rows else "No permitted shipments are available."))
    return views.SHELL.substitute(title="FDE showcase", body=body)


@app.get("/legacy/{department}/{case}", response_class=HTMLResponse)
def legacy(department: str, case: str):
    if department not in views.PRODUCTS:
        raise HTTPException(404)
    packet = records(case)[case]
    body = f'<a href="/">Review queue</a><h1>{h(views.PRODUCTS[department])}</h1>{source_links(case)}'
    if department in packet:
        revision, values = packet[department]
        fields = ''.join(f'<dt>{h(views.LABELS[key])}</dt><dd>{h(value) or "—"}</dd>' for key,value in values.items())
        body += panel(f"{case} · revision {revision}", f'<dl>{fields}</dl>')
    else:
        body += panel(case, "This register has no record for this shipment.")
    body += f'<a href="/case/{h(case)}">Compare with the FDE recommendation →</a>'
    return views.SHELL.substitute(title=views.PRODUCTS[department], body=body)


@app.get("/case/{case}", response_class=HTMLResponse)
def compare(case: str, q: Annotated[str, Query(max_length=400)] = ""):
    packet = records(case)[case]
    body = NAV + f'<a href="/">← Review queue</a><h1>{h(case)}</h1>{source_links(case)}'
    s = snapshot(case, packet)
    version = revision(s, packet)
    check = reconcile(s) if s else None
    body += panel("Assigned agents", agent_list(agent_rows(check, version)))
    if not s:
        missing = ", ".join(views.NAMES[key] for key in store.SOURCE_REGISTERS if key not in packet)
        return views.SHELL.substitute(title=case, body=body + panel("Awaiting source records", h(missing)))
    journal = packet.get("accounting")
    manual = journal[1] if journal else {}
    comparisons = []
    for label, key, suggested in [("Customer billing", "billing", check["billing"]),
                                  ("Carrier payable", "payable", check["carrier_invoice"])]:
        comparisons.append(f'<tr><th>{label}</th><td>{disposition(manual.get(key, "no journal entry"))}</td>'
                           f'<td>{disposition(suggested)}</td></tr>')
    body += panel("Finance decision and FDE recommendation",
                  '<table><tr><th>Decision</th><th>Recorded by Finance</th><th>Suggested</th></tr>'
                  + ''.join(comparisons) + '</table><p>Finance retains approval authority.</p>')
    for code, refs in check["exceptions"].items():
        proc = PROCEDURES[code]
        body += panel(f'{code.title()} · {proc["owner"]}',
                      f'<p>{h(proc["action"])}</p><p>Records: {h(", ".join(refs))} · {h(proc["ref"])}</p>')
    delta = check["weight_delta_kg"]
    body += panel("Decision evidence", f'<p>Ticket minus bill of lading: {h(delta) + " kg" if delta is not None else "Missing ticket"}. '
                  f'Carrier invoice minus flat rate: USD {h(check["freight_delta_usd"])}.</p>'
                  f'<p>Source revisions: {h(s["source_version"])}. Accounting revision: {journal[0] if journal else "—"}.</p>')
    action = "/case/" + case + "/investigate?" + urlencode({"version": version, "token": run_token(version)})
    buttons = "".join(f'<button type="submit" formaction="{h(action + "&focus=" + key)}">{title}</button> '
                      for key, title in FOCUS.items())
    body += panel("AI investigation", '<p>Choose a review focus to build a cited handoff for Finance.</p>'
                  f'<form id="agent-run" data-status="/case/{h(case)}/agents" method="post" action="{h(action)}">{buttons}</form><p id="run-message" role="status"></p><script src="/assets/agent-status.js" defer></script>')
    form = (f'<form method="get"><label>Question about an open exception<input name="q" maxlength="400" '
            f'value="{h(q)}" required></label><button>Find supporting procedure</button></form>')
    if q:
        answer = evidence(s, q)
        form += (f'<p>{h(answer["action"])} · {h(answer["ref"])} · {h(", ".join(answer["records"]))}</p>'
                 if answer["status"] == "draft" else '<p>Manual review required. No supporting procedure matched.</p>')
    body += question_panel(case, version)
    return views.SHELL.substitute(title=case, body=body + panel("Procedure lookup", form))

def reserve_review():
    if access.enabled():
        try:
            database.reserve(access.principal.get())
        except database.QuotaExceeded as exc:
            raise HTTPException(429, "Shared review quota reached", headers={"Retry-After": "60"}) from exc
        except database.StoreUnavailable as exc:
            raise HTTPException(503, "Review quota unavailable") from exc


def run_token(version):
    return hmac.new(os.environ["REVIEW_PASSWORD"].encode(), (f"{access.principal.get()}:{version}" if access.enabled() else version).encode(), hashlib.sha256).hexdigest()


@app.post("/case/{case}/investigate", response_class=HTMLResponse)
def investigate_case(case: str, version: str, token: str, focus: str = "finance"):
    if focus not in FOCUS or not secrets.compare_digest(token, run_token(version)):
        raise HTTPException(403, "Open the shipment and choose a review focus.")
    packet = records(case)[case]
    s = snapshot(case, packet)
    journal = packet.get("accounting")
    current = revision(s, packet)
    back = f'<a href="/case/{h(case)}">Return to current shipment</a>'
    def stale_response():
        telemetry.record(case, "stale revision")
        return HTMLResponse(views.SHELL.substitute(title=case, body=back + panel("Source records changed",
                            "Reload the shipment and investigate the new revision.")), status_code=409)
    if current != version:
        return stale_response()
    try:
        reserve_review()
        run = investigation.investigate(s, focus, current)
    except investigation.CapacityExceeded as exc:
        telemetry.record(case, "capacity denied")
        raise HTTPException(429, "Investigations are busy. Retry shortly.", headers={"Retry-After": "2"}) from exc
    if records(case)[case] != packet:
        return stale_response()
    telemetry.record(case, "delivered", run, journal[1] if journal else None)
    checks = run["checks"]
    body = NAV + back + f'<h1>Investigation handoff</h1><p>{h(case)} · {h(run["engine"])}</p>'
    if run["warning"]:
        body += panel("Model review required", h(run["warning"]))
    for report in run["agents"]:
        actions = ", ".join(fact["tool"] for fact in report["facts"]) or "No open checks"
        body += panel(report["agent"], f'<p><strong>{h(report["status"])}</strong> · {h(report["engine"])} · {h(actions)}</p>')
    score = run["risk"]["probability_open_at_cutoff"]
    body += panel("Triage", f'<p>Estimated cutoff risk: {score:.0%} (synthetic model). '
                  f'{s["hours_to_cutoff"]} hours to cutoff. Focus: {FOCUS[focus]}.</p>')
    for index, fact in enumerate(run["facts"], 1):
        passage = next((p["text"] for p in fact["passages"] if p["id"] == fact["citation"]), "")
        body += panel(f'{index}. {fact["owner"]}', f'<p>{h(fact["finding"])}</p><p>{h(fact["action"])}</p>'
                      f'<p>Evidence: {h(", ".join(fact["records"]))} · {h(fact["procedure"])}</p>'
                      f'<p>Knowledge citation: {h(fact["citation"]) or "Manual review"}</p><blockquote>{h(passage)}</blockquote>')
    if not run["facts"]:
        body += panel("No open rule exceptions", "The available records passed the configured flat-rate checks.")
    manual = journal[1] if journal else {}
    decisions = "".join(f'<tr><th>{label}</th><td>{disposition(manual.get(key, "no journal entry"))}</td>'
                        f'<td>{disposition(checks[result])}</td></tr>' for label, key, result in
                        [("Customer billing", "billing", "billing"), ("Carrier payable", "payable", "carrier_invoice")])
    body += panel("Human decision", '<table><tr><th>Decision</th><th>Recorded by Finance</th>'
                  '<th>Proposed for review</th></tr>' + decisions + '</table>'
                  f'<p>Finance records its decision in Financial Operations. Snapshot: {h(version)}.</p>')
    return views.SHELL.substitute(title="Investigation handoff", body=body)


@app.get("/case/{case}/agents")
def current_agents(case: str):
    packet = records(case)[case]
    s = snapshot(case, packet)
    version = revision(s, packet)
    return {"version": version, "agents": agent_rows(reconcile(s) if s else None, version)}


@app.get("/assets/agent-status.js")
def agent_script():
    return FileResponse(Path(__file__).with_name("agent-status.js"), media_type="text/javascript")


NAV = ('<nav aria-label="PoC"><a href="/">Review queue</a> · '
       '<a href="/knowledge">Knowledge base</a> · <a href="/observability">Agent observability</a></nav>')


@app.get("/knowledge", response_class=HTMLResponse)
def knowledge():
    body = NAV + "<h1>Shipment knowledge base</h1><p>Versioned training policies used by the investigation agents.</p>"
    for code, doc in PROCEDURES.items():
        excerpts = "".join(f'<p><strong>{h(p["id"])}</strong> · {h(p["text"])}</p>' for p in doc["passages"])
        body += panel(f'{code} · {doc["ref"]}', f'<p>{h(doc["owner"])} · {h(doc["domain"])} scope</p>' + excerpts)
    return views.SHELL.substitute(title="Knowledge base", body=body)


@app.get("/observability", response_class=HTMLResponse)
def observability():
    allowed = {key.strip() for key in os.getenv("SHOWCASE_CASES", DEFAULT_CASES).split(",") if key.strip()}
    try:
        events = database.recent(access.principal.get()) if access.enabled() else telemetry.recent(allowed)
    except (sqlite3.Error, database.StoreUnavailable) as exc:
        raise HTTPException(503, "Telemetry store unavailable") from exc
    chats = [event for event in events if event["outcome"].startswith("chat: ")]
    events = [event for event in events if not event["outcome"].startswith("chat: ")]
    reports = [report for event in events for report in event["reports"]]
    body = NAV + "<h1>Agent observability</h1><p>Latest 1,000 permitted chat and investigation events. Refresh after a run.</p>"
    body += chat_dashboard(chats)
    totals = {key: sum(e["outcome"] == key for e in events) for key in ("delivered", "stale revision", "capacity denied")}
    body += panel("Investigation outcomes", f'<p>{totals["delivered"]} delivered · {totals["stale revision"]} '
                  f'stale revision rejections · {totals["capacity denied"]} capacity rejections</p>')
    if not events:
        body += panel("No investigation runs recorded", "Investigate an allowlisted shipment to populate this view.")
    for name, _ in DOMAINS.values():
        rows = [r for r in reports if r["agent"] == name]
        if not rows:
            continue
        comparable = [r for r in rows if r["agreement"] is not None]
        elapsed = sorted(r["ms"] for r in rows)
        p95 = elapsed[(95 * len(elapsed) + 99) // 100 - 1]
        body += panel(name, f'<p>{len(rows)} delivered reviews · p95 specialist latency {p95} ms · '
                      f'{sum(bool(r["warning"]) for r in rows)} fallback or manual-review warnings</p>'
                      f'<p>Findings with policy evidence: {sum(r["cited"] for r in rows)} / {sum(r["findings"] for r in rows)}. '
                      f'Agreement with recorded Finance decision: {sum(r["agreement"] for r in comparable)} / {len(comparable)}.</p>')
    body += "<p>Agreement uses the journal at review time. Unreviewed decisions are excluded. Repeat runs count separately.</p>"
    for event in events[:20]:
        parts = []
        for report in event["reports"]:
            parts.append(f'<p><strong>{h(report["agent"])}</strong> · {h(report["engine"])} · '
                         f'{h(report["warning"] or "Checks passed")}</p>')
            if "risk" in report:
                refs = ", ".join(report["policy_refs"]) or "No cited passage"
                parts.append(f'<p>{h(report["model"])} cutoff risk {report["risk"]:.0%} · {h(refs)} · '
                             f'{disposition(report["proposal"])}</p>')
        details = "".join(parts)
        body += panel(f'Run {event["id"]} · {event["created"]} UTC · {event["shipment"]}', f'<p>{h(event["outcome"])}</p>' + details)
    return views.SHELL.substitute(title="Agent observability", body=body)


def chat_dashboard(events):
    live = sum(e["outcome"] == "chat: live tools" for e in events)
    fallbacks = sum(e["outcome"] == "chat: provider fallback" for e in events)
    elapsed = sorted(e["reports"][0]["ms"] for e in events)
    latency = f" · p95 {elapsed[(95 * len(elapsed) + 99) // 100 - 1]} ms" if elapsed else ""
    summary = (f"<p><strong>{len(events)} chat turns</strong> · {live} live tool runs · "
               f"{fallbacks} provider fallbacks · {len(events) - live - fallbacks} local or redirected{latency}</p>")
    if not events:
        return panel("Interactive agent activity", summary + "<p>Ask a question on an allowlisted shipment to record a turn.</p>")
    rows = []
    for event in events[:20]:
        item = event["reports"][0]
        tools = "<br>".join(f'{h(call["name"])} · {h(call["call_id"])} · {h(call["provider_id"] or "—")}'
                            for call in item["trace"]) or "—"
        model = item["model"] or "—"
        receipt = item["provider_id"] or "—"
        evidence = ", ".join(item["passages"]) or "—"
        outcome = event["outcome"].removeprefix("chat: ")
        rows.append(f'<tr><td>#{event["id"]} · <a href="/case/{h(event["shipment"])}">{h(event["shipment"])}</a>'
                    f'<br>{h(event["created"])} UTC<br>{h(item["role"])}</td>'
                    f'<td>{h(outcome)} · {item["ms"]} ms<br>{h(item["assembly"] or item["reason"] or "")}</td>'
                    f'<td>{h(model)}<br>{h(receipt)}</td><td>{tools}</td><td>{h(evidence)}</td></tr>')
    return panel("Interactive agent activity", summary + '<div class="wrap"><table>'
                 '<tr><th>Turn</th><th>Outcome</th><th>Model and final response</th><th>Executed tools</th>'
                 '<th>Citations</th></tr>' + "".join(rows) + '</table></div>'
                 '<p>Chat turns show execution evidence. Finance agreement below applies to investigations.</p>')


def question_panel(case, version, role="finance"):
    options = "".join(f'<option value="{key}"{" selected" if key == role else ""}>{h(name)}</option>'
                      for key, (name, _) in ask.ROLES.items())
    form = (f'<form id="agent-chat" method="post" action="/case/{h(case)}/ask">'
            f'<input type="hidden" name="version" value="{h(version)}">'
            f'<input type="hidden" name="token" value="{run_token(version)}">'
            f'<label>Review role<select name="role">{options}</select></label>'
            '<label>Your question<textarea name="question" rows="3" maxlength="400" required '
            'placeholder="Why is carrier payable on hold?"></textarea></label>'
            '<button type="submit">Ask agent</button></form>')
    hint = ("<p>Choose a role to focus the answer. Try asking about a carrier variance, a scale ticket, "
            "a contract price, a billing hold, or cutoff risk. The shared demo viewer can choose any role.</p>")
    transcript = '<div id="agent-conversation" aria-live="polite"></div><p id="agent-reply-status" role="status"></p>'
    return panel("Ask an agent", hint + transcript + form + '<script src="/assets/agent-chat.js" defer></script>')


@app.post("/case/{case}/ask", response_class=HTMLResponse)
def ask_agent(case: str, version: Annotated[str, Form(max_length=500)], token: Annotated[str, Form(max_length=64)],
              role: Annotated[str, Form(max_length=20)], question: Annotated[str, Form(min_length=1, max_length=400)],
              fragment: Annotated[bool, Form()] = False, context: Annotated[str, Form(max_length=400)] = ""):
    started = monotonic()
    packet = records(case)[case]
    s = snapshot(case, packet)
    if role not in ask.ROLES or not secrets.compare_digest(token, run_token(version)):
        raise HTTPException(403, "Open the shipment and select a supported review role.")
    if revision(s, packet) != version:
        raise HTTPException(409, "Shipment records changed. Reopen the case and ask again.")
    try:
        reserve_review()
        result = ask.answer(s, role, question.strip(), packet.get("accounting", (0, {}))[1], context)
    except investigation.CapacityExceeded as exc:
        raise HTTPException(429, "Agents are busy. Try again shortly.", headers={"Retry-After": "2"}) from exc
    if records(case)[case] != packet:
        raise HTTPException(409, "Shipment records changed. Reopen the case and ask again.")
    body = ""
    telemetry.record_chat(case, role, version, round((monotonic() - started) * 1000), result)
    content = f'<p><strong>{h(ask.ROLES[role][0])}</strong> · {h(case)}</p><p>{h(question)}</p>'
    if result["message"]:
        content += f'<p>{h(result["message"])}</p>'
    content += "".join(f'<p>{h(line)}</p>' for line in result["lines"])
    body += panel("Shipment response", content + f'<p>Source revision: {h(version)}</p>')
    if result.get("receipt") is not None:
        receipt = result["receipt"]
        trace = "".join(f'<li><code>{h(call["name"])}</code> · {h(call["call_id"])}</li>'
                        for call in result["trace"])
        provider = "Vertex AI" if result["provider"] == "vertex_native" else "OpenRouter"
        body += panel(f"Live {provider} agent · tools executed",
                      f'<p>Requested model: {h(result["configured_model"])} · '
                      f'Served model: {h(receipt["served_model"] or "Unavailable")}</p>'
                      f'<p>Final provider response ID: <code>{h(receipt["request_id"] or "Unavailable")}</code></p>'
                      f'<p>Answer assembly: {h(receipt["assembly"])}</p><ol>{trace}</ol>')
    else:
        body += f'<p>{h(result.get("model_note", "No provider call was needed for this answer."))}</p>'
    for report in result["reports"]:
        details = ""
        if report["warning"]:
            details += f'<p>{h(report["warning"])}</p>'
        for fact in report["facts"]:
            excerpt = next((p["text"] for p in fact["passages"] if p["id"] == fact["citation"]), "")
            details += (f'<p>{h(fact["finding"])} {h(fact["action"])}</p>'
                        f'<p>Owner: {h(fact["owner"])} · Records: {h(", ".join(fact["records"]))} · '
                        f'Policy: {h(fact["citation"]) or "Manual review"}</p><blockquote>{h(excerpt)}</blockquote>')
        body += panel(report["agent"], details)
    if fragment:
        return HTMLResponse(body)
    back = NAV + f'<p><a href="/case/{h(case)}">Return to {h(case)}</a></p><h1>Agent answer</h1>'
    return views.SHELL.substitute(title="Agent answer", body=back + body + question_panel(case, version, role))


@app.get("/assets/agent-chat.js")
def agent_chat_script():
    return FileResponse(Path(__file__).with_name("agent-chat.js"), media_type="text/javascript")
