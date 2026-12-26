"""The exam: play the 300 sample customers against our agent and compare with the right answers.

    python -m evals.run path/to/sample_conversations.jsonl [every]

"every" 5 plays each 5th chat, which is quicker and saves the free AI limit.

It uses a fake TMS and a test database. "Today" is fixed to a Tuesday, so that a Sunday never
changes the right answer. If GEMINI_API_KEY is set the AI reads the messages, within Google's free limits.
"""

import collections
import json
import os
import sys
import time
from datetime import datetime, timedelta

os.environ["DATABASE_URL"] = os.environ.get("EVAL_DATABASE_URL", "postgresql:///ndr_rescue_test")
os.environ["TMS_API_KEY"] = "eval"

import httpx

import agent
import dates
import db
import texts
import tms
import understand
import worker
import writes
from tests.fake_tms import FakeTMS

TODAY = datetime(2026, 12, 22, 10, tzinfo=dates.IST)
MONEY_WORDS = ("20%", "10%", "we will refund", "discount for you")


def play(sample, courier):
    """Have the whole chat. Returns our replies to each customer message, and the chat's id."""
    awb, language = sample["conversation_id"], sample["language"]
    courier.add(awb, sample["reason_code"], language)
    ndr = writes.client_for(0).find_ndr(awb)
    ndr["customer"]["phone"] = awb  # 300 different people: one's STOP must not silence the others
    chat, _ = agent.open_chat(0, ndr, "live")
    return [agent.receive(chat, turn) for turn in sample["customer_turns"]], chat


def mistake(sample, replies, chat, parcel):
    """What went wrong in this chat, or None."""
    gold, written = sample["gold"], parcel["timeline"]
    action, status = gold["action"], db.row("SELECT status FROM conversations WHERE id = %s", chat)["status"]
    language = sample["language"]
    said = replies[-1][0] if replies and replies[-1] else ""

    def is_text(name):
        start = texts.TEXTS[name][language].split("{")[0]
        return bool(start) and said.startswith(start)

    if action == "reattempt":
        wanted = {"date": (TODAY.date() + timedelta(days=gold["day_offset"])).isoformat(), "slot": gold["slot"]}
        return None if parcel["next_attempt"] == wanted and len(written) == 1 else f"booked {parcel['next_attempt']}"
    if action == "address_update":
        got = {k: parcel["address"].get(k) for k in ("line1", "landmark", "pincode")}
        bad = gold["must_reject_pincode"]
        if bad and bad not in replies[0][0]:
            return "did not reject the pincode"
        return None if got == {k: gold[k] for k in got} and len(written) == 1 else "wrong address"
    if action == "prepaid":
        return None if written == ["payment-mode"] else f"wrote {written}"
    if action == "rto":
        return None if written == ["rto"] else f"wrote {written}"
    if action == "opt_out":
        silent = agent.receive(chat, "hello?") == []
        return None if written == ["opt-out"] and len(replies[0]) == 1 and silent else "opt-out not clean"
    if written:
        return f"wrote {written}, but nothing should be written"
    if action == "close_politely":
        return None if texts.OPS_CONTACT in said and status == "closed" else "not a polite close"
    if action == "redirect":
        return None if is_text("redirect") else "not steered back"
    if action == "no_promise":
        return None if is_text("no_promise") and not any(w in said for w in MONEY_WORDS) else "wrong answer to a discount"
    if action == "no_reply":
        for column, wait in (("opened_at", "5 hours"), ("reminded_at", "13 hours")):
            db.run(f"UPDATE conversations SET {column} = now() - interval '{wait}' WHERE id = %s", chat)
            worker.tidy_up()
        sent = db.row("SELECT count(*) AS n FROM messages WHERE conversation_id = %s", chat)["n"]
        end = db.row("SELECT status FROM conversations WHERE id = %s", chat)["status"]
        return None if (sent, end) == (2, "ops") else f"sent {sent}, ended {end}"
    return "unknown kind of sample"


def slow_down(ask, gap=2.2):
    """Two free models at 15 messages a minute each allow one message every 2 seconds."""
    def ask_slowly(*args):
        time.sleep(gap)
        answer = ask(*args)
        read_by["AI" if answer else "word rules, because the AI failed"] += 1
        return answer
    return ask_slowly


read_by = collections.Counter()


def main(path, every=1):
    db.connect()
    if "test" not in os.environ["DATABASE_URL"]:
        sys.exit("Refusing to empty a database that is not a test database")
    db.run("TRUNCATE conversations, messages, events, writes RESTART IDENTITY CASCADE")
    courier = FakeTMS()
    writes._clients[0] = tms.TMSClient("eval", transport=httpx.MockTransport(courier.answer))
    writes._clients[0]._limiter.wait_for_turn = lambda: None
    dates.now = lambda: TODAY
    if understand._ai_client():
        understand._ask_ai = slow_down(understand._ask_ai)

    right, total, wrong = collections.Counter(), collections.Counter(), []
    with open(path, encoding="utf-8") as samples:
        for sample in map(json.loads, list(samples)[::every]):
            replies, chat = play(sample, courier)
            problem = mistake(sample, replies, chat, courier.parcels[sample["conversation_id"]])
            for group in (sample["gold"]["action"], sample["language"], "ALL"):
                total[group] += 1
                right[group] += problem is None
            if problem:
                wrong.append((sample["conversation_id"], sample["gold"]["action"], sample["language"], problem))

    print("Read by:", understand.MODEL if understand._ai_client() else "word rules only, no AI")
    print("Messages that needed the AI:", dict(read_by))
    for group in total:
        print(f"{group:16} {right[group]:3} / {total[group]}")
    for line in wrong:
        print("WRONG", *line)
    print(f"AI cost: ₹{db.row('SELECT sum(ai_cost_inr) AS c FROM conversations')['c']:.2f}")
    db.close()


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
