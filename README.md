# Astro-D4

Astro-D4 is an AI automation engine built with Python, Claude, and Playwright. The project is being developed as one shared engine delivered through four product surfaces:

1. An API-powered automation service for developers.
2. A backend engine that other applications can integrate.
3. A web application for end users.
4. Desktop software for advanced workflows and explicitly permissioned local capabilities.

## Current implementation

- Python agent and tool registry.
- Browser automation and public-page extraction.
- Workspace file operations.
- Shell execution disabled in the hardened tool interface.
- Initial FastAPI service for authenticated task submission and status/result retrieval.
- SQLite persistence for the first single-instance API milestone.

The API is an early foundation, not a production-ready public service. The web and desktop user interfaces are not implemented yet.

## Run the API locally

Install dependencies:

    pip install -r requirements.txt

Set server-side environment variables:

    ANTHROPIC_API_KEY=your-anthropic-key
    ASTRO_D4_API_KEY=your-private-api-key

Start the service:

    uvicorn api:app --host 127.0.0.1 --port 8000

API documentation is available at /docs. Task endpoints require a bearer token. Keep both keys on the server; never embed them in a browser or desktop client.

## API endpoints

- GET /health
- GET /v1
- POST /v1/tasks
- GET /v1/tasks/{task_id}

See docs/PLATFORM_ARCHITECTURE.md for the API contract, security boundaries, and roadmap.

## Verification

Run:

    pytest

The API currently uses a process-local worker pool and SQLite. Before public beta, it needs durable job orchestration, rate limits, tenant isolation, audit logs, network egress controls, deployment hardening, and end-to-end tests. Do not expose it publicly yet.
