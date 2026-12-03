# VisionX AI Factory

VisionX AI Factory is an AI-powered software delivery platform. Customers describe a product, and the platform is designed to plan, build, test, and prepare software for delivery.

## Current milestone

This repository starts with the web-first product foundation. The first milestone is a responsive customer workspace and project-request flow. Real autonomous coding, secure execution, integrations, billing, and production deployment will be added in later milestones.

## Product principles

- Turn a customer's plain-language idea into a structured project brief.
- Show clear project stages and delivery artifacts.
- Never claim a build, test, payment, or deployment succeeded unless the relevant system confirms it.
- Run generated code only in isolated, resource-limited sandboxes.
- Require customer approval before paid actions, publishing, or destructive changes.
- Keep API keys and secrets on the server; never expose them in browser code.

## Run locally

This initial milestone is a static web prototype. Open `index.html` in a browser or serve the repository with any static web server.

## Roadmap

1. Web workspace and project intake.
2. Backend API, authentication, and persistent projects.
3. AI project planner and task orchestration.
4. Isolated code-generation and test workers.
5. Preview environments, deployment, and downloadable delivery bundles.
6. Billing, usage limits, monitoring, and production hardening.

## Important

The current interface is a prototype. It does not yet generate or deploy real customer software.

## Backend milestone 1

A FastAPI backend now lives in `backend/`. It supports project intake, SQLite persistence, task records, health checks, and optional AI-assisted planning through an OpenAI-compatible API. See `backend/README.md` for setup.

This is an early API foundation only. It does not yet generate, execute, test, or deploy software projects, and it must not be exposed publicly until authentication, quotas, and production security controls are added.
