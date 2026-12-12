"""Read configuration from this project's .env file, never from source code."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_SECRET = "classroom-demo-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )

    agent_mode: Literal["demo", "ai"] = "demo"
    webhook_secret: SecretStr = SecretStr(DEMO_SECRET)
    github_repository: str = "classroom/demo"
    github_write_enabled: bool = False
    github_token: SecretStr = SecretStr("")
    google_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    technical_support_assignee: str = ""
    teaching_assignee: str = ""
    accounts_assignee: str = ""
    student_support_assignee: str = ""

    @model_validator(mode="after")
    def check_setup(self):
        if not self.webhook_secret.get_secret_value():
            raise ValueError("WEBHOOK_SECRET cannot be empty.")
        if self.agent_mode == "ai" and not self.google_api_key.get_secret_value():
            raise ValueError("Set GOOGLE_API_KEY to use AGENT_MODE=ai.")
        if self.github_write_enabled:
            if not self.github_token.get_secret_value():
                raise ValueError("Set GITHUB_TOKEN before enabling GitHub writes.")
            if self.webhook_secret.get_secret_value() == DEMO_SECRET:
                raise ValueError("Replace the demo WEBHOOK_SECRET before enabling writes.")
            if self.github_repository == "classroom/demo":
                raise ValueError("Set GITHUB_REPOSITORY to your owner/repository.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
