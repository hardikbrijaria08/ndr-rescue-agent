# Pilot readiness

## Requirements and evidence boundary

| Client requirement | Current implementation / gap |
| --- | --- |
| Contact every NDR customer in 30 minutes | Poller creates a local chat. No outbound channel or delivery receipts. The dashboard measures local chat creation, not customer contact. |
| Customer language | English, Hindi, Hinglish and Tamil templates; detection from preferred language and text, with language selector. Native-speaker testing remains necessary. |
| Reattempt dates | Today through three days ahead in IST, excluding Sunday; morning, afternoon, evening. Ask for missing fields and reconfirm corrections. Real courier capacity and same-day cutoff are not provided. |
| Address | Collect numbered address, landmark and PIN, using the event city; recheck serviceability before write. Not independent postal-address validation or city transfer support. |
| COD to prepaid | Only confirmed COD requests; TMS owns link issuance. Never store payment credentials or claim payment completed. |
| Return, discounts, refunds and abuse | Confirm return, use controlled replies for unsupported promises, redirect unrelated requests, politely close abusive cases. |
| Consent and reliability | Exact pending proposal, stable idempotency key, persisted job, paced retries, reconciliation for unknown writes. Must validate TMS dedupe retention and response semantics before rollout. |
| STOP | Immediate local phone-level suppression and remote opt-out request. No further chat replies. Requires suppression migration across key rotation or host replacement. |
| No reply | One reminder after 30 minutes of inactivity; human review after another 30 minutes. Worker requires running service. |
| Human desk | Case filters, conversation history, reviewed replies, takeover/resume and read-only timeline. Does not provide unrestricted operator free text. |
| Privacy | Local/internal inference and PII minimization, with no third-party AI payload logs. Plaintext database and capability links are restricted to the synthetic hackathon pilot; they are insufficient for production customer deployment. |

## Four-week business scorecard

| KPI | Client target | Measurement |
| --- | --- | --- |
| RTO rate | From 31% to below 24% | Actual returns divided by eligible pilot shipments |
| Successful reattempts | Above 70% | Delivered reattempts divided by attempted reattempts |
| Median final resolution | Below 2 hours | Failed attempt to final resolved outcome |
| Cost per rescue | At most ₹10 | Total cohort cost divided by verified rescued deliveries |
| Contact SLA | Every NDR within 30 minutes | Delivered contact timestamp minus failed-attempt timestamp |

Final business outcomes are not measured in the sandbox. The operator may record verified delivery only after independent evidence (simulated verification in demo mode). A rebooking, return request, corrected address or sent payment link is an accepted action, not automatically a rescue. The dashboard's cost estimator is an editable scenario, not a measured result. For example, ₹4,500 assumed pilot costs divided by 500 projected rescues gives ₹9 per projected rescue. Real cost requires actual channel, compute and human review expenses for a matching cohort.

## Operational precautions

Keep local development on loopback. Deployed mode requires an HTTPS gateway, a private operator token and a dedicated synthetic sandbox tenant. Share the operator link only with authorized evaluators; never publish tokens, customer URLs, the TMS key, data files or local SQLite records. Use synthetic test messages. Sandbox mode may create real state changes inside the mock API, so stop other clients sharing the same rate allowance. A STOP can block future test chats if the sandbox reuses the same synthetic phone number; this is expected. Use a separately authorized test tenant for another test rather than clearing suppressions.

Before migrating from the earlier implementation, stop both services. With the correct tenant key and the original database available:

```bash
bash start.sh import /path/to/old/rescue.db
```

This imports legacy suppression digests from the old opt-out table only. It does not migrate conversation history or new-format suppressions. Preserve the current private database; key rotation and host changes require explicit suppression migration. Reconcile any unknown prior write before attempting the action again.

## Gates before production deployment

1. Integrate an authorized chat transport, verify preferences and opt-out enforcement, and log delivery receipts for SLA measurement.
2. Reconcile final TMS shipment outcomes and expose reliable proof of delivery; define matched cohorts, denominators and actual costs.
3. Replace local capability links with authenticated operators, role restrictions, verified customer identity and expiring sessions. Add TLS, encryption at rest, backups, retention/deletion and audit policies.
4. Centralize idempotency, rate budgets, suppression and locking before running multiple instances. Verify end-to-end failover and recovery.
5. Lock dependency versions, review security, run load and failure tests, conduct independent language QA and evaluate accessibility on real devices.

Treat the current build as a functional sandbox pilot, not a service ready to contact real customers. For submission hosting see [deployment](deployment.md).
