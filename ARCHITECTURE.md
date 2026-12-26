# Architecture

One Python service and one Postgres database. The AI only reads messages. Plain code decides what to do and writes to the courier's system (the TMS).

## Diagram
```mermaid
flowchart LR
    C[Customer chat page] --> M[main.py and console<br/>web app]
    J[Eval endpoints] --> M
    O[NDR desk console] --> M
    M --> A[agent.py<br/>conversation rules]
    W[worker.py<br/>background work] --> A
    A --> U[understand.py<br/>message to form]
    U --> P[pii.py<br/>hide personal details]
    P --> G[Gemini]
    U -. AI slow or down .-> R[simple word rules]
    A --> S[writes.py<br/>save, send, read back]
    S --> T[tms.py<br/>retries and rate limit]
    W --> T
    T --> X[(Dellivery TMS)]
    A --> D[(Postgres)]
    S --> D
    W --> D
```

## One message, step by step
```mermaid
sequenceDiagram
    participant C as Customer
    participant A as Agent
    participant AI as Gemini
    participant DB as Postgres
    participant T as TMS
    C->>A: "monday evening"
    A->>DB: save the message
    A->>AI: masked text only
    AI-->>A: form: reattempt, monday, evening
    A->>A: code checks the date
    A-->>C: "Monday 28 Dec in the evening? Reply YES"
    C->>A: "yes"
    A->>DB: save the write and its Idempotency-Key
    A->>T: send the booking with that key
    T--xA: reply lost
    A->>T: send again, same key
    T-->>A: OK
    A->>T: read the shipment back
    T-->>A: shows Monday evening
    A-->>C: "Done"
```

## Data model
| Table | Holds | Why it matters |
|---|---|---|
| `tenants` | One row per TMS key. Our own row has no key: that stays in the environment | Data and rate limits of two keys never mix |
| `conversations` | Status, language, what we asked the customer to confirm, outcome, human takeover, AI cost | After a restart the chat continues from here |
| `messages` | Every message, with `handled` | The same `client_id` twice is one message. Unhandled ones are answered after a crash |
| `writes` | Kind, body, `idempotency_key`, status | Saved **before** sending. Status is pending, done, rejected, unconfirmed or replaced |
| `events` | One line per step | The timeline: any wrong booking can be traced |
| `brand_settings` | Tone, allowed actions and languages for each brand | No row means everything is allowed. Checked again just before a write |

A conversation has many messages, writes and events. One failed delivery gets at most one live conversation, enforced by a unique index.

## How each promise is kept
**Never book twice.**
- The key is saved before the write is sent, so a retry or a restart uses the same key.
- The same decision again, such as a second "yes", reuses the saved write.
- A new decision gets a new key, and older unsent ones are marked replaced.
- One lock per parcel in Postgres: two messages at the same moment are handled one after the other.

**Never say "done" too early.** We read the shipment back and compare it with what we asked for. If it does not match, a person looks at it.

**Never lose a chat.** The background worker answers messages and finishes writes that a crash left behind.

**Privacy.** Name, phone, address and pincode are masked before the AI call. Our own code reads addresses. While we wait for a house number or landmark, the message does not go to the AI at all. Logs contain only the kind of error, never message text.

**STOP.** Code checks for it before the AI runs. It covers the customer's phone number, for every chat we start.

**No promises.** Every sentence is a fixed template. The AI cannot write to the customer.

## When something breaks
| What breaks | What the customer sees |
|---|---|
| TMS gives an error or is slow | We retry with growing waits. If it stays down, we say it is delayed and finish later with the same key |
| TMS says no, or does not show the change | A person takes over |
| AI is over its limit or gives an error | A second model, then a backup key if one is set, then the word rules. All tries share one 8-second limit |
| AI answer is too slow or not a valid form | The word rules |
| Database is down | The caller gets a 503 with "please try again" |
| Our app restarts | The chat continues from the database |

## Trade-offs
| We chose | Instead of | Because | The cost |
|---|---|---|---|
| AI fills a form, code decides | An AI agent that calls the TMS itself | A wrong write costs money, and rules can be tested | Less flexible replies |
| Fixed templates | Text written by the AI | No false promise about money or dates | Sounds less natural, and four languages to maintain |
| Polling | The webhook | The TMS team said the webhook drops events | First contact takes minutes, not seconds |
| Postgres for everything | A queue or Redis | One thing to run, and saved work survives a crash | Less room to grow |
| Rate limiter in memory | A shared limiter | Simple and correct for one copy | Only one copy of the app can run |
| A small, fast AI model | A larger one | Quick and cheap, and code checks its answer | It can misread, so the customer confirms every change except STOP |
| Safe writes first | Real WhatsApp | A double booking is penalised | The chat page stands in for it |

## Growing
The first limit is the TMS, not our code: 30 requests a minute per key, and about 4 per rescue, so roughly 7 rescues a minute. The next steps would be a higher TMS limit, then a shared rate limiter so several copies can run, then a queue for slow work. We have not tested large traffic.
