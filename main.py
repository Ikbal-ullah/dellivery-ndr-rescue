"""The front door: every request from the internet arrives here first."""

import logging
import os
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

import agent
import db
import tms
import worker
from console.routes import router as pages

logging.basicConfig(level=logging.WARNING)  # library INFO logs contain web addresses with pincodes
LONGEST_MESSAGE = 2000


@asynccontextmanager
async def lifespan(app):
    db.connect()
    if os.environ.get("WORKER", "1") == "1":
        worker.start()
    yield
    worker.stop()
    db.close()


app = FastAPI(title="Dellivery NDR Rescue", lifespan=lifespan)
app.include_router(pages)


@app.exception_handler(psycopg.OperationalError)
def database_down(request, error):
    """Without the notebook we must not act. The worker finishes any saved write once it is back."""
    logging.getLogger("rescue").error("Database is not answering: %s", type(error).__name__)
    return JSONResponse({"error": "We have a short technical problem. Please try again."}, 503)


@app.get("/health")
def health():
    """The hosting service calls this to check that we, and our database, are alive."""
    db.row("SELECT 1 AS ok")
    return {"status": "ok"}


# --- The endpoints the judges' tests use -------------------------------------------------------


class NewConversation(BaseModel):
    awb: str
    tms_api_key: str


class NewMessage(BaseModel):
    text: str


def _eval_only():
    if os.environ.get("EVAL_API") != "1":
        raise HTTPException(404)


def _tenant_for(api_key):
    """Each TMS key is its own account, so data and rate limits never mix."""
    if api_key == os.environ.get("TMS_API_KEY"):
        return 0
    db.run("INSERT INTO tenants (api_key) VALUES (%s) ON CONFLICT DO NOTHING", api_key)
    return db.row("SELECT id FROM tenants WHERE api_key = %s", api_key)["id"]


@app.post("/api/eval/conversations")
def eval_open(new: NewConversation):
    _eval_only()
    client = tms.TMSClient(new.tms_api_key)
    try:
        ndr = client.find_ndr(new.awb)  # first, so that a wrong key is never saved
        opted_out = ndr and client.get_shipment(new.awb)["opted_out"]
    except tms.TMSUnavailable:
        return JSONResponse({"error": "The TMS is not answering. Please try again."}, 503)
    except tms.TMSError as error:
        return JSONResponse({"error": f"The TMS said no: {error.code}"}, 400)
    if ndr is None:
        return JSONResponse({"error": "No failed delivery for this AWB"}, 404)
    conversation_id, text = agent.open_chat(_tenant_for(new.tms_api_key), ndr, "test", opted_out)
    return {"conversation_id": conversation_id, "messages": _as_json([text] if text else [])}


@app.post("/api/eval/conversations/{conversation_id}/messages")
def eval_message(conversation_id: str, new: NewMessage):
    _eval_only()
    if not db.row("SELECT 1 AS ok FROM conversations WHERE id = %s", conversation_id):
        return JSONResponse({"error": "No such conversation"}, 404)
    return {"messages": _as_json(agent.receive(conversation_id, new.text[:LONGEST_MESSAGE]))}


def _as_json(replies):
    return [{"text": text} for text in replies]
