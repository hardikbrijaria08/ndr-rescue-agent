# Architecture

## Data and control flow

```mermaid
flowchart TD
    C[Customer browser] --> G[Caddy HTTPS gateway]
    O[Operator browser] --> G
    E[Organizer evaluator] --> G
    G --> A[FastAPI]
    A <--> D[(Persistent SQLite store)]
    A --> P[Dialogue policy]
    P -->|Masked input| L[Private Ollama classifier]
    L -->|Intent label| P
    P -->|Confirmed structured action| Q[Durable write queue]
    Q <--> D
    Q --> T[Paced TMS client]
    N[Background NDR poller] --> T
    N --> D
    A -->|Read-only timeline| T
    T <--> S[Dellivery TMS sandbox]
```

The local browser chat is the channel adapter for the pilot. It does not send WhatsApp messages or provide external contact receipts. Customer and operator views share the same persisted case state. Polling, reminders and writes run in background threads in one server process.

## Conversation policy

Each case moves through open/active, collecting details, awaiting confirmation, sending, completed, closed, human review or blocked states. The proposal stores the exact action and its parameters. A changed date, slot or address invalidates prior approval. Confirmation must match the current proposal. A language change or vague acknowledgment is not consent.

The rules handle date/slot extraction, field collection, explicit replies, opt-outs and business constraints. Qwen3:4B runs on the same host through loopback in local mode or the private Ollama Compose service in deployed mode. It is called for less familiar intents. It returns one allowed label, not a generated API request or free-form customer promise. Known PII, address-like details, URLs and numbers in its customer input are masked. If inference fails, the case goes to human review. The application renders replies using controlled multilingual templates.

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

SQLite stores cases, conversation state, messages, seen nonces, jobs, audit events, feed cursors and suppression identities. Separate sandbox keys select separate local databases. Demo and sandbox data are separate. The local service listens on 127.0.0.1, with private operator and per-case customer tokens that change on restart. Deployed mode uses a configured HTTPS origin and stable private capabilities. The SQLite database contains sensitive data in plaintext. Do not share the database or publish its volume; never expose the raw development service directly to the internet. In deployed mode, only the HTTPS gateway is published.

## Automated evaluation interface

Set ENABLE_EVAL=1 to enable the organizer contract:

- POST /api/eval/conversations — request awb, tms_api_key; response conversation_id and messages (each with text).
- POST /api/eval/conversations/{id}/messages — request text; response messages (each with text).

The key selects one persistent tenant store and paced TMS client. The start call reads the requested NDR from TMS, validates the AWB match, and reuses existing case state rather than recreating a completed proposal. The random conversation ID is a capability for that case. The message call runs the same policy and drains only that case's confirmed jobs before returning; it waits if the desk worker has already claimed the job. An identical pending approval cannot create another job. Evaluator-supplied keys are kept in memory and are not written to logs or payload tables. The deployed desk's separate sandbox credential is supplied via the private server environment. The evaluator registry is bounded; invalid keys do not allocate persistent databases. The evaluation capabilities are recreated on restart by calling start again.

## Brand policy and privacy

brands.json contains default actions/languages and example per-brand overrides. The policy controls allowed actions, languages and greeting tone. STOP cannot be disabled by brand configuration. Unknown brands inherit the full default policy. Address-like messages, known customer/address values, emails, URLs and numbers are masked before the local model sees input. Free-text detection is conservative but cannot guarantee discovery of every arbitrary unknown name; the model is confined to loopback or the isolated internal Ollama container. Raw messages are stored only in the authorized case history; runtime logs contain error classes, not customer request bodies.

## Deployed mode

By default the server listens on loopback with rotating tokens. Public mode binds behind an HTTPS gateway, validates the configured origin, uses a stable private operator token and stable per-case capabilities, and stores state on a persistent volume. See docs/deployment.md. The model and data stores are not public ports. The UI uses a dedicated authorized synthetic sandbox key while evaluation requests use their own key. This is not a public production customer messaging system.

## Logical data model

| Entity | Role and relationship |
| --- | --- |
| Case | One NDR shipment and its current dialogue state, pending proposal, language, outcome and review status |
| Messages | Ordered customer, agent and operator history belonging to a case |
| Write jobs | Confirmed structured actions belonging to a case; store the idempotency key and execution state |
| Audit events | Case-level decision and execution history, kept separately from the conversation |
| Feed cursor and seen nonces | Track polling progress and deduplicate incoming events or messages |
| Suppression identities | Customer-level STOP state, enforced across cases in a tenant |
| Tenant store | Persistent case state isolated by sandbox key; demo data is separate |

## Design trade-offs

- A local classifier plus deterministic dialogue policy limits model authority: ambiguous or failed inference can trigger review, while validated customer consent controls shipment-changing writes.
- A durable SQLite queue and one shared paced client prioritize correctness, recovery and idempotency over peak throughput. An unresolved remote write is quarantined for review.
- Web chat and controlled multilingual templates let the pilot demonstrate the agent without external messaging accounts or real contact receipts. They do not demonstrate outbound messaging or final delivery success.
- One always-on VM and private model hosting simplify the pilot. CPU inference can occasionally time out, and the single-host setup is not highly available. Production rollout needs capacity, delivery-receipt, retention and security validation.
