"""Change these few settings for your classroom."""
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPOSITORY = PROJECT.parent
DATABASE = Path(os.getenv("EASY_DATABASE", PROJECT / ".local/easy.sqlite3"))
GOOGLE_TOKEN = Path(os.getenv("EASY_GOOGLE_TOKEN", REPOSITORY / "live-student-support-dashboard/.local/google-automation-token.json"))
GEMINI_ENV = REPOSITORY / "github-issue-agent/.env"
CALENDAR = "primary"
SUBJECT_WORD = "BIA"
POLL_SECONDS = 15
TIMEZONE = "Asia/Kolkata"
