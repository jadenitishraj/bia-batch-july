"""In-memory job tracking for ONE classroom server process."""

from threading import Lock
from uuid import uuid4

from app.config import Settings
from app.schemas import Job

jobs: dict[str, Job] = {}
delivery_jobs: dict[str, str] = {}
lock = Lock()


def reserve_job(delivery_id: str, issue_number: int, settings: Settings) -> tuple[Job, bool]:
    """Skip queued/completed deliveries; a failed delivery may be retried."""
    with lock:
        if delivery_id in delivery_jobs:
            job = jobs[delivery_jobs[delivery_id]]
            if job.status == "failed":
                job.status = "queued"
                job.error = None
                job.github_actions = []
                return job, True
            return job, False
        job = Job(
            job_id=str(uuid4()), delivery_id=delivery_id, issue_number=issue_number,
            mode=settings.agent_mode, github_write_enabled=settings.github_write_enabled,
        )
        jobs[job.job_id] = job
        delivery_jobs[delivery_id] = job.job_id
        return job, True
