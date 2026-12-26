"""The booking register: write it down, send it, read it back, only then call it done."""

import os
import uuid

from psycopg.types.json import Jsonb

import db
import tms

PATHS = {
    "reattempt": "reattempt",
    "address": "address",
    "prepaid": "payment-mode",
    "rto": "rto",
    "opt_out": "opt-out",
}
# A new re-attempt cancels an unsent return, and the other way round.
RIVALS = {"reattempt": ["reattempt", "rto"], "rto": ["reattempt", "rto"]}

_clients = {}


def client_for(tenant_id):
    """The messenger for this account. Accounts never share a key or a rate limit."""
    if tenant_id not in _clients:
        key = db.row("SELECT api_key FROM tenants WHERE id = %s", tenant_id)["api_key"]
        _clients[tenant_id] = tms.TMSClient(key or os.environ["TMS_API_KEY"])
    return _clients[tenant_id]


def save(conversation, kind, body):
    """Step 1: write down what we are about to do, before doing it."""
    tenant_id, awb = conversation["tenant_id"], conversation["awb"]
    rivals = RIVALS.get(kind, [kind])
    with db.transaction() as t:
        latest = t.execute(
            "SELECT * FROM writes WHERE tenant_id = %s AND awb = %s AND kind = ANY(%s)"
            " ORDER BY id DESC LIMIT 1",
            (tenant_id, awb, rivals),
        ).fetchone()
        # The same decision again (a second "yes", or a restart) must keep its key.
        # The TMS books twice if the same date arrives with a different key.
        if latest and (latest["kind"], latest["body"]) == (kind, body):
            if latest["status"] in ("pending", "done"):
                return latest
        # A new decision: forget older ones that never went through, so they can't undo it.
        t.execute(
            "UPDATE writes SET status = 'replaced', finished_at = now()"
            " WHERE tenant_id = %s AND awb = %s AND kind = ANY(%s) AND status = 'pending'",
            (tenant_id, awb, rivals),
        )
        return t.execute(
            "INSERT INTO writes (conversation_id, tenant_id, awb, kind, body, idempotency_key)"
            " VALUES (%s, %s, %s, %s, %s, %s) RETURNING *",
            (conversation["id"], tenant_id, awb, kind, Jsonb(body), str(uuid.uuid4())),
        ).fetchone()


def carry_out(write):
    """Steps 2 to 4: send it, read the parcel back, mark it. Safe to call again and again.

    done         the TMS shows it
    pending      the TMS is not answering; we will try again with the same key
    rejected     the TMS said no
    unconfirmed  the TMS said yes but does not show it; a person must look
    """
    client, awb = client_for(write["tenant_id"]), write["awb"]
    try:
        if write["status"] != "done":
            path = f"/v1/shipments/{awb}/{PATHS[write['kind']]}"
            client.write(path, write["body"], write["idempotency_key"])
        if not shows(client.get_shipment(awb), write):
            return _finish(write, "unconfirmed")
    except tms.TMSUnavailable:
        db.log(write["conversation_id"], "tms_not_answering", write["kind"])
        return "pending"
    except tms.TMSError as error:
        return _finish(write, "rejected", error.code)
    return _finish(write, "done")


def shows(shipment, write):
    """Does the parcel in the TMS really look the way we asked?"""
    kind, body = write["kind"], write["body"]
    if kind == "reattempt":
        booked = shipment.get("next_attempt") or {}
        return shipment["status"] == "REATTEMPT_SCHEDULED" and all(
            booked.get(field) == body[field] for field in ("date", "slot")
        )
    if kind == "address":
        return all((shipment["address"].get(field) or "") == body[field] for field in body)
    if kind == "prepaid":
        return shipment["payment_mode"].startswith("PREPAID")
    if kind == "rto":
        return shipment["status"].startswith("RTO")
    return shipment["opted_out"]


def _finish(write, status, error=None):
    db.run(
        "UPDATE writes SET status = %s, error = %s, finished_at = now() WHERE id = %s",
        status, error, write["id"],
    )
    db.log(write["conversation_id"], f"write_{status}", f"{write['kind']} {error or ''}".strip())
    return status
