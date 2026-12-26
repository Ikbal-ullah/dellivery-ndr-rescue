# Discovery: Dellivery NDR rescue pilot

Sources: the client brief, the kick-off call, 2,000 failed deliveries, 300 sample chats and our own tests of the TMS sandbox.

## The problem
About 18% of cash-on-delivery parcels fail on the first attempt. Each becomes an NDR (non-delivery report). If nobody fixes it in time, the parcel goes back to the seller (an RTO), which costs the brand ₹150 to ₹200.

**Today:** a 40-person desk in Gurugram calls customers from a spreadsheet. They reach about 35%, usually after the courier has already marked the parcel for return. The main problem is lateness, not effort.

## Users
| Who | What they need |
|---|---|
| Customer | A quick chat in their own language, and no repeat messages |
| NDR desk (Fatima's team) | Every chat on one screen, and a way to take over |
| Head of operations (Ritu) | How many parcels were rescued, and the cost of each |
| TMS team (Karan) | A client that respects 30 requests a minute and never double-books |
| Brands and couriers | No promises about money, and no wrong trips |

## What the data told us
| Reason | Share of 2,000 | What we do |
|---|---|---|
| Customer not reachable | 38% | Agree a new day and slot |
| Address issue | 23% | Collect house number, landmark and pincode, and check the pincode |
| Future delivery requested | 14% | Agree a new day and slot |
| Customer refused | 13% | Ask why. Offer another attempt, or confirm the return |
| Cash not ready | 12% | Offer online payment. The TMS sends the link |

- The preferred language is often missing. We open in several languages and then follow the customer. We never guess from a name or city.
- What the customer says matters more than the code: a refused parcel can still be delivered.

## Success metrics
| Metric | Today | Target in 4 weeks |
|---|---|---|
| RTO rate on pilot brands | 31% | Below 24% |
| Re-attempt success | Not given | Above 70% |
| Median time to resolve | Not given | Under 2 hours |
| Customers contacted within 30 minutes | Not given | All |
| Double bookings | Has happened | 0 |
| AI cost per rescue | None | Below ₹10 |

The console shows contacted, resolved, rescued %, time to resolve and AI cost. RTO rate and re-attempt success need the courier's final delivery result, so they must be measured during the pilot. We would compare against a group handled by manual calls.

## In scope
- Finding failed deliveries by polling, because the webhook sometimes drops events.
- Chats in English, Hindi, Hinglish and Tamil for all five reasons.
- Writing the outcome to the TMS once, then reading it back before telling the customer.
- One reminder, then the desk. STOP is always obeyed. Abuse is closed politely.
- An ops console with filters, the full timeline, human takeover and metrics.

## Out of scope, and why
- **Real WhatsApp or SMS:** needs business approval, and proves less than safe writes do. The chat page stands in for it.
- **Voice calls:** chat comes first in the brief.
- **Webhook receiver:** polling already covers it. It would only make first contact faster.
- **Settings per brand:** useful, but not needed to prove the rescue.
- **Predicting which parcels will fail:** a different project.

## Risks
| Risk | What we do |
|---|---|
| The TMS saves a booking but its reply is lost | Save the write and its key first, then retry with the same key. 200 simulated runs gave 200 single bookings |
| A new date sent with an old key: the TMS answers OK but keeps the old date | A new decision gets a new key, and we read the shipment back |
| The AI misreads a message | It only fills in a fixed form. Code checks it, and the customer must say yes |
| The AI is slow or down | A second model, then simple word rules. The chat goes on |
| Personal data reaches the AI company | Name, phone, address and pincode are masked first. The pilot runs on a free AI tier, where the provider may use what we send, so real customers need the paid tier |
| Someone is promised money | Every reply is a fixed template. None offers a refund or discount |
| A customer who said STOP is messaged about another parcel | STOP covers the phone number: their other chats go silent, and new parcels are never announced |
| Volume | 30 TMS requests a minute allows roughly 7 rescues a minute per key. Ask for a higher limit before growing |

## Questions for the client
1. Until when can a customer change a confirmed slot, and does a late change cost anything?
2. Is the 31% RTO rate measured on all cash-on-delivery parcels, or only on failed ones?
3. During which hours may we message customers?
4. How quickly must the desk pick up a chat handed to them?
