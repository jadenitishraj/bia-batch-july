"""Pydantic models describe incoming GitHub data and the agent's answer."""

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["installation", "course_content", "billing", "access", "general"]


class Issue(BaseModel):
    number: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=256)
    body: str | None = Field(default=None, max_length=65536)


class Repository(BaseModel):
    full_name: str


class IssueEvent(BaseModel):
    action: str
    issue: Issue
    repository: Repository


class TriageResult(BaseModel):
    """The agent must choose a supported category and explain its decision."""

    category: Category
    summary: str = Field(min_length=1, max_length=500)
    reason: str = Field(min_length=1, max_length=500)


class Job(BaseModel):
    job_id: str
    delivery_id: str
    issue_number: int
    status: Literal["queued", "processing", "completed", "failed"] = "queued"
    mode: Literal["demo", "ai"]
    github_write_enabled: bool
    result: TriageResult | None = None
    team: str | None = None
    assignee: str | None = None
    github_actions: list[str] = Field(default_factory=list)
    error: str | None = None
