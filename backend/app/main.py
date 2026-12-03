from __future__ import annotations

import io
import json
import os
import re
import sqlite3
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ConfigDict

APP_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("DATABASE_PATH", str(APP_DIR / "data" / "visionx.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_MODEL = os.getenv("AI_MODEL", "").strip()
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT_SECONDS", "90"))
MAX_FILES = 12
MAX_FILE_CHARS = 50000
ALLOWED_EXTENSIONS = {".html", ".css", ".js", ".jsx", ".ts", ".tsx", ".json", ".md", ".txt", ".svg"}

app = FastAPI(
    title="VisionX AI Factory API",
    version="0.2.0",
    description="Project intake, AI planning, and starter source-code generation. Generated code is not executed or deployed.",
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
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(tasks)").fetchall()}
        if "generated_files_json" not in columns:
            conn.execute("ALTER TABLE tasks ADD COLUMN generated_files_json TEXT")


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


def get_task_context(task_id: str) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute(
            """SELECT tasks.id AS task_id, tasks.project_id, tasks.plan_json,
                      projects.name, projects.project_type, projects.description
               FROM tasks JOIN projects ON projects.id = tasks.project_id
               WHERE tasks.id = ?""",
            (task_id,),
        ).fetchone()


async def ask_ai(system_prompt: str, user_prompt: str) -> str:
    if not AI_API_KEY or not AI_MODEL:
        raise HTTPException(status_code=503, detail="AI provider is not configured on the backend.")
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
            return body["choices"][0]["message"]["content"]
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="AI provider timed out. Please try again.") from exc
    except httpx.HTTPStatusError as exc:
        # Keep provider credentials and raw response details out of public error messages.
        print(f"AI provider HTTP error: {exc.response.status_code}")
        raise HTTPException(status_code=502, detail=f"AI provider request failed (HTTP {exc.response.status_code}). Check the model and API key settings.") from exc
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        print(f"AI provider response error: {type(exc).__name__}")
        raise HTTPException(status_code=502, detail="AI provider returned an invalid response.") from exc


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "VisionX AI Factory API", "version": "0.2.0", "docs": "/docs"}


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
    row = get_task_context(task_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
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
        plan = json.loads(await ask_ai(system_prompt, user_prompt))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="AI returned a plan that was not valid JSON. Please try again.") from exc
    if not isinstance(plan, dict) or not isinstance(plan.get("milestones"), list):
        raise HTTPException(status_code=502, detail="AI returned an incomplete project plan. Please try again.")
    with connect() as conn:
        conn.execute("UPDATE tasks SET status = ?, plan_json = ? WHERE id = ?", ("planned", json.dumps(plan), task_id))
    return {"task_id": task_id, "status": "planned", "plan": plan}


def validate_generated_files(payload: Any) -> dict[str, str]:
    if not isinstance(payload, dict) or not isinstance(payload.get("files"), list):
        raise HTTPException(status_code=502, detail="AI returned an invalid file package.")
    files: dict[str, str] = {}
    for item in payload["files"][:MAX_FILES]:
        if not isinstance(item, dict):
            continue
        name, content = item.get("name"), item.get("content")
        if not isinstance(name, str) or not isinstance(content, str):
            continue
        path = PurePosixPath(name.strip())
        if path.is_absolute() or ".." in path.parts or len(path.parts) > 3:
            continue
        if not path.name or path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        safe_name = str(path)
        if len(content) > MAX_FILE_CHARS:
            raise HTTPException(status_code=502, detail=f"Generated file {safe_name} is too large.")
        files[safe_name] = content
    if not files:
        raise HTTPException(status_code=502, detail="AI did not return any supported source files. Please try again.")
    return files


@app.post("/api/v1/tasks/{task_id}/generate")
async def generate_starter_code(task_id: str) -> dict[str, Any]:
    row = get_task_context(task_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if not row["plan_json"]:
        raise HTTPException(status_code=409, detail="Generate the project plan before generating starter code.")
    plan = json.loads(row["plan_json"])
    system_prompt = (
        "You are a senior software engineer at VisionX AI Factory. Generate a small, coherent, "
        "responsive starter application based on the user's request and project plan. "
        "Return valid JSON only with one key 'files', an array of objects each with 'name' and 'content'. "
        "Prefer a runnable static HTML/CSS/vanilla-JavaScript prototype unless the request clearly needs "
        "another stack. Include index.html, styles.css, app.js and README.md where appropriate. "
        "Use mock/demo data for external services; never invent real API keys or credentials. "
        "Do not include server-side secrets, shell scripts, executable binaries, or instructions to disable security. "
        "Add form validation and safe text rendering. Do not claim the code has been executed, tested, or deployed. "
        "Keep the project focused and limit output to at most 8 useful files."
    )
    user_prompt = (
        f"Project name: {row['name']}\nProject type: {row['project_type']}\n"
        f"Customer request: {row['description']}\nApproved project plan: {json.dumps(plan, ensure_ascii=False)}\n"
        "Create the first useful starter version. Every file must be complete and mutually consistent."
    )
    raw = await ask_ai(system_prompt, user_prompt)
    try:
        files = validate_generated_files(json.loads(raw))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="AI returned code in an invalid format. Please try again.") from exc
    with connect() as conn:
        conn.execute(
            "UPDATE tasks SET status = ?, generated_files_json = ? WHERE id = ?",
            ("code_generated", json.dumps(files), task_id),
        )
    return {
        "task_id": task_id,
        "status": "code_generated",
        "file_count": len(files),
        "files": [{"name": name, "characters": len(content)} for name, content in files.items()],
        "notice": "Starter source files generated. They have not been executed, security-audited, tested, or deployed.",
    }


@app.get("/api/v1/tasks/{task_id}/download")
def download_generated_code(task_id: str) -> StreamingResponse:
    row = get_task_context(task_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    with connect() as conn:
        task = conn.execute("SELECT generated_files_json FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not task or not task["generated_files_json"]:
        raise HTTPException(status_code=404, detail="No generated source files are available yet.")
    files = json.loads(task["generated_files_json"])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    buffer.seek(0)
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "-", row["name"]).strip("-")[:40] or "visionx-project"
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}-starter-code.zip"'},
    )
