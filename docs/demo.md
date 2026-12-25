# Demo walkthrough

Keep the TMS key and session URL off-screen. Use the simulated demo for rehearsals; use the sandbox only with authorized test cases. Start the service before recording or presenting.

## Suggested 4-minute flow

1. **Problem (30 seconds).** Explain the 18% first-attempt COD failure rate, manual desk reach of 35%, and ₹150–200 cost per return, as reported in the client brief. Introduce the goal: recover deliverable orders while protecting customer choice.
2. **Customer recovery (60 seconds).** Create a new test chat and send “kal kr do”. Choose “subah” and confirm with “han done”. The bot should match Hinglish, ask for the missing slot and confirm the exact proposal. If tomorrow is Sunday, choose one of the offered valid dates. Show the case outcome in the desk.
3. **Evidence (30 seconds).** In sandbox mode select a successful test case and choose Check live timeline. Explain that REATTEMPT_SCHEDULED is a TMS acknowledgment, not a delivered parcel. In demo mode, identify the result as simulated.
4. **Safety and review (45 seconds).** In a separate chat, ask to change an address, then correct a detail before confirmation. Show human takeover and resume. Demonstrate STOP last, since suppression may apply to multiple sandbox shipments with a shared synthetic phone.
5. **Business and engineering (60 seconds).** Show the pilot scorecard, languages, recovery actions, reviews and worker health. Explain the cost scenario and why verified deliveries and final KPI measurements remain distinct. Show automated tests and the reproducible replay. Describe local inference, deterministic consent, idempotent writes and why a real messaging adapter is the next deployment step.

## Before presenting

- Run the automated suite and rerun the supplied conversation replay.
- Check the local model with the model evaluation script.
- Verify the dashboard timeline button on an authorized sandbox case.
- Rehearse both demo and sandbox modes, and prepare demo mode as the fallback if the API is unavailable.
- Do not reset the customer suppression database or record a verified delivery merely to improve a dashboard metric.
- Keep the actual technical tradeoffs and AI assistance transparent when discussing how the build was developed.
