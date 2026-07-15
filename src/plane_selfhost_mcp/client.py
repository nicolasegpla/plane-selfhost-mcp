"""HTTP client for the self-hosted Plane REST API."""

from typing import Any

import httpx

from plane_selfhost_mcp.config import Config

USER_AGENT = "plane-selfhost-mcp/0.1.0 (python-httpx)"


class PlaneClient:
    """Thin async client that talks to a self-hosted Plane instance.

    Authentication uses the ``X-API-Key`` header, which is the only scheme
    that works reliably on certain self-hosted Plane builds.
    """

    def __init__(self, config: Config) -> None:
        self._config = config
        self._client = httpx.AsyncClient(
            base_url=config.base_url,
            headers={
                "X-API-Key": config.api_key,
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
            timeout=httpx.Timeout(30.0),
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_user_me(self) -> dict[str, Any]:
        response = await self._client.get("/api/v1/users/me/")
        response.raise_for_status()
        return response.json()

    async def list_projects(self) -> list[dict[str, Any]]:
        response = await self._client.get(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/"
        )
        response.raise_for_status()
        payload = response.json()
        # Plane returns { results: [...], ... } for paginated resources.
        if isinstance(payload, dict) and "results" in payload:
            return payload["results"]
        if isinstance(payload, list):
            return payload
        return []

    async def list_project_issues(self, project_id: str) -> list[dict[str, Any]]:
        response = await self._client.get(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/issues/"
        )
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and "results" in payload:
            return payload["results"]
        if isinstance(payload, list):
            return payload
        return []

    async def create_issue(
        self,
        project_id: str,
        name: str,
        description_html: str | None = None,
        priority: str | None = None,
        state: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name}
        if description_html is not None:
            body["description_html"] = description_html
        if priority is not None:
            body["priority"] = priority
        if state is not None:
            body["state"] = state

        response = await self._client.post(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/issues/",
            json=body,
        )
        response.raise_for_status()
        return response.json()

    async def update_issue(
        self,
        project_id: str,
        issue_id: str,
        name: str | None = None,
        description_html: str | None = None,
        priority: str | None = None,
        state: str | None = None,
        labels: list[str] | None = None,
        assignees: list[str] | None = None,
        target_date: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if name is not None:
            body["name"] = name
        if description_html is not None:
            body["description_html"] = description_html
        if priority is not None:
            body["priority"] = priority
        if state is not None:
            body["state"] = state
        if labels is not None:
            body["labels"] = labels
        if assignees is not None:
            body["assignees"] = assignees
        if target_date is not None:
            body["target_date"] = target_date

        response = await self._client.patch(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/issues/{issue_id}/",
            json=body,
        )
        response.raise_for_status()
        return response.json()

    async def add_issue_comment(
        self,
        project_id: str,
        issue_id: str,
        comment_html: str,
    ) -> dict[str, Any]:
        response = await self._client.post(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/issues/{issue_id}/comments/",
            json={"comment_html": comment_html},
        )
        response.raise_for_status()
        return response.json()

    async def list_states(self, project_id: str) -> list[dict[str, Any]]:
        response = await self._client.get(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/states/"
        )
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and "results" in payload:
            return payload["results"]
        if isinstance(payload, list):
            return payload
        return []
