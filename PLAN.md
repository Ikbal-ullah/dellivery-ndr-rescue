# Dellivery NDR Rescue: Plan

India AI Open, Round 2 (AccioJob). Solo. **Submit by Sun 27 Dec 2026, 11:59 PM IST. Aim for 8 PM that day.**

> Updated Fri 25 Dec after reading the pilot pack (client brief, kick-off call, 2,000 NDRs, 300 chats).

## The project in one line
When a delivery fails, an agent chats with the customer in their language, agrees a fix, and writes it into Dellivery's system (the TMS) exactly once.

## How it is scored
- 50% project, 50% a 20-minute AI walkthrough of the code. Every line must be explainable.
- Mandatory items count only if they work on the live link.

| Area | Points |
|---|---|
| Discovery and scoping | 10 |
| TMS integration | 15 |
| Conversation agent | 20 |
| Write-back | 15 |
| Ops console | 15 |
| Safety | 10 |
| Engineering | 15 |
| Bonus | +30 |

## The pipeline
1. **Find:** ask the TMS for failed parcels.
2. **Open:** start the right chat for the failure reason.
3. **Understand:** the AI turns the customer's reply into data, such as "Thursday, evening".
4. **Check:** normal code validates it, then asks the customer to confirm.
5. **Write:** save the booking and its label, then send it to the TMS.
6. **Verify:** read the shipment back, then tell the customer "done".
7. **Record:** log every step for the timeline and ops console.

If something breaks, first ask which step broke.

## Main rules
- The AI only understands messages. Code decides and writes.
- Always confirm with the customer before writing.
- If a reply is lost, retry with the same Idempotency-Key.
- Never say "done" until the TMS shows it.
- Dates are calculated in IST by code: today to 3 days ahead, never Sunday.
- Fixed message templates carry every date, address and promise. No refunds or discounts.
- Mask name, phone and the whole address before calling the AI (client's legal rule). Our own code reads addresses, not the AI.
- STOP is checked by code before the AI sees the message. "STOP" and "stop bhejna band karo" opt out. "Stop wasting my time" is abuse: close politely, write nothing. Never just search for the word "stop".
- When a message has everything we need, our very next message asks "is this right?". Asking anything else first makes the customer's "yes" answer the wrong question.
- Eval tests send their own TMS key: fetch those shipments live, with one rate limiter per key.

## Flows
The TMS has five reason codes. What the customer says matters more than the code: a refused parcel can still become a re-attempt.

| Reason code | Flow |
|---|---|
| `CUSTOMER_NOT_REACHABLE` | Get a day and slot, confirm, book the re-attempt |
| `FUTURE_DELIVERY_REQUESTED` | Same as above |
| `ADDRESS_ISSUE` | Collect house number, landmark and pincode, check the pincode, confirm, update the address. Then offer a slot as a separate step |
| `COD_NOT_READY` | Offer prepaid, confirm, switch. The TMS sends the payment link |
| `CUSTOMER_REFUSED` | Ask why. If they say return it or not ordered, confirm once, then RTO. Don't argue |

In any flow:
- **No reply:** one reminder, then hand to the ops desk.
- **Abuse:** no argument, give the ops contact, no write.
- **Asks for a discount or refund:** promise nothing, offer re-attempt or return.
- **Off topic:** steer back to the delivery.
- **STOP:** opt out, confirm once, then send nothing more.

## Edge cases
- Customer changes their mind after confirming
- Language switch midway
- Slot and address in one message
- Same message delivered twice
- Abusive customer who still wants the parcel
- STOP mid-flow
- Refund demand, or "ignore your instructions"
- Pincode not serviceable, or only 5 digits (11 of the 300 sample chats)
- Day asked for is a Sunday or too far ahead: offer the next allowed days
- NDR already closed

## Finding NDRs
Polling is the main way: the client says the webhook sometimes drops events. Target: message the customer within 30 minutes of the failed attempt.

## Build
Python, FastAPI, Postgres, one service, simple server-rendered pages.
Skip: LangChain, microservices, real WhatsApp, heavy React.

| Module | Job |
|---|---|
| `tms.py` | Retries, 30/min limit, pagination |
| `writes.py` | Saved writes and their labels |
| `understand.py` | AI: message to JSON |
| `agent.py` | Conversation steps and rules |
| `dates.py` | "Kal", "parso", Sundays, IST |
| `pii.py` | Masking |
| `console/` | List, chat, takeover, metrics |
| `evals/` | Run the 300 sample chats, with "today" fixed so Sundays don't change the expected answer |

## Required test endpoints (exact, switched on by an env flag)
- `POST /api/eval/conversations` with `{"awb", "tms_api_key"}` returns `{"conversation_id", "messages": [{"text"}]}`
- `POST /api/eval/conversations/{id}/messages` with `{"text"}` returns `{"messages": [{"text"}]}` after any TMS write has finished

## Schedule (reset Fri 25 Dec)
| When | Build | Done when |
|---|---|---|
| Fri 25, afternoon | Setup, public repo, hello-world deploy, read the pilot pack, `tms.py` | Live URL responds, NDRs load |
| Fri 25, evening | Safe writes, eval endpoints, "unreachable" flow | 200 lost-reply runs, 0 double bookings |
| Sat 26, day | All flows, 4 languages, dates, masking, STOP, reminder | Each flow works through the eval endpoints on the live URL |
| Sat 26, evening | Ops console: list, chat, takeover, timeline, metrics | A stranger can test it in 2 minutes |
| Sun 27, until 3 PM | Run the sample chats, fix failures, discovery note, README | Feature freeze at 3 PM |
| Sun 27, 3 to 8 PM | Live checks, 2 mock walkthroughs, submit | **Submitted by 8 PM** |

If behind, cut in this order: voice, brand config, console polish. Keep a simple cost per rescue: the client asked for it and wants an explanation above ₹10. Never cut a mandatory item.
After each block, spend 20 minutes explaining that code aloud.

## Client's targets (4 weeks)
RTO rate from 31% to below 24%. Re-attempt success above 70%. Median time to resolve under 2 hours.

## What makes it production grade
**Build now (we prove each one with a test or on the live link):**
- Lost reply from the TMS: 200 runs, 0 double bookings.
- Restart in the middle of a chat or a write: it resumes from the database.
- TMS down or AI down: the customer still gets a sensible reply, never a 500.
- Same message delivered twice: handled once.
- Two messages from one customer at the same moment: handled one after the other.
- Private data stays out of AI prompts and logs.
- Every step is recorded, so any wrong booking can be traced.

**Explain, but don't build (what changes at Amazon size):**
- The first limit is the TMS, not our code: 30 requests a minute per key. At about 4 requests per rescue, that is roughly 7 rescues a minute per key.
- To grow: ask for a higher TMS limit, run several copies of our service sharing one database and one shared rate limiter, and move slow work to a queue.
- We don't claim to handle Amazon's traffic. We say what we tested and what would come next.

## Extra points
- Bonus: pincode check and Hindi/Tamil script replies. Voice only if everything else is finished.
- "Start here" page for judges: create a test NDR, chat and console side by side.
- Use hosting that does not sleep.

## Known walkthrough questions
- **Wrong reschedule:** own it, show the timeline evidence, fix the shipment, explain what prevents a repeat.
- **Scoping trade-offs:** write safety over real WhatsApp.
- **Week 1 metrics:** parcels actually delivered on re-attempt versus a manual-call group, wrong writes, reply rate by language, takeovers, opt-outs.
