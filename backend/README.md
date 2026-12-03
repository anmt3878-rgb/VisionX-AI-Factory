# VisionX backend (Milestone 1)

This service currently provides:
- Health check
- Project intake and SQLite persistence
- Task records
- AI-assisted project planning through an OpenAI-compatible chat-completions endpoint

It does **not** generate source code, run code, test applications, or deploy customer projects yet.

## Run locally

1. Create a virtual environment and install `requirements.txt`.
2. Copy `.env.example` to `.env` and set environment variables in your shell or hosting provider.
3. Start with `uvicorn app.main:app --reload` from this folder.
4. Open `/docs` for the interactive API documentation.

For Docker, build from the repository root with:
`docker build -f backend/Dockerfile -t visionx-api backend`

## AI provider

Set `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` on the server. Never put real keys in GitHub, browser JavaScript, or chat messages. The project intake endpoints work without an AI key; plan generation returns HTTP 503 until a provider is configured.

## Important before public launch

This is an early development API, not production-ready. Before exposing it publicly, add user authentication, per-user data ownership, rate limits, request quotas, audit logs, database migrations/backups, monitoring, and stricter deployment configuration. Do not add code execution until isolated disposable sandboxes, resource limits, network controls, and approval gates are implemented.
