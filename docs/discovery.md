# Discovery and pilot scope

## Users and current workflow

Dellivery serves 2,000 D2C brands. About 18% of COD shipments fail on their first delivery attempt. The 40-person NDR desk currently calls customers from a spreadsheet and reaches about 35% of them, often after the courier has initiated a return. Each RTO costs the brand ₹150–200 in two-way freight.

The primary users are customers (who need a convenient way to resolve a failed delivery), desk operators (who need context and control), the ops head (who needs measurable recovery and cost), and TMS engineers (who need predictable, idempotent writes).

The kickoff identified five common reasons: unreachable customer, incorrect address, requested future delivery, cash unavailable, and refusal/not ordered. The desk needs a solution in English, Hinglish, Hindi and Tamil, with a clear escalation route, no unsupported commercial promises, and no contact after STOP.

## Scope and delivery approach

**In scope:** continuous paginated NDR polling; reason-aware WhatsApp-style web chat; multilingual intent classification and structured information collection; explicit confirmation of reattempt, address correction, prepaid conversion and return; PIN serviceability check; one reminder, then human review; customer-level opt-out; TMS write-back and event history; searchable ops console, metrics and takeover. A local model handles unfamiliar intent; deterministic policy owns consent and writes. The evaluator routes use the same agent.

**Out of scope:** a live WhatsApp Business account or external contact receipts, cash/payment processing, refund authorization, courier capacity forecasting, actual logistics execution, voice calls, and production-scale multi-host deployment. The permitted web-chat channel demonstrates the workflow. Real messaging and final-delivery integration would be next-step pilot work, not claims about measured results.

## Four-week success metrics

| Metric | Baseline / target | Measurement |
|---|---|---|
| RTO rate | 31% → below 24% | RTOs / eligible NDR shipments in the pilot cohort; confirm the baseline denominator with the client before comparing |
| Reattempt success | Above 70% | Delivered reattempts / attempted reattempts |
| Median time to resolution | Below two hours | Failed-attempt timestamp to final outcome |
| Contact SLA | Every NDR within 30 minutes | Confirmed contact receipt minus attempted-at timestamp |
| Cost per rescued shipment | At most ₹10 | Total cohort compute, messaging and labor costs / verified rescues |

Week one: baseline the event feed and SLA, compare intent/outcome accuracy on independent conversations, sample human-review reasons, count duplicate or unknown writes, and join subsequent courier delivery outcomes to NDRs. Compare matched pilot-brand cohorts rather than treating the 2,000 historical events as a live experiment. In the sandbox, chat initiation, replies, accepted writes and verified deliveries remain separate.

## Risks and mitigations

- **Flaky API / duplicate booking:** one paced client per key, retries with the same idempotency key, durable queue, revalidation and reconciliation of unknown outcomes.
- **Incorrect LLM interpretation:** constrained intent labels, field validation, explicit customer confirmation, no model-generated TMS requests, human handoff for ambiguity.
- **Privacy / consent:** minimize and mask known PII and address-like text before local-only inference, no payload logs, private per-case access, immediate phone-level STOP. Protect the database and migrate suppressions if keys or hosts change.
- **Scale / cost:** poll 50 per page within the shared 30 requests/minute allowance; track latency, review load and costs. One-host pilot capacity must be tested before real rollout.
- **Unverified business value:** treat sandbox acknowledgments separately from actual successful deliveries. Do not overstate contact SLA, cost savings or KPI attainment.

These decisions reflect the supplied client brief and kickoff; the exact pilot cohort, real messaging provider, cost budget and operations escalation ownership must be agreed with the client before production use.
