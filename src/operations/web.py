import os
import secrets
from contextlib import asynccontextmanager
from html import escape
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field, ValidationError

from src.operations import store

login = HTTPBasic()


def operator(credentials: Annotated[HTTPBasicCredentials, Depends(login)]):
    password = os.getenv("OPERATIONS_PASSWORD", "")
    if not password or credentials.username != "operator" or not secrets.compare_digest(credentials.password.encode("utf-8"), password.encode("utf-8")):
        raise HTTPException(401, "Operator credentials required", headers={"WWW-Authenticate": "Basic"})


@asynccontextmanager
async def lifespan(app):
    store.initialize()
    yield


app = FastAPI(title="LSK Operations", lifespan=lifespan)
ui_auth = [Depends(operator)]


class Edit(BaseModel):
    expected_revision: int = Field(ge=0)
    record: dict


def register_name(department: str):
    if department not in store.REGISTERS:
        raise HTTPException(404, "Unknown department")
    return department


@app.get("/", response_class=HTMLResponse, dependencies=ui_auth)
def home():
    links = "".join(f'<li><a href="/apps/{r}">{escape(t)}</a></li>' for r, t in store.TITLES.items())
    return f'<html lang="en"><title>LSK Operations</title><main style="font:18px system-ui;margin:4rem"><h1>LSK Operations</h1><p>Open a departmental register.</p><ul>{links}</ul></main></html>'


@app.get("/apps/{department}", response_class=HTMLResponse, dependencies=ui_auth)
def workspace(department: Annotated[str, Depends(register_name)]):
    return (Path(__file__).parent / "register.html").read_text().replace("DEPARTMENT_TITLE", store.TITLES[department])


@app.get("/api/registers/{department}", dependencies=ui_auth)
def index(department: Annotated[str, Depends(register_name)]):
    return {"shipments": store.cases(department), "schema": store.REGISTERS[department].model_json_schema()}


@app.get("/api/registers/{department}/{case_id}", dependencies=ui_auth)
def read(case_id: str, department: Annotated[str, Depends(register_name)]):
    return store.history(department, case_id)


@app.put("/api/registers/{department}/{case_id}", dependencies=ui_auth)
def write(case_id: str, edit: Edit, department: Annotated[str, Depends(register_name)]):
    import re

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
