# Dellivery NDR Rescue

A multilingual delivery recovery assistant and operations desk for the Dellivery forward-deployed engineering hackathon. The goal is to resolve failed deliveries before they become expensive returns to origin (RTO).

The client brief reports that 18% of cash-on-delivery shipments fail on their first attempt, the manual desk reaches about 35% of those customers, and an RTO costs ₹150–200. The application combines a local customer chat, a stateful recovery agent and the supplied transportation management system (TMS) sandbox.

## Run locally

Prerequisites: macOS or Linux, Python 3.11 or 3.12 recommended, and optionally Ollama with the local `qwen3:4b` model.

```bash
bash start.sh test
bash start.sh demo
```

The launcher creates a virtual environment and installs the dependencies. Keep the terminal running, open the private operator URL if the browser does not open automatically, then choose **New test chat → Open customer chat**. Demo mode uses simulated shipments and writes. Stop using Ctrl+C.

For local model inference, install and start Ollama and pull `qwen3:4b`. The model classifies unfamiliar customer requests; the state machine owns business decisions. To run without inference:

```bash
USE_OLLAMA=0 bash start.sh demo
```

If port 8501 is busy, set `PORT=8502` before the launch command.

## Connect the sandbox

```bash
unset TMS_API_KEY
bash start.sh sandbox
```

Enter the authorized sandbox key at the hidden terminal prompt. No key is needed for demo mode or automated tests. Sandbox mode polls the supplied NDR feed and sends confirmed actions to the mock TMS. Creating a test chat in this mode creates a sandbox event. Use test shipments only. Avoid running multiple clients against one key.

Existing installations must preserve `private/` (local SQLite state and customer suppressions). Before using a previously active tenant, reconcile earlier ambiguous writes and migrate existing suppression records, including those in any earlier implementation. See [pilot readiness](docs/pilot-readiness.md).

## What the agent handles

- Rebooking within the allowed IST dates and delivery slots.
- Confirmed address corrections and PIN serviceability checks.
- COD-to-prepaid requests through the TMS.
- Confirmed returns, opt-outs, unrelated requests and requests for a human.
- English, Hindi, Hinglish and Tamil replies.
- Human takeover, reviewed replies, reminders, a searchable case queue and read-only TMS timeline inspection.

No model prediction can authorize a TMS write. A pending customer-approved proposal is required for shipment changes; STOP is immediate and suppresses subsequent automated contact.

## Repository layout

| File | Purpose |
| --- | --- |
| `server.py` | FastAPI application, background workers and operator/customer API |
| `engine.py` | Durable conversation store, local classifier and paced TMS client |
| `eval_api.py` | Organizer evaluation routes and tenant isolation |
| `privacy.py`, `brand_policy.py`, `brands.json` | PII minimization and brand settings |
| `dialogue.py` | Intent handling, field collection, validation and consent |
| `words.py` | Language detection and controlled multilingual responses |
| `index.html`, `ui.js` | Web customer chat and operations dashboard |
| `evaluate.py`, `evaluate_model.py`, `smoke_eval.py` | Conversation replay, local intent evaluation, authorized sandbox hook smoke test |
| `test_*.py` | Automated regression tests |
| `import_stops.py` | Optional legacy suppression migration |
| `start.sh` | Local launcher |
| `docs/` | Architecture, evaluation, pilot readiness and demo guide |

## Evidence and scope

The supplied 300-conversation replay passed 300/300 against a simulated TMS with the model disabled. This is a regression result, not a held-out LLM accuracy measurement. Manual sandbox tests also observed TMS timeline events for each supported write. See [evaluation](docs/evaluation.md) for the method and limitations.

The browser-based customer channel can be deployed over HTTPS; an actual outbound messaging provider and delivery receipts are not connected. The dashboard separates accepted actions from verified deliveries and shows client targets rather than inventing business outcomes. This is a single-host hackathon pilot, not a production customer service.

- [Discovery and scope](docs/discovery.md)
- [Architecture and safety](ARCHITECTURE.md)
- [Deployment and verification](docs/deployment.md)
- [Evaluation and reproducibility](docs/evaluation.md)
- [Pilot requirements and release gates](docs/pilot-readiness.md)
- [Demo walkthrough](docs/demo.md)

Client-supplied data, credentials, conversation databases and customer identifiers are excluded from the repository.


## Organizer automated evaluation

```bash
ENABLE_EVAL=1 bash start.sh demo
```

This enables the required POST /api/eval/conversations and POST /api/eval/conversations/{id}/messages contract. The evaluator supplies its own sandbox key and AWB; even if the desk is in demo mode, these endpoints read and write the real mock TMS for that key. Confirmed actions are completed synchronously before the message endpoint returns. Do not use unauthorized keys or real customer data. See [architecture](ARCHITECTURE.md) and [deployment](docs/deployment.md).
