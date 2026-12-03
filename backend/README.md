# VisionX backend (early prototype)

This service currently provides:
- Health check
- Project intake and SQLite persistence
- AI-assisted project planning
- AI-generated starter source files saved against a project task
- ZIP download of generated starter source files

## Important limitations

The generated source is an initial draft. The backend does **not** execute generated code, run automated tests, perform a security audit, or deploy customer applications. Never treat generated code as production-ready without review and testing.

Do not add code execution until isolated disposable sandboxes, strict CPU/memory/time limits, network controls, secret isolation, and approval gates are implemented.

## Run locally

1. Create a virtual environment and install `requirements.txt`.
2. Set `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL` in your shell or hosting provider.
3. Start with `uvicorn app.main:app --reload` from this folder.
4. Open `/docs` for the interactive API documentation.

For Docker, build from the repository root with:
`docker build -f backend/Dockerfile -t visionx-api backend`

## Before public launch

This is not production-ready. Add authentication, per-user project ownership, rate limits, request quotas, durable PostgreSQL storage and backups, monitoring, abuse protection, and stricter deployment configuration. Generated files are limited to text-based source formats and are not executed by this API.
