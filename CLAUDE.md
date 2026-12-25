# Dellivery NDR Rescue

## What this is
Solo entry for India AI Open, Round 2 (Forward Deployed Engineer track).
**Deadline: Sun 27 Dec 2026, 11:59 PM IST. Target: submitted by 8 PM that day.**

When a cash-on-delivery parcel fails to deliver, it sits in the courier's system (the TMS) as an NDR. If nobody fixes it, it goes back to the seller (an RTO), costing the brand ₹150 to ₹200. Today staff phone customers by hand.

We are building an agent that chats with the customer in their language, agrees a fix, and writes it into the TMS exactly once.

Schedule and flows: @PLAN.md

## How it is judged
- 50% project, 50% a 20-minute AI walkthrough of the code. The author must be able to explain every line, so **small and clear beats clever and large**.
- Mandatory items count only if they work on the live link.
- Hidden tests play customers in English, Hindi, Hinglish and Tamil through the eval endpoints, then check the TMS. That TMS sometimes loses the reply to a write that succeeded.
- The GitHub repo is public.

## Mandatory requirements
- **M1** `docs/discovery.md`, max 2 pages: users, today's process, success metrics (RTO rate, re-attempt success), scope and non-scope, risks.
- **M2** TMS client: retries with backoff, rate limiting, pagination, idempotent writes.
- **M3** Agent: right conversation per failure reason, customer's language, structured outcome (new slot, corrected address with pincode check, landmark, switch to prepaid), confirms it back, one reminder if no reply, closes politely on refusal or abuse.
- **M4** Outcomes written to the TMS (re-attempt, address, RTO) and a per-shipment timeline of every event.
- **M5** Ops console: live list with filters, conversation view, human takeover, metrics (contacted, resolved, rescued %, time to resolve).
- **M6** PII masked in LLM prompts and logs. Never promises refunds or discounts. STOP opts the customer out.

After these work: eval harness on the 300 sample chats, ₹ cost per rescue, per-brand config, and the bonus (pincode serviceability, Hindi/Tamil script replies, voice last).

## Pipeline
Find NDR → open chat → AI reads the reply → code checks it → customer confirms → write to TMS → read back → tell the customer → log every step.

## Rules that must never break
1. The AI only turns messages into data. Code decides and writes. The AI never calls the TMS.
2. Get a clear yes from the customer before any reschedule, address, prepaid or RTO write. STOP needs no confirmation.
3. Save the intended write and its Idempotency-Key in the database **before** sending it. Retry with the same key and same body.
4. A new decision by the customer gets a new key.
5. Read the shipment back before telling the customer it is done.
6. Code calculates dates, in IST: today to 3 days ahead, never Sunday.
7. Fixed templates carry every date, address and promise.
8. Code checks for STOP before the AI sees the message.
9. Mask name, phone, pincode and house number before any LLM call or log line.
10. If the AI is slow or down, the chat still works through a simple fallback. Never return a 500 to a customer.
11. After human takeover, the bot stays silent.
12. State lives in the database, so a restart resumes where it stopped.

## Eval endpoints: exact contract, enabled by an env flag
```
POST /api/eval/conversations
  {"awb", "tms_api_key"}  ->  {"conversation_id", "messages": [{"text"}]}

POST /api/eval/conversations/{id}/messages
  {"text"}  ->  {"messages": [{"text"}]}
```
- Reply only after any TMS write has finished.
- The AWB will not be in our database: fetch it from the TMS using the key sent.
- Keep one rate limiter per key. Never mix data between keys.

## TMS sandbox
Base URL: `https://d2fx6o52qv8n2b.cloudfront.net` (docs at `/`)
Auth: `Authorization: Bearer <key>`. Limit: 30 requests/min per key, 429 has `Retry-After`. Random 5xx.

| Call | Use |
|---|---|
| `GET /v1/ndr` | `status`, `page`, `per_page`, `awb`; ends when `next_page` is null |
| `GET /v1/shipments/{awb}` | Status and timeline |
| `POST /v1/shipments/{awb}/reattempt` | `date`, `slot` (morning, afternoon, evening), `note` |
| `POST /v1/shipments/{awb}/address` | `line1`, `landmark`, `city`, `pincode` |
| `POST /v1/shipments/{awb}/payment-mode` | `mode: "prepaid"` |
| `POST /v1/shipments/{awb}/rto` | `reason` |
| `POST /v1/shipments/{awb}/opt-out` | Empty body |
| `GET /v1/pincodes/{pincode}` | Serviceability |
| `POST /v1/webhooks` | `url`, receives `ndr.created` |
| `POST /v1/sandbox/ndr` | Make a test NDR: `reason_code`, `language`, `customer_name` |

Seen in real responses:
- 2,000 NDRs. `preferred_language` is often null: open bilingually, never guess from name or city.
- Timestamps are UTC.
- Re-sending a booking with the same key and body gave one timeline entry, not two.

Not verified, so test before relying on it: same key with a different body, different keys with the same date, whether day 3 is allowed, the Sunday error, other reason codes.

## Stack
Python, FastAPI, Postgres, server-rendered pages, one deployable service, pytest.
Do not add LangChain, microservices, queues, real WhatsApp or a heavy frontend.

Modules: `tms.py` (client), `writes.py` (saved writes), `understand.py` (AI to JSON), `agent.py` (conversation rules), `dates.py`, `pii.py`, `console/`, `evals/`.

## Working rules
- Build mandatory items first, in PLAN.md order. Deploy early and keep the live link working.
- One small piece at a time. Say what it does and which pipeline step it belongs to before writing it.
- Run it and show real output. Never claim something works without running it.
- Every bug fix gets a test. The most important test: a fake TMS that drops replies after writing, run 200 times, 0 double bookings.
- If the docs, pilot pack and this file disagree, stop and point it out.
- Ask before adding a dependency or a file not listed here.
- Commit after each working step with a plain message.

## Secrets
Keys live only in `.env`. Never print, log or commit them.
`.gitignore` must include `.env`, `CLAUDE.local.md` and `PROGRESS.md` **before the first commit**.
