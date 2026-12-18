"""Typed, validated configuration: the one place that reads the environment.

Values come from real environment variables first, then from api/.env (local dev only).
On AWS there is no .env: ECS injects the same names from Parameter Store.

Field names map to env vars case-insensitively: `django_secret_key` <- DJANGO_SECRET_KEY.
Everything is validated once, at startup, and all problems are reported together.
"""

from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

# A comma-separated env value ("a,b") as a list. NoDecode stops pydantic-settings
# from expecting JSON for list fields, so the validator below can split instead.
CommaList = Annotated[list[str], NoDecode]


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",  # absolute, so it works from any working directory
        env_file_encoding="utf-8",
        extra="ignore",  # the environment holds plenty of unrelated variables
    )

    # ── Django core ─────────────────────────────────────────────────────────
    # Required, no default: a fallback secret key is as good as a leaked one.
    # SecretStr keeps it out of reprs, logs and tracebacks.
    # Django's generated keys are 50 chars; anything shorter is a placeholder or weak.
    django_secret_key: SecretStr = Field(min_length=50)
    # Off unless explicitly enabled. Accepts true/false, 1/0, yes/no.
    django_debug: bool = False
    # Empty is fine locally: with DEBUG on, Django allows localhost.
    django_allowed_hosts: CommaList = []

    # ── AWS / Bedrock ───────────────────────────────────────────────────────
    # Local dev only. Unset on AWS, where boto3 falls back to the task role.
    aws_profile: str | None = None
    bedrock_region: str = "us-east-1"
    # Required: must match the model the IAM policy grants (both come from Terraform).
    bedrock_chat_model_id: str = Field(min_length=1)
    chat_max_tokens: int = Field(1024, ge=1, le=8192)

    # ── Cognito ─────────────────────────────────────────────────────────────
    cognito_region: str = "us-east-1"
    cognito_user_pool_id: str = Field(min_length=1)
    cognito_app_client_ids: CommaList = Field(min_length=1)

    @model_validator(mode="after")
    def no_unfilled_placeholders(self):
        """Reject values copied unchanged from .env.example, e.g. <cognito-user-pool-id>."""
        unfilled = []
        for name in type(self).model_fields:
            value = getattr(self, name)
            if isinstance(value, SecretStr):
                value = value.get_secret_value()
            values = value if isinstance(value, list) else [value]
            if any(isinstance(v, str) and v.startswith("<") and v.endswith(">") for v in values):
                unfilled.append(name.upper())
        if unfilled:
            raise ValueError(f"unfilled .env.example placeholder in: {', '.join(unfilled)}")
        return self

    @field_validator("django_allowed_hosts", "cognito_app_client_ids", mode="before")
    @classmethod
    def split_commas(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value
