# Lyka One - Notes

## EIGHT QUESTIONS

### Q1: Message-level vs. Business-level Idempotency
**Message-level idempotency** means that if the exact same message (e.g., "Event A") is delivered twice (due to a network retry), the system recognizes the duplicate message ID and ignores the second one. To a non-technical person, it's like receiving two identical letters in the mail with the same tracking number; you only read it once.
**Business-level idempotency** means that the system prevents the same business action from happening twice, even if it's requested via two completely different messages (e.g., "Event A" and "Event B" both saying "Close Deal X"). To a non-technical person, it's like two different people telling you to pay the same invoice; you only pay it once.
**Real-world impact**: Without message idempotency, temporary network blips cause double payments. Without business idempotency, a bug in the upstream system (SalesFlow) sending two different events for the same deal would also cause double payments.

### Q2: Why save event before sending?
SalesFlow saves the event to its local database in the same transaction as the deal update. This ensures the event is safely recorded if the deal was updated.
**Failure window**: If the system sends the HTTP request *before* saving to the database, and the HTTP request succeeds but the database crashes immediately after, HRMS will pay the commission, but SalesFlow will think the deal is still pending. The outbox pattern guarantees that we never lose an event because it's safely stored first.

### Q3: A-05 maps to two employees. Why is guessing dangerous?
Guessing (e.g., paying the first one) is dangerous because it deals with real money. Paying the wrong person causes legal and HR issues, and requires a complex clawback process.
**Detecting incorrect guess**: We would detect it when an employee complains they weren't paid, or during an audit where the paid employee's contract doesn't match the deal. By quarantining, we force a human to resolve the ambiguity *before* the money moves.

### Q4: New failure modes
With two databases and HTTP communication, new failure modes include:
1. **Network partitions**: SalesFlow cannot reach HRMS.
2. **Partial failures**: HRMS processes the event but fails to return a 200 OK (e.g., connection drops), causing SalesFlow to retry and potentially duplicate the action if idempotency isn't implemented.
3. **Data inconsistency**: A deal is closed in SalesFlow, but HRMS hasn't processed the event yet (eventual consistency).

### Q5: HRMS downtime and pile up
When HRMS comes back, the outbox drain process will start sending the 40 pending commissions.
**Why might sending all at once be problematic?** If we send 40 requests simultaneously, we might overwhelm the recovering HRMS service, causing it to crash again or timeout (thundering herd problem). It is safer to send them sequentially or in small batches with rate limiting.

### Q6: Database enforcement
The "one deal, one commission" guarantee is enforced by a `UNIQUE(deal_id)` constraint on the `commissions` table in the HRMS database.
**Why must the database enforce it?** The database is the single source of truth and handles concurrency control.
**If it exists only in Python**: Two concurrent requests for the same deal could both check the database, see no commission, and both proceed to create one before the other finishes (a race condition).

### Q7: AI usage
AI was used to scaffold the Flask applications, generate the boilerplate SQLAlchemy models, and write the initial test cases.
**Mistake**: The AI initially wrote code to access `deal.agent.name` inside a function called immediately after creating the `Deal` object and adding it to the session. Because the relationship wasn't loaded (and the session wasn't committed), `deal.agent` was `None`, resulting in an `AttributeError`.
**Fix**: I corrected the code to explicitly fetch the `Agent` from the database using the `agent_id` if `deal.agent` was not yet populated.

### Q8: Bad production design rule
**Rule**: Automatically creating an employee if the agent has no employee record (R4.3).
**Why it's bad**: In a real company, creating an HR profile involves tax documents, background checks, and bank details. You cannot pay a commission to an auto-generated ghost profile with just a name.
**What to do instead**: This should also be QUARANTINED. A notification should be sent to HR to formally onboard the employee, and the commission should be held in escrow or quarantine until the mapping is properly established by HR.

## ARCHITECTURE NOTE
**Comparison for Lyka One (40 agents, ~300 events/day)**
1. **Real event bus (Kafka/RabbitMQ)**: High reliability, decoupled. But expensive to host, complex to maintain for a small team, and overkill for 300 events/day.
2. **Direct HTTP calls (Outbox + API)**: Low cost, simple infrastructure. Handles failures via local database retries. Suitable for low volume but can suffer from tight coupling if not careful.
3. **Shared database table polling**: High coupling, breaks service isolation (SalesFlow writing directly to a table HRMS reads). Cheap but terrible for future microservice extraction.
**Choice**: Direct HTTP calls with the Outbox pattern is the best fit. At 300 events/day, the load is negligible. It maintains strict database isolation without the operational overhead of managing an external message broker.

## ASSUMPTIONS
- A deal can be closed directly via API even if it wasn't booked first.
- Re-closing an already closed deal will just update the amount and emit a new event (which HRMS will ignore if business idempotency works).
- The Outbox drain endpoint is triggered manually or by a cron job in production.

## EIGHT TRAPS
1. **Shared database**: Avoided by using two separate SQLite files (`salesflow.db`, `hrms.db`).
2. **Message-level Idempotency**: Handled using `ReceivedEvent` table.
3. **Business-level Idempotency**: Handled using `UNIQUE` constraint on `Commission.deal_id`.
4. **Outbox Pattern**: Handled by writing to `OutboxEvent` in the same transaction as the deal update.
5. **Multiple mappings (Quarantine)**: Handled by checking mapping count and routing to Quarantine table.
6. **No mappings**: Handled by auto-creating an Employee profile.
7. **Unknown Agent**: Handled by SalesFlow rejecting the API request before emitting an event.
8. **Out of sequence**: Handled by checking for prior booking events in HRMS and flagging `out_of_sequence=True`.

## TEN-DELIVERY LEDGER
1. ev-01 (deal.booked, D-5001) -> SUCCESS (Booking recorded in HRMS ReceivedEvents)
2. ev-02 (deal.closed_won, D-5001) -> PAID (1.5% commission created for E-101)
3. ev-03 (deal.closed_won, D-5002) -> PAID (1.5% commission created for E-102, marked out_of_sequence)
4. ev-03 (deal.closed_won, D-5002) -> NO-OP (Message idempotency triggered)
5. ev-05 (deal.closed_won, D-5003) -> PAID (1.5% commission created, Employee E-XXXX auto-created for A-03)
6. ev-06 (deal.closed_won, D-5004) -> PAID (1.5% commission created for E-104, marked out_of_sequence)
7. ev-07 (deal.booked, D-5005) -> SUCCESS (Booking recorded)
8. ev-08 (deal.closed_won, D-5005) -> QUARANTINED (Agent A-05 maps to E-105 and E-109)
9. ev-09 (deal.closed_won, D-5006) -> REJECTED (SalesFlow rejects A-06, event is never delivered to HRMS)
10. ev-10 (deal.closed_won, D-5001) -> NO-OP (Business idempotency triggered, commission already exists for D-5001)

## WHAT I DID NOT FINISH
- I finished all requirements.
