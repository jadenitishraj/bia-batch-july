"""Business rules live here: a category maps to a team and optional person."""

from app.config import Settings
from app.schemas import Category

# The agent chooses a category. Python controls the team and GitHub destination.
TEAM_ROUTES = {
    "installation": ("Technical Support", "technical-support", "technical_support_assignee"),
    "course_content": ("Teaching Team", "teaching", "teaching_assignee"),
    "billing": ("Accounts Team", "accounts", "accounts_assignee"),
    "access": ("Student Support", "student-support", "student_support_assignee"),
    "general": ("Student Support", "student-support", "student_support_assignee"),
}


def route_to_team(category: Category, settings: Settings) -> dict:
    name, slug, assignee_setting = TEAM_ROUTES[category]
    return {
        "name": name,
        "label": f"team:{slug}",
        "assignee": getattr(settings, assignee_setting).strip() or None,
    }
