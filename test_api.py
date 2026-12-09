"""Focused tests for API authentication and task persistence."""
import pytest
from fastapi import HTTPException

import api


def test_api_key_is_required(monkeypatch):
    monkeypatch.setenv("ASTRO_D4_API_KEY", "test-secret")
    with pytest.raises(HTTPException) as exc:
        api.require_api_key("Bearer wrong-secret")
    assert exc.value.status_code == 401


def test_api_key_accepts_valid_bearer_token(monkeypatch):
    monkeypatch.setenv("ASTRO_D4_API_KEY", "test-secret")
    assert api.require_api_key("Bearer test-secret") is None


def test_api_fails_closed_when_key_is_not_configured(monkeypatch):
    monkeypatch.delenv("ASTRO_D4_API_KEY", raising=False)
    with pytest.raises(HTTPException) as exc:
        api.require_api_key("Bearer anything")
    assert exc.value.status_code == 503


def test_task_is_persisted_and_retrievable(tmp_path, monkeypatch):
    class NoopExecutor:
        def submit(self, *args, **kwargs):
            return None

    monkeypatch.setattr(api, "DB_PATH", tmp_path / "tasks.sqlite3")
    monkeypatch.setattr(api, "EXECUTOR", NoopExecutor())
    api.init_db()

    created = api.create_task(api.TaskRequest(task="Summarize a public page"))
    fetched = api.get_task(created.task_id)

    assert fetched["task_id"] == created.task_id
    assert fetched["status"] == "queued"
    assert fetched["task"] == "Summarize a public page"


def test_invalid_task_id_returns_not_found():
    with pytest.raises(HTTPException) as exc:
        api.get_task("not-a-uuid")
    assert exc.value.status_code == 404
