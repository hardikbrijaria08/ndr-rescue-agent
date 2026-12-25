# Deployment

The submission needs a public HTTPS URL that remains available until 31 January 2027. Local loopback mode is not sufficient. Use an always-on Linux host (a small CPU VM with enough memory for Qwen3:4B and persistent disk). An 8 GB RAM / 4-vCPU starting point is a capacity estimate, not a measured minimum. Check live inference latency. Do not use a host that sleeps or drops the database between requests.

## Container deployment

The provided Dockerfile and Compose file run one API process, an internal Ollama service, an HTTPS Caddy gateway, and named persistent volumes. Docker and Compose are required. Point a DNS name you control to the VM, and allow inbound ports 80/443. Keep the API port and Ollama port private. The gateway needs public DNS and reachable ports for certificate issuance.

Create a private .env on the server (never commit it). Set these variables with your own values:

```dotenv
DOMAIN=your-host.example
PUBLIC_ORIGIN=https://your-host.example
RESCUE_OPERATOR_TOKEN=replace_with_a_random_urlsafe_secret_at_least_32_chars
RESCUE_SANDBOX=1
TMS_API_KEY=replace_with_an_authorized_sandbox_key
```

Generate the operator token using `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`. Store the result only in the private server environment. Apply `chmod 600 .env`. For a simulation-only desk set RESCUE_SANDBOX=0 and omit TMS_API_KEY; the evaluation routes still use the key supplied by the evaluator. The submission should use a dedicated authorized synthetic sandbox tenant for the desk, not a real-customer dataset.

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull qwen3:4b
docker compose up -d --build
docker compose ps
```

Open the HTTPS origin with the operator token as a URL fragment: `https://your-host.example/#YOUR_PRIVATE_OPERATOR_TOKEN`. Submit that link privately to authorized judges. The URL fragment is not sent in an HTTP request. Do not publish it in README or screenshots. Without the token, the operator data API remains forbidden. The evaluator uses the same origin without the fragment.

For a managed HTTPS hosting platform, build the Dockerfile, set RESCUE_PUBLIC=1, PUBLIC_ORIGIN to the assigned HTTPS URL, ENABLE_EVAL=1, RESCUE_OPERATOR_TOKEN, RESCUE_DATA to persistent disk, and the sandbox settings. The model must be reachable through the local loopback or internal Compose Ollama service; do not set a third-party inference URL. A platform without persistent storage or private model hosting is not equivalent to this deployment.

## Required verification before submission

- Verify `GET /health` returns success and evaluation_enabled=true.
- Open the operator link on a different device/network. Create a test chat, perform a confirmed reattempt, inspect the timeline, and test takeover.
- Exercise both organizer POST hooks with an authorized test shipment and the tenant key. From a trusted machine run `.venv/bin/python smoke_eval.py --url https://your-host.example` (creates one synthetic NDR and performs a confirmed sandbox rebooking). Test all actions, language coverage, no double writes and STOP last.
- Run `evaluate_model.py` against the running local/internal model. A model timeout must not be mistaken for a successful classification.
- Restart the service cleanly; verify stored cases and suppression survive. The stable configured operator token keeps the dashboard link valid.
- Monitor the host and keep it running until the required date. Avoid free-plan sleep, expired trials or unpinned infrastructure changes.

Evaluation conversation IDs are unguessable in-memory capabilities; the underlying per-key stores persist. If the process restarts, initialize the same AWB/key again to obtain a new evaluation ID; existing case state and suppressions are retained. This is a single-process pilot, not full high availability. Do not run multiple server workers against the same database or key.

The Compose files were prepared for deployment; successful public TLS, cloud provisioning, and live model performance must be verified on the chosen host.
