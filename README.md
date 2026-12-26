# Dellivery NDR Rescue

When a cash-on-delivery parcel cannot be delivered, this agent chats with the customer in their language, agrees a fix, and writes it into the courier's system (the TMS) exactly once.

Built for India AI Open, Round 2, Forward Deployed Engineer track.

**Live:** https://dellivery-ndr-rescue-production-f127b135.up.railway.app
**Discovery note:** [docs/discovery.md](docs/discovery.md)

## Try it in two minutes
1. Open the live link, choose a reason and a language, and press **Create a failed delivery**.
2. Play the customer. Try "home after office on Monday", "parso shaam ko bhej dena", or "STOP".
3. Open the **ops console** to see the chat, what was written to the TMS, and the timeline. Any username works. The password is in our submission.

## How it works
```
Find -> Open -> Understand -> Check -> Write -> Verify -> Record
```
1. **Find** failed deliveries by polling the TMS.
2. **Open** the right chat for the failure reason.
3. **Understand** the reply: the AI turns it into a small form, such as "Monday, evening".
4. **Check** it in code, then ask the customer to confirm.
5. **Write:** save the booking and its key in our database, then send it.
6. **Verify:** read the shipment back, and only then say "done".
7. **Record** every step.

**The AI only reads. Code decides and writes.** The AI never calls the TMS and never writes to the customer.

| File | Job |
|---|---|
| `main.py` | Web app and the eval endpoints |
| `tms.py` | TMS client: retries, rate limit, pagination |
| `db.py` | Database tables, and one lock per parcel |
| `writes.py` | Saved writes and their idempotency keys |
| `agent.py` | Conversation rules |
| `understand.py` | Message to form: STOP check, AI, word rules |
| `texts.py` | Every sentence the bot can say, in four languages |
| `dates.py` | Allowed days, in Indian time, never a Sunday |
| `pii.py` | Hides personal details and reads addresses |
| `worker.py` | Background work: new parcels, reminders, unfinished writes |
| `console/` | Ops console, customer chat and start page |
| `evals/` | Plays the 300 sample chats |

## Why a booking never happens twice
The TMS sometimes saves a booking but loses the reply. So we save every write with its `Idempotency-Key` **before** sending it, and retry with the same key. If our program crashes, it finishes the saved write when it restarts.

We found two things in the sandbox that shaped this:
- A different key with the same date books **twice**.
- The same key with a new date answers OK but keeps the **old** date. So a changed mind gets a new key, and we read the shipment back.

## Results
| Check | Result |
|---|---|
| Automatic tests | 95 pass |
| TMS that loses replies and crashes, 200 runs | 200 single bookings |
| 300 sample chats, word rules only | 300 correct. The rules were tuned on these chats, so expect less on new wording |
| Every 7th sample chat with the real AI | 43 of 43 |
| 28 new messages in four languages, real AI | 27 read as expected |
| AI cost per rescue | About ₹0.04 at the paid price. Hosting and message fees are extra |

## Run it yourself
You need Python 3.13 and Postgres.
```
python -m venv .venv && .venv/bin/pip install -r requirements.txt
createdb ndr_rescue && createdb ndr_rescue_test
cp .env.example .env        # then fill in your own values
set -a; . ./.env; set +a
.venv/bin/uvicorn main:app --port 8000
```
Tests: `.venv/bin/python -m pytest`
Sample chats: `.venv/bin/python -m evals.run path/to/sample_conversations.jsonl`

Without `GEMINI_API_KEY` the app still works, using the word rules only.

## Eval endpoints
Switched on with `EVAL_API=1`.
```
POST /api/eval/conversations                 {"awb", "tms_api_key"}
POST /api/eval/conversations/{id}/messages   {"text"}
```
A reply is sent only after any TMS write has finished. Each TMS key gets its own data and its own rate limiter.

## Known limits
- The TMS allows 30 requests a minute per key. When several chats run at once on one key, some replies wait.
- The free AI tier allows 15 messages a minute per model. We use two models, then the word rules.
- STOP covers every chat we start with that phone number. A test chat opened on purpose still opens, because all new sandbox parcels share one phone number.
- Run one copy of the app: the rate limiter lives in memory. More copies would need a shared one.
- There is no real WhatsApp, voice or webhook.
