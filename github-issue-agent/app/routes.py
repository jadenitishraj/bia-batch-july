"""Receive quickly; schedule slower agent work after the HTTP response."""

import json
import secrets
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas import IssueEvent, Job
from app.security import verify_signature
from app.services.jobs import jobs, reserve_job
from app.services.workflow import process_issue

router = APIRouter()
bearer = HTTPBearer(auto_error=False)


def require_job_access(
    settings: Annotated[Settings, Depends(get_settings)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    if not credentials or not secrets.compare_digest(
        credentials.credentials, settings.webhook_secret.get_secret_value()
    ):
        raise HTTPException(401, "Use the webhook secret as a Bearer token to read jobs.")


@router.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]):
    return {
        "status": "ok", "agent_mode": settings.agent_mode,
        "github_write_enabled": settings.github_write_enabled,
    }


@router.post("/webhooks/github", status_code=202)
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_settings)],
    x_github_event: Annotated[str, Header()],
    x_github_delivery: Annotated[str, Header(min_length=1, max_length=200)],
    x_hub_signature_256: Annotated[str | None, Header()] = None,
):
    body = await request.body()
    if len(body) > 1_000_000:
        raise HTTPException(413, "Webhook payload is too large.")
    verify_signature(body, x_hub_signature_256, settings.webhook_secret.get_secret_value())

    if x_github_event == "ping":
        return {"status": "connected", "message": "GitHub webhook reached FastAPI."}
    if x_github_event != "issues":
        return {"status": "ignored", "reason": "Only issue events are supported."}
    try:
        data = json.loads(body)
        # Ignore labelled/assigned/closed events, including our own routing actions.
        if isinstance(data, dict) and data.get("action") not in (None, "opened"):
            return {"status": "ignored", "reason": "Only newly opened issues trigger the agent."}
        event = IssueEvent.model_validate(data)
    except (ValueError, ValidationError):
        raise HTTPException(422, "Expected an issue action, title, number, and repository.")
    if event.repository.full_name.lower() != settings.github_repository.lower():
        raise HTTPException(403, "This repository is not configured for this app.")

    job, created = reserve_job(x_github_delivery, event.issue.number, settings)
    if created:
        background_tasks.add_task(process_issue, job, event, settings)
    return {
        "status": "accepted" if created else "duplicate",
        "job_id": job.job_id, "status_url": f"/jobs/{job.job_id}",
    }


@router.get("/jobs/{job_id}", response_model=Job, dependencies=[Depends(require_job_access)])
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Job not found. Jobs are cleared when the server restarts.")
    return jobs[job_id]
