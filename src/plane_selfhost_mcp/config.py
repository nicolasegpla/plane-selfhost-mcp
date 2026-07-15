"""Configuration loaded from environment variables."""

import os
from dataclasses import dataclass

from dotenv import find_dotenv, load_dotenv


@dataclass(frozen=True)
class Config:
    base_url: str
    api_key: str
    workspace_slug: str


def load_config() -> Config:
    """Load configuration from environment variables.

    Raises:
        RuntimeError: if any required environment variable is missing.
    """
    load_dotenv(find_dotenv(usecwd=True), override=False)

    missing: list[str] = []

    base_url = os.environ.get("PLANE_BASE_URL", "").rstrip("/")
    if not base_url:
        missing.append("PLANE_BASE_URL")

    api_key = os.environ.get("PLANE_API_KEY", "")
    if not api_key:
        missing.append("PLANE_API_KEY")

    workspace_slug = os.environ.get("PLANE_WORKSPACE_SLUG", "")
    if not workspace_slug:
        missing.append("PLANE_WORKSPACE_SLUG")

    if missing:
        raise RuntimeError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + ". Please set PLANE_BASE_URL, PLANE_API_KEY and PLANE_WORKSPACE_SLUG."
        )

    return Config(
        base_url=base_url,
        api_key=api_key,
        workspace_slug=workspace_slug,
    )
