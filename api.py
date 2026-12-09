"""HTTP API for the Astro-D4 automation engine.

Run with: uvicorn api:app --host 127.0.0.1 --port 8000
Set ANTHROPIC_API_KEY and ASTRO_D4_API_KEY before starting.
"""
from __future__ import annotations

import hmac
import os
import sqlite3
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import anthropic
from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field

import tool as tools

MODEL = os.getenv("AGENT_MODEL", "claude-sonnet-5-5")
MAX_STEPS = int(os.getenv("ASTRO_D4_MAX_STEPS", "12"))
DB_PATH = Path(os.getenv("ASTRO_D4_DB_PATH", "astro_d4_tasks.sqlite3")).resolve()
EXECUTOR = ThreadPoolExecutor(max_workers=max(1, int(os.getenv("ASTRO_D4_WORKERS", "1"))))
DB_LOCK = threading.Lock()

SYSTEM = (
    "You are Astro-D4, an AI automation agent. Work step by step, use tools to verify "
    "results, and never invent data. Prefer static scraping where suitable. Respect "
    "robots.txt and website terms. Never bypass logins, paywalls, or access controls. "
    "This API runs without interactive human approval: do not attempt destructive or "
    "externally consequential actions. If a requested action needs human approval, "
    "explain that it is unavailable through this API."
)

app = FastAPI(
    title="Astro-D4 API",
    version="0.1.0",
    description="Authenticated task API for the Astro-D4 automation engine.",
)


class TaskRequest(BaseModel):
    task: str = Field(min_length=3, max_length=4000)


class TaskCreated(BaseModel):
    task_id: str
    status: Literal["queued"]


class TaskResult(BaseModel):
    task_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    task: str
    result: str | None = None
    error: str | None = None
    created_at: str
    updated_at: str


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def db_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with DB_LOCK, db_connection() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                task TEXT NOT NULL,
                status TEXT NOT NULL,
                result TEXT,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )"""
        )


@app.on_event("startup")
def startup() -> None:
    init_db()


def require_api_key(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("ASTRO_D4_API_KEY", "")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API authentication is not configured.",
        )
    scheme, _, supplied = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer API key is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def set_task(task_id: str, state: str, result: str | None = None,
             error: str | None = None) -> None:
    with DB_LOCK, db_connection() as conn:
        conn.execute(
            "UPDATE tasks SET status=?, result=?, error=?, updated_at=? WHERE task_id=?",
            (state, result, error, utc_now(), task_id),
        )


def execute_task(task_id: str, task: str) -> None:
    set_task(task_id, "running")
    try:
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError("ANTHROPIC_API_KEY is not configured.")
        client = anthropic.Anthropic()
        messages = [{"role": "user", "content": task}]
        output: list[str] = []

        for _ in range(MAX_STEPS):
            response = client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=SYSTEM,
                tools=tools.SCHEMAS,
                messages=messages,
            )
            messages.append({"role": "assistant", "content": response.content})
            for block in response.content:
                if getattr(block, "type", None) == "text" and block.text.strip():
                    output.append(block.text)
            if response.stop_reason != "tool_use":
                set_task(task_id, "succeeded", result="\n\n".join(output).strip())
                return

            tool_results = []
            for block in response.content:
                if getattr(block, "type", None) != "tool_use":
                    continue
                if block.name in tools.RISKY:
                    result, is_error = (
                        "This action requires interactive human approval and is disabled in API mode.",
                        True,
                    )
                else:
                    try:
                        result = tools.REGISTRY[block.name](**block.input)
                        is_error = False
                    except Exception as exc:
                        result, is_error = f"Tool error: {type(exc).__name__}: {exc}", True
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(result),
                    "is_error": is_error,
                })
            messages.append({"role": "user", "content": tool_results})
        raise RuntimeError(f"Task reached the {MAX_STEPS}-step execution limit.")
    except Exception as exc:
        set_task(task_id, "failed", error=f"{type(exc).__name__}: {exc}")
    finally:
        tools.close_browser()


@app.get("/health")
def health():
    return {"service": "astro-d4-api", "status": "ok", "version": "0.1.0"}


@app.post(
    "/v1/tasks",
    response_model=TaskCreated,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_api_key)],
)
def create_task(payload: TaskRequest):
    task_id = str(uuid.uuid4())
    now = utc_now()
    with DB_LOCK, db_connection() as conn:
        conn.execute(
            "INSERT INTO tasks(task_id, task, status, created_at, updated_at) VALUES(?,?,?,?,?)",
            (task_id, payload.task.strip(), "queued", now, now),
        )
    EXECUTOR.submit(execute_task, task_id, payload.task.strip())
    return TaskCreated(task_id=task_id, status="queued")


@app.get(
    "/v1/tasks/{task_id}",
    response_model=TaskResult,
    dependencies=[Depends(require_api_key)],
)
def get_task(task_id: str):
    try:
        uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Task not found.")
    with DB_LOCK, db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE task_id=?", (task_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return dict(row)


@app.get("/v1")
def api_index():
    return {
        "name": "Astro-D4 API",
        "version": "0.1.0",
        "endpoints": ["POST /v1/tasks", "GET /v1/tasks/{task_id}", "GET /health"],
        "docs": "/docs",
    }
