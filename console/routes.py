"""The pages: the ops console (behind a password), the customer's chat, and the start page."""

import os
import secrets
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

import agent
import dates
import db
import tms
import writes

router = APIRouter()
pages = Jinja2Templates(Path(__file__).parent / "templates")
pages.env.filters["ist"] = lambda at: at.astimezone(dates.IST).strftime("%d %b, %H:%M:%S") if at else "-"

PER_PAGE = 50
FILTERS = {
    "source": ["live", "test"],
    "status": ["waiting", "talking", "resolved", "ops", "closed", "opted_out"],
    "reason_code": ["CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED", "ADDRESS_ISSUE",
                    "COD_NOT_READY", "CUSTOMER_REFUSED"],
    "language": ["en", "hi", "hinglish", "ta"],
}


# The first page: what went wrong, in plain words, and a reply the visitor can try.
SITUATIONS = [
    ("CUSTOMER_NOT_REACHABLE", "Nobody was at home", "Tomorrow evening"),
    ("ADDRESS_ISSUE", "The address was wrong", "Flat 302, Sector 21, near City Mall, 560038"),
    ("COD_NOT_READY", "The customer had no cash", "Can I pay online?"),
    ("CUSTOMER_REFUSED", "The customer refused the parcel", "I don't want it, send it back"),
    ("FUTURE_DELIVERY_REQUESTED", "The customer asked for a later day", "Day after tomorrow, morning"),
]


def staff_only(request: Request, given: HTTPBasicCredentials = Depends(HTTPBasic())):
    password = os.environ.get("CONSOLE_PASSWORD")
    if not password:
        raise HTTPException(503, "Set CONSOLE_PASSWORD to open the console")
    if not secrets.compare_digest(given.password.encode(), password.encode()):
        raise HTTPException(401, headers={"WWW-Authenticate": "Basic"})
    if request.headers.get("sec-fetch-site") == "cross-site" and request.method == "POST":
        raise HTTPException(403)  # another website may not press our buttons


# --- Ops console ------------------------------------------------------------------------------


@router.get("/console", dependencies=[Depends(staff_only)])
def chat_list(request: Request, page: int = 1, search: str = "", reminded: str = ""):
    chosen = {name: request.query_params.get(name, "") for name in FILTERS}
    # Only our own column names from FILTERS go into the SQL. Values are always sent separately.
    where = [f"{name} = %s" for name in FILTERS if chosen[name]]
    values = [chosen[name] for name in FILTERS if chosen[name]]
    if reminded:
        where.append("reminded_at IS NOT NULL")
    if search:
        where.append("(awb ILIKE %s OR brand ILIKE %s)")
        values += [f"%{search}%"] * 2
    condition = " AND ".join(where) or "TRUE"
    chats = db.rows(
        "SELECT c.*, (SELECT text FROM messages m WHERE m.conversation_id = c.id ORDER BY id DESC"
        f" LIMIT 1) AS last_text FROM conversations c WHERE {condition}"
        " ORDER BY status = 'ops' DESC, (SELECT max(at) FROM messages m WHERE m.conversation_id = c.id"
        " AND sender = 'customer') DESC NULLS LAST, opened_at DESC LIMIT %s OFFSET %s",
        *values, PER_PAGE + 1, (max(page, 1) - 1) * PER_PAGE,
    )
    return pages.TemplateResponse(request, "list.html", {
        "chats": chats[:PER_PAGE], "more": len(chats) > PER_PAGE, "page": max(page, 1),
        "metrics": metrics(condition, values), "filters": FILTERS, "chosen": chosen, "search": search,
        "reminded": reminded,
    })


def metrics(condition="TRUE", values=()):
    """The client's numbers, for the chats that match the filters."""
    m = db.row(
        "SELECT count(*) AS contacted, count(resolved_at) AS resolved,"
        " count(*) FILTER (WHERE EXISTS (SELECT 1 FROM messages m WHERE"
        " m.conversation_id = conversations.id AND m.sender = 'customer')) AS replied,"
        " count(reminded_at) AS reminded,"
        " count(*) FILTER (WHERE outcome = ANY(%s)) AS rescued,"
        " count(*) FILTER (WHERE status = 'ops' OR human) AS with_ops,"
        " count(*) FILTER (WHERE status = 'opted_out') AS opted_out,"
        " extract(epoch FROM percentile_cont(0.5) WITHIN GROUP (ORDER BY resolved_at - opened_at))"
        f" / 60 AS minutes, sum(ai_cost_inr) AS cost FROM conversations WHERE {condition}",
        list(agent.RESCUED), *values,
    )
    m["rescued_percent"] = 100 * m["rescued"] / m["contacted"] if m["contacted"] else 0
    m["rescued_of_replied"] = 100 * m["rescued"] / m["replied"] if m["replied"] else None
    m["cost_per_rescue"] = m["cost"] / m["rescued"] if m["rescued"] else None
    return m


def find(conversation_id):
    chat = db.row("SELECT * FROM conversations WHERE id = %s", conversation_id)
    if chat is None:
        raise HTTPException(404, "No such conversation")
    return chat


@router.get("/console/brands", dependencies=[Depends(staff_only)])
def brand_list(request: Request):
    """Settings are for our own account only, so they can never change an eval tester's chats."""
    names = db.rows("SELECT DISTINCT brand FROM conversations WHERE tenant_id = 0 ORDER BY brand")
    return pages.TemplateResponse(request, "brands.html", {
        "brands": [{"name": n["brand"], **agent.rules_for(0, n["brand"])} for n in names],
        "actions": agent.ANY_BRAND["actions"], "languages": agent.ANY_BRAND["languages"],
    })


@router.post("/console/brands", dependencies=[Depends(staff_only)])
def save_brand(brand: str = Form(), tone: Literal["plain", "warm"] = Form(),
               actions: list[Literal["address", "prepaid", "rto"]] = Form([]),
               languages: list[Literal["en", "hi", "hinglish", "ta"]] = Form()):
    db.run(
        "INSERT INTO brand_settings (tenant_id, brand, tone, actions, languages)"
        " VALUES (0, %s, %s, %s, %s) ON CONFLICT (tenant_id, brand) DO UPDATE"
        " SET tone = EXCLUDED.tone, actions = EXCLUDED.actions, languages = EXCLUDED.languages",
        brand, tone, actions, languages,
    )
    return RedirectResponse("/console/brands", 303)


@router.get("/console/{conversation_id}", dependencies=[Depends(staff_only)])
def chat_view(request: Request, conversation_id: str):
    return pages.TemplateResponse(request, "conversation.html", {
        "messages": db.rows("SELECT * FROM messages WHERE conversation_id = %s ORDER BY id", conversation_id),
        **record_of(conversation_id),
    })


def record_of(conversation_id):
    """What we wrote to the TMS for this parcel, and every step on the way."""
    return {
        "chat": find(conversation_id),
        "writes": db.rows("SELECT * FROM writes WHERE conversation_id = %s ORDER BY id", conversation_id),
        "timeline": db.rows(
            "SELECT at, kind, detail FROM events WHERE conversation_id = %s UNION ALL"
            " SELECT at, sender || '_message', '' FROM messages WHERE conversation_id = %s UNION ALL"
            " SELECT created_at, 'write_saved', kind || ', key ' || left(idempotency_key, 8)"
            " FROM writes WHERE conversation_id = %s ORDER BY at",
            conversation_id, conversation_id, conversation_id),
    }


@router.post("/console/{conversation_id}/takeover", dependencies=[Depends(staff_only)])
def takeover(conversation_id: str, on: bool = Form()):
    agent.take_over(find(conversation_id), on)
    return RedirectResponse(f"/console/{conversation_id}", 303)


@router.post("/console/{conversation_id}/say", dependencies=[Depends(staff_only)])
def staff_message(conversation_id: str, text: str = Form(min_length=1, max_length=2000)):
    if not agent.staff_says(find(conversation_id), text):
        raise HTTPException(409, "Take over the chat first. After STOP nobody may write.")
    return RedirectResponse(f"/console/{conversation_id}", 303)


# --- The customer's chat page. The long random id in the address is the key to it. -------------


class Typed(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    client_id: str = Field(max_length=64)


@router.get("/chat/{conversation_id}")
def customer_page(request: Request, conversation_id: str, demo: bool = False):
    chat = find(conversation_id)
    replies = [reply for code, _, reply in SITUATIONS if code == chat["reason_code"]]
    return pages.TemplateResponse(request, "customer.html", {
        "chat": chat, "replies": [*replies, "Yes", "STOP"] if demo else []})


@router.get("/chat/{conversation_id}/messages")
def customer_messages(conversation_id: str, after: int = 0):
    return db.rows(
        "SELECT id, sender, text FROM messages WHERE conversation_id = %s AND id > %s ORDER BY id",
        conversation_id, after,
    )


@router.post("/chat/{conversation_id}/messages")
def customer_writes(conversation_id: str, typed: Typed):
    find(conversation_id)
    agent.receive(conversation_id, typed.text, typed.client_id)
    return {"ok": True}


# --- Start here: a new failed delivery to play with ---------------------------------------------


@router.get("/")
def start_page(request: Request, error: str = ""):
    # The judges' login is shown only where the test endpoints are on, never in a real rollout.
    login = os.environ.get("CONSOLE_PASSWORD") if os.environ.get("EVAL_API") == "1" else None
    return pages.TemplateResponse(request, "start.html", {
        "situations": SITUATIONS, "error": error, "login": login})


@router.post("/demo")
def new_demo(reason_code: str = Form(), language: str = Form("")):
    if reason_code not in FILTERS["reason_code"] or language not in ["", *FILTERS["language"]]:
        raise HTTPException(422)
    body = {"reason_code": reason_code, "customer_name": "Test Customer"}
    if language:
        body["language"] = language
    try:
        ndr = writes.client_for(0).write("/v1/sandbox/ndr", body, str(uuid.uuid4()))
    except (tms.TMSError, tms.TMSUnavailable):
        return RedirectResponse("/?error=The+TMS+sandbox+is+not+answering.+Please+try+again.", 303)
    ndr["customer"]["preferred_language"] = language or None
    conversation_id, _ = agent.open_chat(0, ndr, "test")
    return RedirectResponse(f"/demo/{conversation_id}", 303)


@router.get("/demo/{conversation_id}")
def side_by_side(request: Request, conversation_id: str):
    chat = find(conversation_id)
    story = next((title for code, title, _ in SITUATIONS if code == chat["reason_code"]), "")
    return pages.TemplateResponse(request, "demo.html", {"chat": chat, "story": story})


@router.get("/demo/{conversation_id}/record")
def demo_record(request: Request, conversation_id: str):
    """The record of one practice chat, without a login. Never for a real customer's chat."""
    record = record_of(conversation_id)
    if record["chat"]["source"] != "test":
        raise HTTPException(404, "No such conversation")
    return pages.TemplateResponse(request, "demo_record.html", record)
