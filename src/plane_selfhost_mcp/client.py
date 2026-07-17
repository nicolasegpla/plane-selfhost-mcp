"""HTTP client for the self-hosted Plane REST API."""

from collections.abc import Iterable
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
        return self._coerce_list_payload(response.json())

    async def list_project_issues(self, project_id: str) -> list[dict[str, Any]]:
        response = await self._client.get(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/issues/"
        )
        response.raise_for_status()
        return self._coerce_list_payload(response.json())

    async def list_project_labels(self, project_id: str) -> list[dict[str, Any]]:
        response = await self._client.get(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/labels/"
        )
        response.raise_for_status()
        return self._coerce_list_payload(response.json())

    async def create_project_label(
        self,
        project_id: str,
        name: str,
        color: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name}
        if color is not None:
            body["color"] = color

        response = await self._client.post(
            f"/api/v1/workspaces/{self._config.workspace_slug}/projects/{project_id}/labels/",
            json=body,
        )
        response.raise_for_status()
        return response.json()

    async def create_issue(
        self,
        project_id: str,
        name: str,
        description_html: str | None = None,
        priority: str | None = None,
        state: str | None = None,
        labels: list[str] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"name": name}
        if description_html is not None:
            body["description_html"] = description_html
        if priority is not None:
            body["priority"] = priority
        if state is not None:
            body["state"] = state
        if labels is not None:
            body["labels"] = await self.resolve_label_ids(project_id, labels)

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
            body["labels"] = await self.resolve_label_ids(project_id, labels)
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
        return self._coerce_list_payload(response.json())

    async def resolve_label_ids(
        self, project_id: str, labels: Iterable[str]
    ) -> list[str]:
        requested_labels = list(labels)
        if not requested_labels:
            return []

        project_labels = await self.list_project_labels(project_id)
        labels_by_id = {
            str(label["id"]): str(label["id"])
            for label in project_labels
            if label.get("id") is not None
        }
        exact_name_matches = {
            str(label["name"]): str(label["id"])
            for label in project_labels
            if label.get("id") is not None and label.get("name") is not None
        }
        lowercase_name_matches: dict[str, list[tuple[str, str]]] = {}
        for label in project_labels:
            label_id = label.get("id")
            label_name = label.get("name")
            if label_id is None or label_name is None:
                continue
            lowercase_name_matches.setdefault(str(label_name).lower(), []).append(
                (str(label_name), str(label_id))
            )

        resolved_label_ids: list[str] = []
        for raw_label in requested_labels:
            if raw_label in labels_by_id:
                resolved_label_ids.append(labels_by_id[raw_label])
                continue
            if raw_label in exact_name_matches:
                resolved_label_ids.append(exact_name_matches[raw_label])
                continue

            casefold_matches = lowercase_name_matches.get(raw_label.lower(), [])
            if len(casefold_matches) == 1:
                resolved_label_ids.append(casefold_matches[0][1])
                continue
            if len(casefold_matches) > 1:
                matching_names = ", ".join(name for name, _ in casefold_matches)
                raise ValueError(
                    f"Label '{raw_label}' is ambiguous in project {project_id}. "
                    f"Matching labels: {matching_names}. Use a label UUID instead."
                )

            raise ValueError(
                f"Label '{raw_label}' does not exist in project {project_id}. "
                "Create it first with create_project_label or provide an existing label UUID."
            )

        return resolved_label_ids

    @staticmethod
    def _coerce_list_payload(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, dict) and "results" in payload:
            return payload["results"]
        if isinstance(payload, list):
            return payload
        return []
