from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict

APP_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("DATABASE_PATH", str(APP_DIR / "data" / "visionx.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_MODEL = os.getenv("AI_MODEL", "").strip()
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT_SECONDS", "45"))

app = FastAPI(
    title="VisionX AI Factory API",
    version="0.1.0",
    description="Project intake and AI-assisted planning API. It does not execute or deploy generated code.",
)

origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:5500").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                project_type TEXT NOT NULL,
                description TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                status TEXT NOT NULL,
                plan_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            )
        """)


@app.on_event("startup")
def startup() -> None:
    init_db()


class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=100)
    project_type: str = Field(min_length=2, max_length=40)
    description: str = Field(min_length=10, max_length=12000)


class ProjectResponse(BaseModel):
    id: str
    name: str
    project_type: str
    description: str
    created_at: str
    task_id: str


def get_project(project_id: str) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "VisionX AI Factory API", "version": "0.1.0", "docs": "/docs"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "database": "sqlite", "ai_provider": "configured" if AI_API_KEY and AI_MODEL else "not_configured"}


@app.post("/api/v1/projects", response_model=ProjectResponse, status_code=201)
def create_project(payload: ProjectCreate) -> ProjectResponse:
    project_id, task_id, created_at = str(uuid.uuid4()), str(uuid.uuid4()), utc_now()
    with connect() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, project_type, description, created_at) VALUES (?, ?, ?, ?, ?)",
            (project_id, payload.name, payload.project_type, payload.description, created_at),
        )
        conn.execute(
            "INSERT INTO tasks (id, project_id, status, created_at) VALUES (?, ?, ?, ?)",
            (task_id, project_id, "awaiting_plan", created_at),
        )
    return ProjectResponse(
        id=project_id, name=payload.name, project_type=payload.project_type,
        description=payload.description, created_at=created_at, task_id=task_id,
    )


@app.get("/api/v1/projects")
def list_projects() -> dict[str, list[dict[str, Any]]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY created_at DESC LIMIT 100").fetchall()
    return {"projects": [dict(row) for row in rows]}


@app.get("/api/v1/projects/{project_id}")
def project_detail(project_id: str) -> dict[str, Any]:
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    with connect() as conn:
        tasks = conn.execute("SELECT id, status, plan_json, created_at FROM tasks WHERE project_id = ?", (project_id,)).fetchall()
    return {"project": dict(project), "tasks": [dict(row) for row in tasks]}


@app.post("/api/v1/tasks/{task_id}/plan")
async def generate_plan(task_id: str) -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute(
            """SELECT tasks.id AS task_id, tasks.project_id, projects.name,
                      projects.project_type, projects.description
               FROM tasks JOIN projects ON projects.id = tasks.project_id
               WHERE tasks.id = ?""",
            (task_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if not AI_API_KEY or not AI_MODEL:
        raise HTTPException(
            status_code=503,
            detail="AI provider is not configured. Set AI_API_KEY and AI_MODEL on the backend host.",
        )

    system_prompt = (
        "You are the product planning lead at VisionX AI Factory. Create a practical, phased "
        "software delivery plan. Return valid JSON only with keys: summary, assumptions, "
        "milestones (array of objects with name, deliverables, acceptance_criteria), "
        "risks (array), questions (array). Do not claim anything has been built, tested, or deployed. "
        "Prioritize security, privacy, accessibility, and maintainability."
    )
    user_prompt = (
        f"Project name: {row['name']}\nType: {row['project_type']}\n"
        f"Customer request: {row['description']}\n"
        "Break large products into achievable releases. Identify integrations and external services."
    )
    try:
        async with httpx.AsyncClient(timeout=AI_TIMEOUT) as client:
            response = await client.post(
                f"{AI_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {AI_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": AI_MODEL,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            response.raise_for_status()
            body = response.json()
            raw = body["choices"][0]["message"]["content"]
            plan = json.loads(raw)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="AI provider timed out. Try again.") from exc
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="AI provider returned an error or invalid plan.") from exc

    with connect() as conn:
        conn.execute("UPDATE tasks SET status = ?, plan_json = ? WHERE id = ?", ("planned", json.dumps(plan), task_id))
    return {"task_id": task_id, "status": "planned", "plan": plan}
