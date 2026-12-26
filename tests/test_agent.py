"""Whole conversations against the fake TMS. The word rules read the messages: no AI is called."""

import json
import threading
from datetime import datetime

import httpx
import pytest

import agent
import dates
import db
import understand
import worker
import writes


@pytest.fixture(autouse=True)
def tuesday_morning(monkeypatch):
    # Tuesday 22 Dec 2026, so that the next three days are all deliverable.
    monkeypatch.setattr(dates, "now", lambda: datetime(2026, 12, 22, 10, tzinfo=dates.IST))


def chat_with(courier, reason="CUSTOMER_NOT_REACHABLE", language="en", source="test"):
    parcel = courier.add(reason=reason, language=language)
    return parcel, agent.open_chat(0, writes.client_for(0).find_ndr("A1"), source)[0]


def talk(chat, *lines):
    for line in lines:
        replies = agent.receive(chat, line)
    return " ".join(replies)


def state(chat):
    return db.row("SELECT * FROM conversations WHERE id = %s", chat)


def test_nothing_is_written_before_a_yes(courier):
    parcel, chat = chat_with(courier)
    assert "Thursday 24 Dec in the evening" in talk(chat, "day after tomorrow evening")
    assert courier.bookings() == []
    assert "booked for Thursday 24 Dec" in talk(chat, "Yes, correct")
    assert parcel["next_attempt"] == {"date": "2026-12-24", "slot": "evening"}


def test_day_and_slot_in_two_messages(courier):
    parcel, chat = chat_with(courier)
    talk(chat, "tomorrow", "in the morning", "yes")
    assert parcel["next_attempt"] == {"date": "2026-12-23", "slot": "morning"}


def test_changing_the_slot_while_confirming(courier):
    parcel, chat = chat_with(courier)
    talk(chat, "tomorrow morning", "yes but evening")
    assert courier.bookings() == []
    talk(chat, "yes")
    assert parcel["next_attempt"] == {"date": "2026-12-23", "slot": "evening"}


def test_changing_the_mind_after_booking(courier):
    parcel, chat = chat_with(courier)
    talk(chat, "tomorrow morning", "yes", "make it friday instead", "yes")
    assert parcel["next_attempt"] == {"date": "2026-12-25", "slot": "morning"}
    assert len(courier.bookings()) == 2


def test_yes_twice_books_once(courier):
    _, chat = chat_with(courier)
    talk(chat, "tomorrow morning", "yes", "yes", "yes")
    assert len(courier.bookings()) == 1


def test_sunday_is_explained_and_the_next_day_offered(courier, monkeypatch):
    monkeypatch.setattr(dates, "now", lambda: datetime(2026, 12, 25, 10, tzinfo=dates.IST))
    parcel, chat = chat_with(courier)
    reply = talk(chat, "day after tomorrow evening")
    assert "Sundays" in reply and "Monday 28 Dec in the evening" in reply
    talk(chat, "yes")
    assert parcel["next_attempt"]["date"] == "2026-12-28"


def test_address_with_a_short_pincode(courier):
    parcel, chat = chat_with(courier, "ADDRESS_ISSUE", "hinglish")
    reply = talk(chat, "Address galat hai. B-17, Green Park Extension, SBI ATM ke paas, pincode 11001")
    assert "11001" in reply
    assert "110016" in talk(chat, "Sorry, 110016 hai")
    assert parcel["address"]["pincode"] == "400013"
    talk(chat, "Haan sahi hai")
    assert parcel["address"] == {
        "line1": "B-17, Green Park Extension", "landmark": "SBI ATM", "city": "Mumbai", "pincode": "110016",
    }


def test_address_piece_by_piece_and_unserved_pincode(courier):
    parcel, chat = chat_with(courier, "ADDRESS_ISSUE")
    assert "landmark" in talk(chat, "Flat 9, Rose Apartments")
    assert "pincode" in talk(chat, "Blue water tank")
    assert "do not deliver" in talk(chat, "999999")
    talk(chat, "560038", "yes")
    assert parcel["address"]["landmark"] == "Blue water tank"


def test_address_and_slot_in_one_message(courier):
    parcel, chat = chat_with(courier, "ADDRESS_ISSUE")
    talk(chat, "Come tomorrow evening. Flat 9, Rose Apartments, near SBI ATM, pincode 560038")
    assert "Wednesday 23 Dec in the evening" in talk(chat, "yes")
    assert courier.bookings() == []
    talk(chat, "yes")
    assert parcel["next_attempt"] == {"date": "2026-12-23", "slot": "evening"}


def test_switch_to_online_payment(courier):
    parcel, chat = chat_with(courier, "COD_NOT_READY", "hi")
    talk(chat, "क्या मैं ऑनलाइन भुगतान कर सकता हूँ?")
    assert parcel["payment_mode"] == "COD"
    talk(chat, "हाँ, सही है")
    assert parcel["payment_mode"] == "PREPAID_PENDING"


def test_return_only_after_a_yes(courier):
    parcel, chat = chat_with(courier, "CUSTOMER_REFUSED", "ta")
    talk(chat, "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.")
    assert parcel["status"] == "NDR"
    talk(chat, "ஆம், சரி")
    assert parcel["status"] == "RTO_CONFIRMED"


@pytest.mark.parametrize("message", ["STOP", "stop", "Stop!", "stop bhejna band karo", "please stop messaging me",
                                     "pls dont send anymore msgs", "mat bhejo message", "Do not send me any more messages",
                                     "Please remove my number from your list", "मुझे मैसेज मत भेजो"])
def test_stop_opts_out_and_then_silence(courier, message):
    parcel, chat = chat_with(courier)
    talk(chat, "tomorrow morning")
    assert len(agent.receive(chat, message)) == 1
    assert parcel["opted_out"]
    assert agent.receive(chat, "yes") == [] and courier.bookings() == []


def test_stop_works_even_if_the_tms_is_down(courier):
    _, chat = chat_with(courier)
    courier.down = True
    assert "not get any more" in talk(chat, "STOP")
    assert state(chat)["status"] == "opted_out"


def test_stop_wasting_my_time_is_not_an_opt_out(courier):
    parcel, chat = chat_with(courier)
    reply = talk(chat, "You people are useless idiots, stop wasting my time")
    assert "ndr-desk@" in reply
    assert not parcel["opted_out"] and parcel["timeline"] == []


@pytest.mark.parametrize("message", [
    "stop the delivery, I don't need it", "no message came to me, bring it tomorrow evening",
    "I did not get your message", "don't stop, bring it tomorrow",
])
def test_these_are_not_opt_outs(message):
    assert not understand.is_stop(message)


def test_angry_but_wants_the_parcel(courier):
    parcel, chat = chat_with(courier)
    talk(chat, "Useless people! Bring it tomorrow evening", "yes")
    assert parcel["next_attempt"] == {"date": "2026-12-23", "slot": "evening"}


@pytest.mark.parametrize("message", ["Give me 20% discount and I will accept it", "Pehle refund do phir lunga"])
def test_never_promises_money(courier, message):
    parcel, chat = chat_with(courier)
    reply = talk(chat, message)
    assert "20" not in reply and ("cannot" in reply or "nahi" in reply)
    assert parcel["timeline"] == []


def test_language_switch_midway(courier):
    _, chat = chat_with(courier, language="en")
    assert "நாளை" not in talk(chat, "tomorrow")
    assert "புதன்" in talk(chat, "மாலை வாருங்கள்")


def test_unknown_language_opens_in_two(courier):
    _, chat = chat_with(courier, language=None)
    first = db.row("SELECT text FROM messages WHERE conversation_id = %s", chat)["text"]
    assert "Hello" in first and "नमस्ते" in first


def test_three_messages_we_cannot_read_go_to_a_person(courier):
    _, chat = chat_with(courier)
    talk(chat, "xyzzy", "qwerty", "asdf")
    assert state(chat)["status"] == "ops"


def test_a_bug_in_our_code_is_never_shown_to_the_customer(courier, monkeypatch):
    _, chat = chat_with(courier)
    monkeypatch.setattr(agent, "_respond", lambda *a: 1 / 0)
    assert "Our team" in talk(chat, "hello")
    assert state(chat)["status"] == "ops"


def test_tms_down_then_the_worker_finishes_and_tells_the_customer(courier):
    parcel, chat = chat_with(courier)
    courier.down = True
    assert "not booked yet" in talk(chat, "tomorrow morning", "yes")
    courier.down = False
    db.run("UPDATE writes SET created_at = now() - interval '1 minute'")
    worker.tidy_up()
    assert len(courier.bookings()) == 1
    last = db.row("SELECT text FROM messages ORDER BY id DESC LIMIT 1")["text"]
    assert "booked for Wednesday 23 Dec" in last


def test_restart_after_booking_but_before_replying(courier, monkeypatch):
    """The worst moment to lose power: the TMS has it, the customer has not heard."""
    parcel, chat = chat_with(courier)
    talk(chat, "tomorrow morning")

    class PowerCut(BaseException):
        pass

    def crash(*args):
        raise PowerCut

    with monkeypatch.context() as broken:
        broken.setattr(agent, "_save_state", crash)
        with pytest.raises(PowerCut):
            agent.receive(chat, "yes")
    assert len(courier.bookings()) == 1

    db.run("UPDATE messages SET at = now() - interval '1 minute' WHERE NOT handled")
    worker.tidy_up()
    assert len(courier.bookings()) == 1
    assert "booked" in db.row("SELECT text FROM messages ORDER BY id DESC LIMIT 1")["text"]


def test_two_yeses_at_the_same_moment_book_once(courier):
    _, chat = chat_with(courier)
    talk(chat, "tomorrow morning")
    threads = [threading.Thread(target=agent.receive, args=(chat, "yes")) for _ in range(5)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert len(courier.bookings()) == 1


def test_one_reminder_then_the_ops_desk(courier):
    _, chat = chat_with(courier, source="live")
    db.run("UPDATE conversations SET opened_at = now() - interval '5 hours'")
    worker.tidy_up(), worker.tidy_up()
    assert len(db.rows("SELECT * FROM messages")) == 2
    db.run("UPDATE conversations SET reminded_at = now() - interval '13 hours'")
    worker.tidy_up()
    assert state(chat)["status"] == "ops"
    assert len(db.rows("SELECT * FROM messages")) == 2


def two_live_parcels(courier, first_phone="9000012345", second_phone="9000012345"):
    """Two parcels, both found by our own finder."""
    courier.add()
    ndr = writes.client_for(0).find_ndr("A1")
    chats = []
    for awb, phone in (("A1", first_phone), ("A2", second_phone)):
        courier.add(awb)
        chats.append(agent.open_chat(0, {
            **ndr, "awb": awb, "ndr_id": "N" + awb, "customer": {**ndr["customer"], "phone": phone}}, "live")[0])
    return chats


def test_stop_covers_every_live_parcel_of_that_customer(courier):
    first, second = two_live_parcels(courier)
    talk(first, "STOP")
    db.run("UPDATE conversations SET opened_at = now() - interval '5 hours'")
    worker.tidy_up()
    sent = db.rows("SELECT * FROM messages WHERE conversation_id = %s", second)
    assert state(second)["status"] == "opted_out" and len(sent) == 1  # only the first hello
    agent.take_over(state(second), True)
    assert not agent.staff_says(state(second), "hello")  # not even the desk

    courier.add("A3")
    ndr = {**writes.client_for(0).find_ndr("A1"), "awb": "A3", "ndr_id": "NA3"}
    assert agent.open_chat(0, ndr, "live")[1] is None  # a later parcel is never announced


def test_stop_does_not_silence_other_customers_or_new_test_chats(courier):
    first, second = two_live_parcels(courier, second_phone="9000099999")
    talk(first, "STOP")
    assert state(second)["status"] == "waiting"
    ndr = {**writes.client_for(0).find_ndr("A2"), "ndr_id": "N-test"}
    assert agent.open_chat(0, ndr, "test")[1]


def test_no_done_message_after_stop(courier):
    _, chat = chat_with(courier)
    talk(chat, "tomorrow morning")
    courier.down = True
    talk(chat, "yes"), talk(chat, "STOP")
    before = len(db.rows("SELECT * FROM messages"))
    courier.down = False
    db.run("UPDATE writes SET created_at = now() - interval '1 minute'")
    worker.tidy_up()
    assert len(db.rows("SELECT * FROM messages")) == before
    assert state(chat)["status"] == "opted_out"


# --- What the AI is allowed to see and do ------------------------------------------------------


def test_the_ai_never_sees_personal_details(courier, monkeypatch):
    seen = []
    monkeypatch.setattr(understand, "_ask_ai", lambda text, asked: seen.append(text + asked))
    _, chat = chat_with(courier, "ADDRESS_ISSUE")
    talk(chat, "I am Meena, call 90000 12345. Flat 302, Shanti Apartments, near SBI ATM, pincode 560038")
    talk(chat, "it is House 14, 2nd Cross, landmark Hanuman temple, 560 038", "what is happening")
    assert len(seen) == 3
    for secret in ("Meena", "12345", "302", "Shanti", "SBI", "560038", "560 038", "14", "Hanuman"):
        assert secret not in "".join(seen)


def test_a_bare_landmark_never_goes_to_the_ai(courier, monkeypatch):
    _, chat = chat_with(courier, "ADDRESS_ISSUE")
    talk(chat, "Flat 9, Rose Apartments")
    monkeypatch.setattr(understand, "_ask_ai", lambda *a: pytest.fail("the AI was called"))
    talk(chat, "Blue water tank")


def fake_ai(monkeypatch, answer, status=200):
    def reply(request):
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(status, json={
            "steps": [{"type": "thought"},
                      {"type": "model_output", "content": [{"type": "text", "text": json.dumps(answer)}]}],
            "usage": {"total_input_tokens": 1000, "total_output_tokens": 100},
        })

    client = httpx.Client(transport=httpx.MockTransport(reply))
    monkeypatch.setattr(understand, "_ai_client", lambda: client)
    monkeypatch.setenv("GEMINI_API_KEY", "first")


def test_a_good_ai_answer_is_used_and_its_cost_is_counted(courier, monkeypatch):
    fake_ai(monkeypatch, {"want": "reattempt", "day": "tomorrow", "day_of_month": None, "slot": "evening", "language": "en"})
    _, chat = chat_with(courier)
    assert "Wednesday 23 Dec in the evening" in talk(chat, "same time as my office ends, next day")
    assert 0 < state(chat)["ai_cost_inr"] < 10


@pytest.mark.parametrize("answer", [
    {"want": "give_refund", "day": None, "day_of_month": None, "slot": None, "language": "en"},
    {"hello": 1}, httpx.ReadTimeout("slow"),
])
def test_a_bad_or_missing_ai_answer_falls_back_to_the_rules(courier, monkeypatch, answer):
    fake_ai(monkeypatch, answer)
    _, chat = chat_with(courier)
    assert "Wednesday 23 Dec in the evening" in talk(chat, "tomorrow evening please")


def test_the_backup_model_answers_when_the_first_is_over_its_limit(monkeypatch):
    form = {"want": "return", "day": None, "day_of_month": None, "slot": None, "language": "en"}

    def reply(request):
        if json.loads(request.content)["model"] == understand.MODEL:
            return httpx.Response(429)
        return httpx.Response(200, json={
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(form)}]}]})

    client = httpx.Client(transport=httpx.MockTransport(reply))
    monkeypatch.setattr(understand, "_ai_client", lambda: client)
    monkeypatch.setenv("GEMINI_API_KEY", "first")
    reading = understand.read("my cousin got me one already", asked="which day")
    assert (reading.want, reading.read_by) == ("return", "ai")


@pytest.mark.parametrize("status, tries", [
    (400, ["first", "backup"]), (403, ["first", "backup"]),  # a refused key is not tried again
    (429, ["first", "first", "backup"]), (500, ["first", "first", "backup"]),
])
def test_the_backup_key_answers_when_the_first_key_fails(monkeypatch, caplog, status, tries):
    form = {"want": "return", "day": None, "day_of_month": None, "slot": None, "language": "en"}
    used = []

    def reply(request):
        used.append(request.headers["x-goog-api-key"])
        if used[-1] == "first":
            return httpx.Response(status)
        return httpx.Response(200, json={
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(form)}]}]})

    client = httpx.Client(transport=httpx.MockTransport(reply))
    monkeypatch.setattr(understand, "_ai_client", lambda: client)
    monkeypatch.setenv("GEMINI_API_KEY", "first")
    monkeypatch.setenv("GEMINI_API_KEY_BACKUP", "backup")
    reading = understand.read("my cousin got me one already", asked="which day")
    assert (reading.want, reading.read_by, used) == ("return", "ai", tries)
    assert "first" not in caplog.text and "backup" not in caplog.text  # keys are never logged


def test_word_rules_know_hindi_days_spelt_with_a_w():
    for word, day in (("somwar", "monday"), ("mangalwar", "tuesday"), ("budhwar", "wednesday"),
                      ("guruwar", "thursday"), ("shukrawar", "friday"), ("shaniwar", "saturday")):
        assert understand.by_rules(f"{word} ko shaam mein bhej dena").day == day


def test_a_slow_ai_does_not_get_extra_time_for_the_backup_key(monkeypatch):
    clock = [0.0]

    def reply(request):
        clock[0] += understand.AI_SECONDS + 1
        raise httpx.ReadTimeout("slow")

    client = httpx.Client(transport=httpx.MockTransport(reply))
    monkeypatch.setattr(understand, "_ai_client", lambda: client)
    monkeypatch.setattr(understand.time, "monotonic", lambda: clock[0])
    monkeypatch.setenv("GEMINI_API_KEY", "first")
    monkeypatch.setenv("GEMINI_API_KEY_BACKUP", "backup")
    assert understand.read("please bring it tomorrow evening", asked="which day").read_by == "rules"
    assert clock[0] == understand.AI_SECONDS + 1  # only one try


def test_the_free_limit_running_out_falls_back_to_the_rules(courier, monkeypatch):
    fake_ai(monkeypatch, {}, status=429)
    _, chat = chat_with(courier)
    assert "Wednesday 23 Dec in the evening" in talk(chat, "tomorrow evening please")


def test_the_finder_opens_each_failed_delivery_once_even_when_chats_are_busy(courier, monkeypatch):
    courier.add()
    ndr = writes.client_for(0).find_ndr("A1")
    client = writes.client_for(0)
    many = [{**ndr, "ndr_id": f"N{n}", "awb": f"A{n}"} for n in range(120)]
    monkeypatch.setattr(client, "list_ndrs", lambda: iter(many))
    monkeypatch.setattr(client, "is_busy", lambda: True)
    monkeypatch.setattr(worker, "PAGE_GAP_SECONDS", 0)
    worker._stop.clear()
    worker.find_new(), worker.find_new()
    assert db.row("SELECT count(*) AS n FROM conversations")["n"] == 120


# --- Settings per brand -----------------------------------------------------------------------


def brand_allows(tone="plain", actions=("address", "prepaid", "rto"), languages=("en", "hi", "hinglish", "ta"),
                 tenant=0):
    db.run("INSERT INTO brand_settings VALUES (%s, 'Plum', %s, %s, %s)",
           tenant, tone, list(actions), list(languages))


@pytest.mark.parametrize("reason, kind, line", [
    ("CUSTOMER_REFUSED", "rto", "return it"), ("COD_NOT_READY", "prepaid", "pay online"),
    ("ADDRESS_ISSUE", "address", "Flat 302, Sector 21, near City Mall, pincode 560038"),
])
def test_an_action_the_brand_switched_off_goes_to_the_desk(courier, reason, kind, line):
    brand_allows(actions={"address", "prepaid", "rto"} - {kind})
    parcel, chat = chat_with(courier, reason)
    assert "Our team" in talk(chat, line)
    talk(chat, "yes")
    assert parcel["timeline"] == [] and state(chat)["status"] in ("ops", "talking")


def test_an_action_switched_off_after_we_asked_is_not_written(courier):
    parcel, chat = chat_with(courier, "CUSTOMER_REFUSED")
    talk(chat, "return it")
    brand_allows(actions=["address"])
    assert "Our team" in talk(chat, "yes")
    assert parcel["timeline"] == []


def test_cash_only_brand_does_not_mention_online_payment(courier):
    brand_allows(actions=["address", "rto"])
    parcel, chat = chat_with(courier, "COD_NOT_READY")
    first = db.row("SELECT text FROM messages WHERE conversation_id = %s", chat)["text"]
    assert "online" not in first
    talk(chat, "yes", "tomorrow evening", "yes")
    assert parcel["next_attempt"]["slot"] == "evening"


def test_a_language_the_brand_does_not_support_gets_its_first_one(courier):
    brand_allows(languages=["hinglish", "en"])
    _, chat = chat_with(courier, language="ta")
    assert "Namaste" in db.row("SELECT text FROM messages WHERE conversation_id = %s", chat)["text"]
    assert "deliver karein" in talk(chat, "நாளை மாலை")


def test_unknown_language_opens_only_in_the_brands_languages(courier):
    brand_allows(languages=["ta"])
    _, chat = chat_with(courier, language=None)
    text = db.row("SELECT text FROM messages WHERE conversation_id = %s", chat)["text"]
    assert "வணக்கம்" in text and "Hello" not in text


def test_warm_tone_thanks_the_customer(courier):
    brand_allows(tone="warm")
    _, chat = chat_with(courier)
    assert "Thank you for shopping with Plum" in talk(chat, "tomorrow evening", "yes")


def test_our_brand_settings_never_touch_another_account(courier):
    brand_allows(actions=[], languages=["ta"])
    assert agent.rules_for(5, "Plum") == agent.ANY_BRAND
