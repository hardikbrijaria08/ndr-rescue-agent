# Architecture

## Data and control flow

```text
TMS sandbox ── paginated open NDR feed ──► poller
                                            │
                                            ▼
 Customer browser ◄──► FastAPI ◄──────► SQLite case store
                          │                  │
                          ▼                  │ confirmed action
                   Dialogue policy           ▼
                   ├─ rules/validation   durable write queue
                   ├─ controlled replies      │
                   └─ local Qwen fallback     ▼
                                         paced TMS client
                                              │
 Ops browser ◄── cases, history, review ──────┘
             ◄── read-only shipment timeline
```

The local browser chat is the channel adapter for the pilot. It does not send WhatsApp messages or provide external contact receipts. Customer and operator views share the same persisted case state. Polling, reminders and writes run in background threads in one server process.

## Conversation policy

Each case moves through open/active, collecting details, awaiting confirmation, sending, completed, closed, human review or blocked states. The proposal stores the exact action and its parameters. A changed date, slot or address invalidates prior approval. Confirmation must match the current proposal. A language change or vague acknowledgment is not consent.

The rules handle date/slot extraction, field collection, explicit replies, opt-outs and business constraints. Qwen3:4B runs on the local Ollama loopback endpoint and is called for less familiar intents. It returns one allowed label, not a generated API request or free-form customer promise. Numbers in its customer input are masked. If inference fails, the case goes to human review. The application renders replies using controlled multilingual templates.

Human takeover pauses automation. Resuming after a reviewed date/address question re-asks the relevant question using current options; a prior approval is never reinstated. After 30 idle minutes the agent issues one reminder; after another 30 idle minutes it escalates to the desk. These are local timers, not proof of delivered messages.

## TMS contract

| Operation | Endpoint | Payload |
| --- | --- | --- |
| Read NDR feed | GET /v1/ndr | status=open, page, per_page=50 |
| Inspect shipment | GET /v1/shipments/{awb} | — |
| Reattempt | POST /v1/shipments/{awb}/reattempt | date, slot, note |
| Address correction | POST /v1/shipments/{awb}/address | line1, landmark, city, pincode |
| Prepaid request | POST /v1/shipments/{awb}/payment-mode | mode=prepaid |
| Return | POST /v1/shipments/{awb}/rto | reason |
| Opt-out | POST /v1/shipments/{awb}/opt-out | empty object |
| PIN check | GET /v1/pincodes/{pincode} | — |
| Create test event | POST /v1/sandbox/ndr | reason_code, language, customer_name |

All outbound POST requests carry an idempotency key. Local state and the queued action commit together. Event IDs and message nonces are deduplicated. A single shared client spaces requests by at least 2.15 seconds and retries transport errors, 429 and 5xx with backoff (including numeric Retry-After). A complete feed pass is followed by a 60-second pause. The cursor is persisted.

Unknown or interrupted shipment writes are quarantined for operator review, rather than automatically booking again after restart. Opt-out is prioritized and retried using its existing key. A STOP suppresses locally before remote acknowledgment, cancels queued non-opt-out jobs for the same normalized phone, and prevents subsequent chat replies. It cannot recall a request already transmitted to the TMS.

The timeline button performs a read through the same paced client. It displays sanitized status/event codes and checks for expected event types associated with accepted local jobs. Event-type matches are evidence, not a unique correlation ID or proof of parcel delivery.

## Persistence and access

SQLite stores cases, conversation state, messages, seen nonces, jobs, audit events, feed cursors and suppression identities. Separate sandbox keys select separate local databases. Demo and sandbox data are separate. The service listens on 127.0.0.1, has a private operator token and per-case customer tokens that change on restart. The local database contains sensitive data in plaintext; do not share it or expose the service on a public network.
