import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from urllib.parse import parse_qs, urlencode

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, ValidationError

from src.operations import store, views

login = HTTPBasic()


def operator(credentials: Annotated[HTTPBasicCredentials, Depends(login)]):
    password = os.getenv("OPERATIONS_PASSWORD", "")
    if not password or credentials.username != "operator" or not secrets.compare_digest(credentials.password, password):
        raise HTTPException(401, "Operator credentials required", headers={"WWW-Authenticate": "Basic"})


@asynccontextmanager
async def lifespan(app):
    store.initialize()
    yield


app = FastAPI(title="LSK Operations Suite", lifespan=lifespan)
ui_auth = [Depends(operator)]


class Edit(BaseModel):
    expected_revision: int = Field(ge=0)
    record: dict


def register_name(department: str):
    if department not in store.REGISTERS:
        raise HTTPException(404, "Unknown department")
    return department


Department = Annotated[str, Depends(register_name)]


@app.get("/", response_class=HTMLResponse, dependencies=ui_auth)
def home():
    return views.home()


@app.get("/assets/portal.css", include_in_schema=False)
def stylesheet():
    return FileResponse(Path(__file__).parent / "portal.css", media_type="text/css")


@app.get("/apps/{department}", response_class=HTMLResponse, dependencies=ui_auth)
def workspace(department: Department, case: str = "", saved: int | None = None):
    if not case:
        cases = views.work_queue(department)
        case = "S-1042" if "S-1042" in cases or not cases else cases[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", case):
        raise HTTPException(422, "Use letters, digits, a hyphen or an underscore for the shipment ID.")
    rows = store.history(department, case)
    message = f"Saved revision {saved}." if rows and saved == rows[0]["revision"] else ""
    return views.register(department, case, rows, message=message)


@app.post("/apps/{department}/{case_id}", response_class=HTMLResponse, dependencies=ui_auth)
async def save_form(request: Request, case_id: str, department: Department):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", case_id):
        raise HTTPException(422, "Invalid shipment ID")
    body = parse_qs((await request.body()).decode(), keep_blank_values=True)
    fields = {name: values[-1] for name, values in body.items()}
    rev = fields.pop("revision", "")
    signature = fields.pop("token", "")
    if not rev.isdecimal() or not secrets.compare_digest(signature, views.token(department, case_id, rev)):
        raise HTTPException(403, "Reopen this record before saving.")
    if department == "scales":
        for name in ("ticket", "gross_kg", "tare_kg"):
            if fields.get(name) == "":
                fields[name] = None
    try:
        version = store.save(department, case_id, int(rev), fields)
    except (ValidationError, store.Conflict) as exc:
        conflict = isinstance(exc, store.Conflict)
        message = ("Another edit was saved. Compare your entries with the latest revision below and reload before editing."
                   if conflict else " ".join(
                       (views.LABELS.get(str(e["loc"][0]), str(e["loc"][0])) + ": " if e["loc"] else "")
                       + e["msg"].removeprefix("Value error, ") for e in exc.errors()))
        rows = store.history(department, case_id)
        stale = conflict or (rows[0]["revision"] if rows else 0) != int(rev)
        page = views.register(department, case_id, rows, fields, message, error=True, conflict=stale)
        return HTMLResponse(page, status_code=409 if stale else 422)
    query = urlencode({"case": case_id, "saved": version})
    return RedirectResponse(f"/apps/{department}?{query}", status_code=303)


@app.get("/api/registers/{department}", dependencies=ui_auth)
def index(department: Department):
    return {"shipments": store.cases(department), "schema": store.REGISTERS[department].model_json_schema()}


@app.get("/api/registers/{department}/{case_id}", dependencies=ui_auth)
def read(case_id: str, department: Department):
    return store.history(department, case_id)


@app.put("/api/registers/{department}/{case_id}", dependencies=ui_auth)
def write(case_id: str, edit: Edit, department: Department):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", case_id):
        raise HTTPException(422, "Invalid shipment ID")
    try:
        return {"revision": store.save(department, case_id, edit.expected_revision, edit.record)}
    except store.Conflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/source-packets/{case_id}")
def export(case_id: str, x_api_key: str = Header(default="")):
    key = os.getenv("DEMO_API_KEY", "")
    if not key or not secrets.compare_digest(key, x_api_key):
        raise HTTPException(401, "Reader key required")
    packet = store.source_packet(case_id)
    if not packet:
        raise HTTPException(404, "Unknown shipment")
    return packet
