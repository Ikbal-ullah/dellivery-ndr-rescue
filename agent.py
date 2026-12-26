"""The manager: decides what to say and what to book. Plain rules, no AI in this file."""

import logging
import uuid
from datetime import timedelta

from psycopg.types.json import Jsonb

import dates
import db
import texts
import tms
import understand
import writes

log = logging.getLogger("rescue")

MAX_MISSES = 3  # after this many messages we can't understand, a person takes over
RESCUED = ("reattempt", "address", "prepaid")  # a return is resolved, but not rescued
# What the AI is told about our last question. Never contains personal details.
ASKED = {
    "reattempt": "to confirm a delivery day and time", "address": "about the address",
    "prepaid": "to confirm switching to online payment", "rto": "to confirm returning the order",
}
ASKED_FIRST = {
    "ADDRESS_ISSUE": "for the correct address", "COD_NOT_READY": "whether to pay online instead",
    "CUSTOMER_REFUSED": "why the order was refused, and whether to deliver again or return it",
}


# What a brand may switch off. A new delivery day is always allowed: it is the point of the rescue.
ANY_BRAND = {
    "tone": "plain", "actions": ["address", "prepaid", "rto"],
    "languages": ["en", "hi", "hinglish", "ta"],
}


# --- Settings per brand -----------------------------------------------------------------------


def rules_for(tenant_id, brand):
    """What this brand allows. A brand nobody has set up gets everything."""
    return db.row("SELECT tone, actions, languages FROM brand_settings WHERE tenant_id = %s"
                  " AND brand = %s", tenant_id, brand) or ANY_BRAND


def _rules(chat):
    return rules_for(chat["tenant_id"], chat["brand"])


def _allowed(chat, kind):
    return kind == "reattempt" or kind in _rules(chat)["actions"]


def _speak(rules, language):
    """The customer's language if the brand supports it, otherwise the brand's first one."""
    return language if language in rules["languages"] else rules["languages"][0]


# --- Opening a chat ---------------------------------------------------------------------------


def open_chat(tenant_id, ndr, source, opted_out=False):
    """Start the right conversation for this failed delivery. Returns its id and first message.

    Someone who opted out before gets no message at all. For the chats we start ourselves (live),
    a STOP about any other parcel of the same phone number counts too. A test chat is opened on
    purpose, and all sandbox parcels share one phone number, so there only its own parcel counts.
    """
    if source == "live" and _said_stop(tenant_id, ndr["customer"].get("phone")):
        opted_out = True
    language = ndr["customer"].get("preferred_language")
    rules = rules_for(tenant_id, ndr["brand"])
    language = language and _speak(rules, language)
    text = texts.opening(ndr["reason_code"], language, ndr["brand"], rules)
    with db.transaction() as t:
        chat = t.execute(
            "INSERT INTO conversations (id, tenant_id, source, ndr_id, awb, brand, reason_code,"
            " customer, address, language, failed_at, status)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            " ON CONFLICT DO NOTHING RETURNING *",
            (uuid.uuid4().hex, tenant_id, source, ndr["ndr_id"], ndr["awb"], ndr["brand"],
             ndr["reason_code"], Jsonb(ndr["customer"]), Jsonb(ndr["address"]), language,
             ndr["attempted_at"], "opted_out" if opted_out else "waiting"),
        ).fetchone()
        if chat and not opted_out:
            _save_reply(t, chat, text)
            _event(t, chat, "contacted", ndr["reason_code"])
    return chat and chat["id"], None if opted_out else text


# --- One customer message ---------------------------------------------------------------------


def receive(conversation_id, text, client_id=None):
    """Handle one message and return our replies. Never raises: a customer never sees an error."""
    chat = _load(conversation_id)
    with db.parcel_lock(chat["tenant_id"], chat["awb"]):  # one message at a time per parcel
        message = db.row(
            "INSERT INTO messages (conversation_id, sender, text, client_id, handled)"
            " VALUES (%s, 'customer', %s, %s, FALSE) ON CONFLICT DO NOTHING RETURNING *",
            conversation_id, text, client_id,
        )
        if message is None:  # the same message delivered twice
            return []
        return answer(message)


def answer(message):
    """Work out and save the replies to a message that is already in the notebook."""
    chat = _load(message["conversation_id"])
    if chat["human"] or chat["status"] == "opted_out":
        replies = []
    else:
        try:
            replies = _respond(chat, message["text"])
        except Exception as error:
            # Only the kind of error is logged: its text could hold personal details.
            log.error("chat %s failed: %s", chat["id"], type(error).__name__)
            replies = _hand_over(chat, "our_error")
    with db.transaction() as t:  # the replies and the new state are saved together, or not at all
        t.execute("UPDATE messages SET handled = TRUE WHERE id = %s", (message["id"],))
        _save_state(t, chat)
        for reply in replies:
            _save_reply(t, chat, reply)
    return replies


def _respond(chat, text):
    pending = chat["pending"] or {}
    missing = pending.get("kind") == "address" and _missing(pending)
    reading = understand.read(
        text,
        asked=ASKED.get(pending.get("kind")) or ASKED_FIRST.get(chat["reason_code"], "for a delivery day and time"),
        customer=chat["customer"],
        private=missing in ("line1", "landmark"),
    )
    chat["language"] = _speak(_rules(chat), reading.language or chat["language"] or "en")
    chat["ai_cost_inr"] += reading.cost_inr
    if chat["status"] != "resolved":
        chat["status"] = "talking"
    db.log(chat["id"], "understood", f"{reading.want} (by {reading.read_by})")

    want = reading.want
    if want == "opt_out":
        return _opt_out(chat)
    if _is_about_address(chat, reading, missing):
        return _address(chat, reading, text, missing)
    if want == "confirm" and pending.get("ready"):
        # "Yes, Monday evening" is a yes only if it names what we asked about.
        if not _names_a_time(reading) or _wish(chat, reading) == (pending.get("date"), pending.get("slot")):
            return _do_it(chat)
    if want == "reattempt" or _names_a_time(reading):
        return _reattempt(chat, reading)

    chat["misses"] = chat["misses"] + 1 if want == "unclear" else 0
    if chat["misses"] >= MAX_MISSES:
        return _hand_over(chat, "not_understood")
    if want == "prepaid":
        return _propose(chat, "prepaid")
    if want == "return":
        return _propose(chat, "rto")
    if want == "discount":
        chat["pending"] = None
        return _say(chat, "no_promise")
    if want == "abuse":
        chat["pending"], chat["status"] = None, "closed"
        return _say(chat, "polite_close")
    if want == "person":
        return _hand_over(chat, "customer_asked")
    if want == "off_topic":
        return _say(chat, "redirect")
    if want == "confirm":
        return _yes_to_a_question(chat)
    if want == "deny":
        return _no(chat, pending)
    if want == "thanks" and chat["outcome"]:
        return _say(chat, "all_set")
    return _say(chat, "options")


# --- Re-attempt -------------------------------------------------------------------------------


def _names_a_time(reading):
    return bool(reading.day or reading.day_of_month or reading.slot)


def _wish(chat, reading):
    """The day and slot wanted now: new words first, then what we were already discussing."""
    known = chat["pending"] if (chat["pending"] or {}).get("kind") == "reattempt" else None
    known = known or _last_booking(chat) or {}
    wanted = dates.work_out(reading.day, reading.day_of_month, dates.now().date())
    return (wanted.isoformat() if wanted else known.get("date")), reading.slot or known.get("slot")


def _reattempt(chat, reading):
    chat["misses"] = 0
    return _offer(chat, *_wish(chat, reading))


def _offer(chat, day, slot):
    """Check the day by our rules, then ask for what is missing or ask for a yes."""
    if not day:
        chat["pending"] = {"kind": "reattempt", "slot": slot}
        return _ask_day(chat)
    day, moment, language = dates.parse(day), dates.now(), chat["language"]
    problem = dates.problem_with(day, slot, moment)
    lines = []
    if problem:  # say why not, and offer the nearest day that works
        lines = _say(chat, f"problem_{problem}")
        day = dates.nearest(day, slot, moment)
    shown = texts.show_date(day, language)
    chat["pending"] = {"kind": "reattempt", "date": day.isoformat(), "slot": slot, "ready": bool(slot)}
    if slot:
        lines += _say(chat, "confirm_reattempt", date=shown, slot=texts.SLOTS[language][slot])
    else:
        lines += _say(chat, "ask_slot", date=shown)
    return [" ".join(lines)]


def _ask_day(chat):
    moment = dates.now()
    days = [moment.date() + timedelta(days=ahead) for ahead in range(dates.FURTHEST + 1)]
    free = [day for day in days if dates.problem_with(day, None, moment) is None]
    return _say(chat, "ask_day", days=", ".join(texts.show_date(d, chat["language"]) for d in free))


def _last_booking(chat):
    if chat["outcome"] != "reattempt":
        return None
    found = db.row(
        "SELECT body FROM writes WHERE conversation_id = %s AND kind = 'reattempt'"
        " AND status = 'done' ORDER BY id DESC LIMIT 1", chat["id"],
    )
    return found and found["body"]


# --- Address ----------------------------------------------------------------------------------


def _missing(pending):
    return next((part for part in ("line1", "landmark", "pincode") if part not in pending), None)


def _is_about_address(chat, reading, missing):
    if reading.want in ("return", "prepaid", "abuse", "person", "discount"):
        return False
    collecting = (chat["pending"] or {}).get("kind") == "address"
    if missing in ("line1", "landmark"):  # whatever they write is the answer, unless it is a day
        return bool(reading.address) or not _names_a_time(reading)
    if collecting:
        return bool(reading.address)
    if reading.want == "address" or {"line1", "pincode"} <= reading.address.keys():
        return True
    return chat["reason_code"] == "ADDRESS_ISSUE" and bool(reading.address)


def _address(chat, reading, text, missing):
    chat["misses"] = 0
    if not _allowed(chat, "address"):
        return _hand_over(chat, "brand_does_not_allow_address")
    pending = chat["pending"] if (chat["pending"] or {}).get("kind") == "address" else {"kind": "address"}
    pending = {**pending, **reading.address, "ready": False}
    if missing == "landmark" and not reading.address:
        pending["landmark"] = "" if reading.want == "deny" else text.strip()  # they may have none
    elif missing == "line1" and not reading.address and reading.want not in ("deny", "confirm"):
        pending["line1"] = text.strip()
    if _names_a_time(reading):  # address and slot in one message: keep the slot for afterwards
        pending["then"] = _wish(chat, reading)
    chat["pending"] = pending

    pincode = pending.get("pincode")
    if pincode:
        problem = _pincode_problem(chat, pincode)
        if problem:
            del pending["pincode"]
            return _say(chat, problem, pincode=pincode)
    still = _missing(pending)
    if still:
        return _say(chat, f"ask_{still}")
    pending["ready"] = True
    return _say(
        chat, "confirm_address",
        line1=pending["line1"], landmark=pending["landmark"] or "-", pincode=pincode,
    )


def _pincode_problem(chat, pincode):
    if len(pincode) != 6 or pincode[0] == "0":
        return "bad_pincode"
    try:
        return None if writes.client_for(chat["tenant_id"]).delivers_to(pincode) else "unserved_pincode"
    except tms.TMSUnavailable:
        return None  # carry on: the TMS checks the pincode again when we write the address


# --- Asking for a yes, and acting on it -------------------------------------------------------


def _propose(chat, kind):
    if not _allowed(chat, kind):  # a person decides, so the customer is never stuck
        return _hand_over(chat, f"brand_does_not_allow_{kind}")
    chat["pending"] = {"kind": kind, "ready": True}
    return _say(chat, f"confirm_{kind}")


def _yes_to_a_question(chat):
    """A yes when we were not waiting to book anything."""
    if chat["outcome"] in ("reattempt", "rto"):
        return _say(chat, "all_set")
    if (chat["pending"] or {}).get("kind") == "address" or (
        chat["reason_code"] == "ADDRESS_ISSUE" and not chat["outcome"]
    ):
        return _say(chat, f"ask_{_missing(chat['pending'] or {})}")
    if chat["reason_code"] == "COD_NOT_READY" and _allowed(chat, "prepaid")\
            and not chat["outcome"] and not chat["pending"]:
        return _propose(chat, "prepaid")  # we had asked "would you like to pay online?"
    return _ask_day(chat)


def _no(chat, pending):
    chat["pending"] = None
    if pending.get("kind") in ("rto", "prepaid"):
        return _ask_day(chat)
    if pending or chat["outcome"] or chat["reason_code"] == "ADDRESS_ISSUE":
        return _say(chat, "options")
    if chat["reason_code"] == "COD_NOT_READY":
        return _ask_day(chat)
    return _propose(chat, "rto")  # "no" to "shall we come again?" may mean a return, so ask


def _do_it(chat):
    """The customer said a clear yes. Write it, check it, and only then say it is done."""
    pending = chat["pending"]
    kind = pending["kind"]
    if not _allowed(chat, kind):  # the brand switched it off after we asked
        return _hand_over(chat, f"brand_does_not_allow_{kind}")
    if kind == "reattempt":
        moment = dates.now()  # the day may have become too late since we asked
        if dates.problem_with(dates.parse(pending["date"]), pending["slot"], moment):
            return _offer(chat, pending["date"], pending["slot"])
        body = {"date": pending["date"], "slot": pending["slot"], "note": "Agreed in chat"}
    elif kind == "address":
        body = {
            "line1": pending["line1"], "landmark": pending["landmark"],
            "city": chat["address"].get("city", ""), "pincode": pending["pincode"],
        }
    elif kind == "prepaid":
        body = {"mode": "prepaid"}
    else:
        body = {"reason": "Customer does not want the order"}
    write = writes.save(chat, kind, body)
    return _after_write(chat, write, writes.carry_out(write), pending)


def _after_write(chat, write, result, pending=None):
    """What to tell the customer, depending on what the TMS really shows."""
    kind, body, pending = write["kind"], write["body"], pending or {}
    if result == "pending":
        chat["pending"] = None
        return _say(chat, "delayed")
    if result != "done":
        chat["pending"] = None
        return _hand_over(chat, f"write_{result}")
    chat["pending"], chat["outcome"], chat["status"] = None, kind, "resolved"
    chat["resolved_at"] = chat["resolved_at"] or dates.now()
    if kind == "reattempt":
        language = chat["language"] or "en"
        shown = texts.show_date(dates.parse(body["date"]), language)
        return _say(chat, "done_reattempt", date=shown, slot=texts.SLOTS[language][body["slot"]])
    if kind == "rto":
        return _say(chat, "done_rto")
    # A new address or payment still needs a delivery day: offer that as a separate step.
    done = _say(chat, f"done_{kind}")
    return [" ".join(done + (_offer(chat, *pending["then"]) if pending.get("then") else _ask_day(chat)))]


def _opt_out(chat):
    """STOP needs no confirmation. We go silent at once, even if the TMS is down.

    It covers the customer, not only this parcel: their other live chats go silent too.
    """
    chat["pending"], chat["status"] = None, "opted_out"
    db.run(
        "UPDATE conversations SET status = 'opted_out', pending = NULL WHERE id = %s"
        " OR (source = 'live' AND tenant_id = %s AND customer->>'phone' = %s)",
        chat["id"], chat["tenant_id"], chat["customer"].get("phone"),
    )
    writes.carry_out(writes.save(chat, "opt_out", {}))
    return _say(chat, "opted_out")


def _hand_over(chat, why):
    chat["pending"], chat["status"], chat["misses"] = None, "ops", 0
    db.log(chat["id"], "handed_to_ops", why)
    return _say(chat, "handed")


# --- Work that comes back later (called by worker.py) ------------------------------------------


def finish_write(write):
    """Retry a booking the TMS did not answer, with the same key, then tell the customer."""
    with db.parcel_lock(write["tenant_id"], write["awb"]):
        write = db.row("SELECT * FROM writes WHERE id = %s AND status = 'pending'", write["id"])
        if write is None:  # already finished, or replaced by a newer decision
            return
        result = writes.carry_out(write)
        chat = _load(write["conversation_id"])
        if result == "pending" or write["kind"] == "opt_out":
            return
        if chat["status"] == "opted_out":  # they said STOP while the booking was waiting
            db.log(chat["id"], "not_told_after_stop", write["kind"])
            return
        replies = _after_write(chat, write, result)
        with db.transaction() as t:
            _save_state(t, chat)
            if not chat["human"]:
                for reply in replies:
                    _save_reply(t, chat, reply)


def finish_message(message):
    """Answer a message we had saved but not answered when the program stopped."""
    chat = _load(message["conversation_id"])
    with db.parcel_lock(chat["tenant_id"], chat["awb"]):
        message = db.row("SELECT * FROM messages WHERE id = %s AND NOT handled", message["id"])
        if message:
            answer(message)


def remind(chat):
    """One reminder, only if they still have not replied and the parcel still needs it."""
    parcel = writes.client_for(chat["tenant_id"]).get_shipment(chat["awb"])
    with db.parcel_lock(chat["tenant_id"], chat["awb"]):
        if parcel["status"] != "NDR" or parcel["opted_out"]:
            status = "opted_out" if parcel["opted_out"] else "closed"
            db.run("UPDATE conversations SET status = %s WHERE id = %s AND status = 'waiting'",
                   status, chat["id"])
            db.log(chat["id"], "fixed_elsewhere", parcel["status"])
            return
        with db.transaction() as t:
            due = t.execute(
                "UPDATE conversations SET reminded_at = now() WHERE id = %s AND status = 'waiting'"
                " AND reminded_at IS NULL AND NOT human RETURNING *", (chat["id"],),
            ).fetchone()
            if due:
                language = _speak(_rules(due), due["language"] or "en")
                _save_reply(t, due, texts.say("reminder", language, brand=due["brand"]))
                _event(t, due, "reminder_sent")


def give_to_ops(chat):
    """Still silent after the reminder: the desk takes it, and we send nothing more."""
    with db.parcel_lock(chat["tenant_id"], chat["awb"]):
        moved = db.row(
            "UPDATE conversations SET status = 'ops' WHERE id = %s AND status = 'waiting'"
            " RETURNING id", chat["id"],
        )
        if moved:
            db.log(chat["id"], "handed_to_ops", "no_reply")


# --- The ops desk ------------------------------------------------------------------------------


def take_over(chat, by_human):
    """While a person has the chat, the bot reads nothing and says nothing."""
    with db.parcel_lock(chat["tenant_id"], chat["awb"]):
        db.run(
            "UPDATE conversations SET human = %s, status = CASE WHEN status IN ('waiting', 'closed')"
            " THEN 'talking' ELSE status END WHERE id = %s", by_human, chat["id"],
        )
        db.log(chat["id"], "human_took_over" if by_human else "handed_back_to_bot")


def staff_says(chat, text):
    """A message typed by the desk. Refused after STOP, for people too."""
    with db.parcel_lock(chat["tenant_id"], chat["awb"]):
        chat = _load(chat["id"])
        if not chat["human"] or chat["status"] == "opted_out":
            return False
        with db.transaction() as t:
            _save_reply(t, chat, text, sender="staff")
        return True


# --- Small helpers ----------------------------------------------------------------------------


def _said_stop(tenant_id, phone):
    return db.row(
        "SELECT 1 AS ok FROM conversations WHERE tenant_id = %s AND customer->>'phone' = %s"
        " AND status = 'opted_out' LIMIT 1", tenant_id, phone) is not None


def _load(conversation_id):
    return db.row("SELECT * FROM conversations WHERE id = %s", conversation_id)


def _say(chat, name, **values):
    return [texts.say(name, chat["language"], _rules(chat)["tone"], brand=chat["brand"], **values)]


def _save_state(t, chat):
    t.execute(
        "UPDATE conversations SET language = %s, status = %s, pending = %s, outcome = %s,"
        " misses = %s, ai_cost_inr = %s, resolved_at = %s WHERE id = %s",
        (chat["language"], chat["status"], Jsonb(chat["pending"]) if chat["pending"] else None,
         chat["outcome"], chat["misses"], chat["ai_cost_inr"], chat["resolved_at"], chat["id"]),
    )


def _save_reply(t, chat, text, sender="bot"):
    t.execute(
        "INSERT INTO messages (conversation_id, sender, text) VALUES (%s, %s, %s)",
        (chat["id"], sender, text),
    )


def _event(t, chat, kind, detail=""):
    t.execute(
        "INSERT INTO events (conversation_id, kind, detail) VALUES (%s, %s, %s)",
        (chat["id"], kind, detail),
    )
