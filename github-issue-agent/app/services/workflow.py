"""The complete workflow, kept separate from the webhook handler."""

import logging

from app.agents.triage import classify_issue
from app.config import Settings
from app.schemas import IssueEvent, Job
from app.services.github import publish_triage
from app.teams import route_to_team

logger = logging.getLogger(__name__)


def process_issue(job: Job, event: IssueEvent, settings: Settings) -> None:
    job.status = "processing"
    try:
        # Step 1: let the agent understand the text.
        job.result = classify_issue(event.issue, settings)

        # Step 2: use fixed business rules to choose a team and optional user.
        team = route_to_team(job.result.category, settings)
        job.team = team["name"]
        job.assignee = team["assignee"]

        # Step 3: write to GitHub only when explicitly enabled in .env.
        if settings.github_write_enabled:
            job.github_actions = publish_triage(event, job.result, team, settings)
        else:
            job.github_actions = ["Preview only: nothing was changed on GitHub."]
        job.status = "completed"
    except Exception as error:
        job.status = "failed"
        # Do not expose provider responses, issue bodies, tokens, or stack traces.
        job.error = "Processing failed. Check model access, GitHub permissions, and team usernames."
        logger.error("Job %s failed (%s)", job.job_id, type(error).__name__)
