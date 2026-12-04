"""GitHub API calls. The agent never receives GitHub credentials."""

import html
import httpx

from app.config import Settings
from app.schemas import IssueEvent, TriageResult

API_URL = "https://api.github.com"


def safe_text(text: str) -> str:
    # Avoid accidental GitHub mentions or embedded HTML from generated text.
    return html.escape(text).replace("@", "＠").replace("\n", " ")


def publish_triage(
    event: IssueEvent, result: TriageResult, team: dict, settings: Settings
) -> list[str]:
    repository = settings.github_repository  # Never follow a URL supplied by an issue.
    issue_path = f"/repos/{repository}/issues/{event.issue.number}"
    actions = []
    headers = {
        "Authorization": f"Bearer {settings.github_token.get_secret_value()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    }
    with httpx.Client(base_url=API_URL, headers=headers, timeout=15) as client:
        # Create the team label if it is missing. GitHub returns 422 if it exists.
        response = client.post(f"/repos/{repository}/labels", json={
            "name": team["label"], "color": "2563EB",
            "description": f"Route to {team['name']}",
        })
        if response.status_code == 422:
            errors = response.json().get("errors", [])
            if not any(error.get("code") == "already_exists" for error in errors):
                response.raise_for_status()
        else:
            response.raise_for_status()

        response = client.post(f"{issue_path}/labels", json={"labels": [team["label"]]})
        response.raise_for_status()
        actions.append(f"Added {team['label']} label")

        if team["assignee"]:
            response = client.post(f"{issue_path}/assignees", json={
                "assignees": [team["assignee"]]
            })
            response.raise_for_status()
            assigned = {person["login"].lower() for person in response.json()["assignees"]}
            if team["assignee"].lower() not in assigned:
                raise ValueError("Configured GitHub username is not assignable to this issue.")
            actions.append(f"Assigned {team['assignee']}")

        # Post last, after routing succeeds, so the comment describes completed actions.
        assignee = team["assignee"] or "Not configured; routed by team label"
        source = "AI classification" if settings.agent_mode == "ai" else "Demo keyword rules (not AI)"
        comment = (
            f"### Issue triage\n\n"
            f"**Summary:** {safe_text(result.summary)}\n\n"
            f"**Category:** {result.category}\n\n"
            f"**Responsible team:** {team['name']}\n\n"
            f"**Assignee:** {safe_text(assignee)}\n\n"
            f"**Reason:** {safe_text(result.reason)}\n\n"
            f"_Generated using {source}. Please check the routing._"
        )
        response = client.post(f"{issue_path}/comments", json={"body": comment})
        response.raise_for_status()
        actions.append("Posted triage comment")
    return actions
