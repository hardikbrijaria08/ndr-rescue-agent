# Evaluation

The tests distinguish policy correctness, intent classification, successful TMS acknowledgment and final delivery outcomes.

## 1. Unit and integration regression suite

```bash
bash start.sh test
```

Tests use isolated temporary databases, a simulated or mocked TMS and synthetic identities. They cover:

- date/slot validation, confirmations and corrections, address/PIN validation;
- STOP, no-reply escalation, human takeover, restart and duplicate protection;
- local classifier request formatting and safe failure;
- HTTP access restrictions, dashboard reporting and read-only timeline handling.

No sandbox credential or running model is required.

## 2. Provided conversation replay

```bash
.venv/bin/python evaluate.py /path/to/sample_conversations.jsonl
```

Use the original client file privately; it is not distributed with the repository. The evaluator fixes the date to Thursday, 24 December 2026 (IST), creates isolated synthetic identities, uses Demo TMS and disables model inference. It checks gold action and available gold parameters, no writes before the final customer turn, at most one job, and reminder/handoff behavior for no reply. STOP is silent, following the stricter client requirement.

Observed development results:

| Language | Passed / supplied |
| --- | ---: |
| English | 94 / 94 |
| Hinglish | 88 / 88 |
| Hindi | 69 / 69 |
| Tamil | 49 / 49 |
| Total | 300 / 300 |

The 300 rows contain 130 distinct customer-turn sequences. Some examples informed development. This score is not held-out accuracy, a language fluency score or evidence of live customer outcomes.

## 3. Local model intent checks

With Ollama running and `qwen3:4b` installed:

```bash
USE_OLLAMA=1 .venv/bin/python evaluate_model.py
```

This calls the local intent classifier using synthetic messages and reports predicted labels, expected labels, latency and accuracy for two sets (9 and 16 examples). It does not call TMS endpoints or modify the case database.

An initial manual run on the nine-example set passed 1/9. After clarifying the intent definitions, preserving Unicode and constraining the output schema, it passed 9/9 in a subsequent manual run. A further 16-example check also passed in local testing. These examples are now regression inputs, not a blind test. The model-only test does not assess consent, slot extraction, language detection or response quality. Model/runtime versions and latency affect reproducibility. The automated test suite mocks inference and does not certify live model behavior.

## 4. Sandbox integration observations

The following event types were observed through shipment timeline reads during manual sandbox testing:

| Accepted operation | Observed timeline event |
| --- | --- |
| Reattempt booking | REATTEMPT_SCHEDULED |
| Address correction | ADDRESS_UPDATED |
| Request prepaid link | PAYMENT_LINK_SENT |
| Confirm return | RTO_CONFIRMED |
| Opt-out | CUSTOMER_OPTED_OUT |

These are sandbox acknowledgments. An address update is not a reattempt booking; a payment link is not payment; none establishes actual delivery. Return and opt-out observations can share a shipment timeline. The timeline inspection UI is covered by mocked integration tests and was also exercised during the deployed sandbox dashboard walkthrough.

An earlier development sandbox dashboard snapshot showed 2,013 cases, four accepted recovery/return actions, zero verified deliveries, and 1,999 cases requiring review because there was no local reply. The 0.6-minute median was intake-to-accepted-write time for four cases, not final resolution. These are one development snapshot, not pilot performance claims.

## 5. Remaining validation

Evaluate on independently prepared multilingual conversations, including spelling variants, mixed-language replies, corrections and ambiguous consent. Measure intent and field extraction separately, plus no-premature-write and no-duplicate-write rates. Before a production rollout, repeat authorized synthetic sandbox checks and assess actual channel receipts, delivery outcomes, end-to-end costs and load.


## Round 2 automated test contract

The test_eval_api.py suite exercises the exact two POST routes with a synthetic TMS, including evaluator-key isolation, synchronous write completion, reattempt, address/PIN correction, prepaid, return, opt-out, disabled hooks and duplicate confirmation. The lost-response simulation applies a remote timeline event, throws a transport timeout, and returns the prior result on the retry with the same key. It asserts one remote event and two attempts with identical idempotency keys. This models the organizer failure scenario; it is not a claim that the actual live evaluator has passed.

Per-brand restrictions, distinct greetings and known-PII masking are also tested. Run the full suite and the 300-case replay after installing changes.

## Public deployment verification (25–26 December 2026)

- The application was deployed on an Azure Linux VM using Docker Compose, a private Ollama service and a Caddy HTTPS gateway. The health endpoint returned status `ok`, mode `sandbox` and `evaluation_enabled: true`.
- The deployed synthetic sandbox smoke test passed conversation initialization, confirmation with synchronous TMS write-back, and duplicate confirmation prevention (exactly one `REATTEMPT_SCHEDULED` timeline event).
- The operator dashboard and customer chat were exercised in sandbox mode, including a reattempt, timeline inspection and human takeover. Case history remained available after restarting the application.
- The deployed 25-example model-only evaluation passed 24 examples in its initial run. One indirect reattempt request fell back to handoff at 25.10 seconds, consistent with the configured 25-second inference timeout. A targeted retest of that same message returned `reattempt` in 4.14 seconds. A new full 25/25 run has not been established; the original 24/25 result remains the recorded first-run outcome.
- These are observed synthetic-sandbox and regression checks, not the organizer's hidden-test score or evidence of real-world delivery success.

## Metrics and cost accounting

The console distinguishes cases with a customer reply (the contact proxy), local chats started, resolved cases (verified delivery or confirmed return), and verified deliveries. The rescue percentage uses verified deliveries divided by chats started. Final resolution latency is measured from the failed-attempt timestamp to a verified delivery or confirmed return, when those events and timestamps are available. There is no external messaging receipt in this web-chat pilot.

Cost per verified rescue is recorded cohort spend (`PILOT_COST_INR`) divided by verified deliveries for the same cohort. If either valid spend or verified delivery data is unavailable, the console reports the cost as not measured. The editable scenario estimator illustrates expected infrastructure, messaging and operator costs using explicit assumptions; it does not report measured savings.
