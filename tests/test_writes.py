"""The most important tests: exactly one booking, whatever the TMS does."""

import httpx
import pytest
from psycopg.types.json import Jsonb

import db
import writes

MONDAY = {"date": "2026-12-28", "slot": "evening", "note": ""}
TUESDAY = {"date": "2026-12-29", "slot": "morning", "note": ""}


def conversation(awb="A1"):
    return db.row(
        "INSERT INTO conversations (id, tenant_id, source, ndr_id, awb, brand, reason_code,"
        " customer, address) VALUES (%s, 0, 'test', 'N1', %s, 'Plum', 'X', %s, %s) RETURNING *",
        "c-" + awb, awb, Jsonb({}), Jsonb({}),
    )


def test_200_flaky_runs_give_200_single_bookings(courier):
    courier.lost_replies = 0.5
    courier.errors = 0.2
    waits = 0
    for number in range(200):
        awb = f"A{number}"
        courier.add(awb)
        write = writes.save(conversation(awb), "reattempt", MONDAY)
        while writes.carry_out(write) != "done":  # what the background worker does
            waits += 1
        assert courier.bookings(awb) == ["reattempt 2026-12-28 evening"]
    assert waits > 0  # the TMS really was bad enough to make us give up and come back


def test_the_plan_is_in_the_notebook_before_anything_is_sent(courier, monkeypatch):
    courier.add()
    write = writes.save(conversation(), "reattempt", MONDAY)

    class PowerCut(Exception):
        pass

    client = writes.client_for(0)
    real_write = client.write

    def booked_then_crashed(path, body, key):
        real_write(path, body, key)
        raise PowerCut

    monkeypatch.setattr(client, "write", booked_then_crashed)
    with pytest.raises(PowerCut):
        writes.carry_out(write)

    after_restart = db.row("SELECT * FROM writes WHERE status = 'pending'")
    assert after_restart["idempotency_key"] == write["idempotency_key"]
    monkeypatch.setattr(client, "write", real_write)
    assert writes.carry_out(after_restart) == "done"
    assert len(courier.bookings()) == 1


def test_same_decision_twice_keeps_one_key(courier):
    courier.add()
    chat = conversation()
    first = writes.save(chat, "reattempt", MONDAY)
    writes.carry_out(first)
    again = writes.save(chat, "reattempt", MONDAY)
    writes.carry_out(again)
    assert again["idempotency_key"] == first["idempotency_key"]
    assert len(courier.bookings()) == 1


def test_a_changed_mind_gets_a_new_key(courier):
    courier.add()
    chat = conversation()
    for body in (MONDAY, TUESDAY, MONDAY):
        assert writes.carry_out(writes.save(chat, "reattempt", body)) == "done"
    assert len(courier.bookings()) == 3
    assert courier.parcels["A1"]["next_attempt"]["date"] == "2026-12-28"


def test_an_old_unsent_booking_cannot_undo_a_newer_one(courier):
    courier.add()
    chat = conversation()
    courier.down = True
    assert writes.carry_out(writes.save(chat, "reattempt", MONDAY)) == "pending"
    courier.down = False
    writes.carry_out(writes.save(chat, "reattempt", TUESDAY))
    assert db.rows("SELECT * FROM writes WHERE status = 'pending'") == []
    assert courier.bookings() == ["reattempt 2026-12-29 morning"]


def test_a_yes_from_the_tms_that_it_does_not_show_is_not_done(courier, monkeypatch):
    courier.add()
    monkeypatch.setattr(courier, "_write", lambda *a: httpx.Response(200, json={}))
    assert writes.carry_out(writes.save(conversation(), "reattempt", MONDAY)) == "unconfirmed"
