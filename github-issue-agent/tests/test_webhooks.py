"""Behaviour checks: signed requests, ignored events, routing, and failures."""

import hashlib
import hmac
import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.services import workflow
from app.services.jobs import delivery_jobs, jobs

SECRET = "test-secret-only"


@pytest.fixture
def client():
    settings = Settings(_env_file=None, webhook_secret=SECRET)
    app.dependency_overrides[get_settings] = lambda: settings
    jobs.clear()
    delivery_jobs.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def send(client, payload, *, delivery=None, event="issues", secret=SECRET):
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return client.post("/webhooks/github", content=body, headers={
        "Content-Type": "application/json",
        "X-GitHub-Event": event,
        "X-GitHub-Delivery": delivery or str(uuid4()),
        "X-Hub-Signature-256": signature,
    })


def read_job(client, receipt):
    return client.get(receipt["status_url"], headers={"Authorization": f"Bearer {SECRET}"})


@pytest.fixture
def issue():
    path = Path(__file__).resolve().parents[1] / "examples" / "installation.json"
    return json.loads(path.read_text())


@pytest.mark.parametrize("example,team", [
    ("installation", "Technical Support"),
    ("billing", "Accounts Team"),
    ("course-content", "Teaching Team"),
    ("access", "Student Support"),
])
def test_event_completes_and_routes_without_github_writes(client, example, team):
    path = Path(__file__).resolve().parents[1] / "examples" / f"{example}.json"
    response = send(client, json.loads(path.read_text()))
    assert response.status_code == 202
    job = read_job(client, response.json()).json()
    assert job["status"] == "completed"
    assert job["team"] == team
    assert job["mode"] == "demo"
    assert job["github_actions"] == ["Preview only: nothing was changed on GitHub."]


def test_duplicate_delivery_reuses_job(client, issue):
    first = send(client, issue, delivery="same-event").json()
    second = send(client, issue, delivery="same-event").json()
    assert second["status"] == "duplicate"
    assert second["job_id"] == first["job_id"]
    assert len(jobs) == 1


def test_bad_signature_is_rejected(client, issue):
    assert send(client, issue, secret="wrong-secret").status_code == 401
    assert jobs == {}


def test_invalid_signature_characters_do_not_crash(client):
    response = client.post("/webhooks/github", content=b"{}", headers={
        "X-GitHub-Event": "issues", "X-GitHub-Delivery": "bad-signature",
        "X-Hub-Signature-256": "invalid",
    })
    assert response.status_code == 401


def test_missing_issue_title_is_rejected(client, issue):
    del issue["issue"]["title"]
    assert send(client, issue).status_code == 422
    assert jobs == {}


def test_other_repository_is_rejected(client, issue):
    issue["repository"]["full_name"] = "someone/else"
    assert send(client, issue).status_code == 403


def test_our_label_actions_do_not_trigger_another_run(client, issue):
    issue["action"] = "labeled"
    response = send(client, issue)
    assert response.json()["status"] == "ignored"
    assert jobs == {}


def test_ping_and_other_event_types_are_acknowledged(client):
    assert send(client, {}, event="ping").json()["status"] == "connected"
    assert send(client, {}, event="issue_comment").json()["status"] == "ignored"
    assert jobs == {}


def test_job_results_require_authorization(client, issue):
    receipt = send(client, issue).json()
    assert client.get(receipt["status_url"]).status_code == 401
    assert read_job(client, receipt).status_code == 200


def test_failure_is_visible_and_redelivery_can_retry(client, issue, monkeypatch):
    classify = workflow.classify_issue

    def fail(*args):
        raise RuntimeError("private-provider-detail")

    monkeypatch.setattr(workflow, "classify_issue", fail)
    receipt = send(client, issue, delivery="retry-me").json()
    result = read_job(client, receipt)
    assert result.json()["status"] == "failed"
    assert "private-provider-detail" not in result.text
    monkeypatch.setattr(workflow, "classify_issue", classify)
    retry = send(client, issue, delivery="retry-me").json()
    assert retry["job_id"] == receipt["job_id"]
    assert read_job(client, retry).json()["status"] == "completed"


def test_enabling_writes_requires_explicit_configuration():
    with pytest.raises(ValueError):
        Settings(_env_file=None, github_write_enabled=True)
