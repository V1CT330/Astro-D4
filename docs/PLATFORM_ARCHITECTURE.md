# Astro-D4 Platform Architecture

Astro-D4 is designed as one automation engine delivered through four interfaces.

## Product surfaces

1. API automation service — authenticated task submission, status polling, and result retrieval.
2. Embeddable backend — other applications call the API or deploy the engine in a controlled private environment.
3. Web application — user-facing task workspace, history, approvals, and settings.
4. Desktop software — installed client for advanced workflows and explicitly permissioned local-device integrations.

## Shared architecture

- Engine: Python, Claude, Playwright, and the existing tool registry.
- API: FastAPI, bearer-key authentication, task lifecycle endpoints, SQLite task persistence for the initial single-instance deployment.
- Web client: consumes the same versioned API; it must not contain Anthropic credentials.
- Desktop client: consumes the same API. Local computer automation, if added, must be a separate opt-in capability with explicit OS permissions.
- Integrations: documented API contract first; SDKs and webhooks follow after the API stabilizes.

## Current API contract

- GET /health — process health.
- GET /v1 — API discovery.
- POST /v1/tasks — submit a task; returns 202 and a task ID.
- GET /v1/tasks/{task_id} — inspect queued/running/succeeded/failed state and result.

All /v1 task endpoints require Authorization: Bearer <ASTRO_D4_API_KEY>.
Set ANTHROPIC_API_KEY on the server only. Never ship it to a client.

## Execution boundaries

- Arbitrary shell execution is disabled.
- API-mode browser clicks and typing are denied because this first API milestone has no interactive approval channel.
- Scraping and browser navigation still require SSRF protections. The current security branch validates public destinations and redirects; production deployment still needs network-level egress controls to close DNS-rebinding and infrastructure-level gaps.
- The initial task store is SQLite and the executor is process-local. It is suitable only for a single API instance and is not durable job orchestration across crashes or multiple replicas.
- Do not expose the API publicly until HTTPS, rate limiting, per-key quotas, audit logs, request-size limits, tenant isolation, and network egress controls are implemented.

## Local development

Install dependencies, configure environment variables, then run:

    uvicorn api:app --host 127.0.0.1 --port 8000

Open /docs for the interactive API reference.

Required environment variables:
- ANTHROPIC_API_KEY
- ASTRO_D4_API_KEY

Optional:
- AGENT_MODEL (defaults to claude-sonnet-5-5)
- ASTRO_D4_DB_PATH (defaults to astro_d4_tasks.sqlite3)
- ASTRO_D4_WORKERS (defaults to 2)
- ASTRO_D4_MAX_STEPS (defaults to 12)

## Roadmap

### Foundation
- [x] Shared Python engine retained.
- [x] API task submission and status contract.
- [x] API key authentication.
- [x] Initial task persistence.
- [x] Explicit API-mode denial of interactive-risk actions.

### Required before public beta
- [ ] Merge and pass the security hardening change.
- [ ] Fix and verify the CLI module import.
- [ ] Automated API and end-to-end tests.
- [ ] Replace process-local execution with a durable queue and worker.
- [ ] Add rate limits, quotas, audit events, tenant isolation, and cancellation.
- [ ] Add network-level egress restrictions and robust DNS-rebinding defenses.
- [ ] Deploy behind HTTPS and monitor failures/costs.

### Client products
- [ ] Web application with sign-in, task workspace, history, and approval UX.
- [ ] Desktop application with secure API credential storage and opt-in local capabilities.
- [ ] Public SDKs, integration guides, and webhook delivery.
