"""Unit tests for the Plane MCP client and config."""

import json

import pytest
import respx
from httpx import Response

from plane_selfhost_mcp.client import PlaneClient
from plane_selfhost_mcp.config import Config, load_config


class TestConfig:
    def test_load_config_success(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PLANE_BASE_URL", "https://plane.example.com")
        monkeypatch.setenv("PLANE_API_KEY", "plane_api_test")
        monkeypatch.setenv("PLANE_WORKSPACE_SLUG", "my-workspace")

        cfg = load_config()
        assert cfg == Config(
            base_url="https://plane.example.com",
            api_key="plane_api_test",
            workspace_slug="my-workspace",
        )

    def test_load_config_strips_trailing_slash(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("PLANE_BASE_URL", "https://plane.example.com/")
        monkeypatch.setenv("PLANE_API_KEY", "plane_api_test")
        monkeypatch.setenv("PLANE_WORKSPACE_SLUG", "my-workspace")

        cfg = load_config()
        assert cfg.base_url == "https://plane.example.com"

    def test_load_config_from_dotenv(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        for key in ("PLANE_BASE_URL", "PLANE_API_KEY", "PLANE_WORKSPACE_SLUG"):
            monkeypatch.delenv(key, raising=False)
        monkeypatch.chdir(tmp_path)
        tmp_path.joinpath(".env").write_text(
            "PLANE_BASE_URL=https://plane.example.com\n"
            "PLANE_API_KEY=plane_api_from_dotenv\n"
            "PLANE_WORKSPACE_SLUG=dotenv-workspace\n",
            encoding="utf-8",
        )

        cfg = load_config()

        assert cfg == Config(
            base_url="https://plane.example.com",
            api_key="plane_api_from_dotenv",
            workspace_slug="dotenv-workspace",
        )

    def test_load_config_prefers_process_env_over_dotenv(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        monkeypatch.chdir(tmp_path)
        tmp_path.joinpath(".env").write_text(
            "PLANE_BASE_URL=https://plane-from-dotenv.example.com\n"
            "PLANE_API_KEY=plane_api_from_dotenv\n"
            "PLANE_WORKSPACE_SLUG=dotenv-workspace\n",
            encoding="utf-8",
        )
        monkeypatch.setenv("PLANE_BASE_URL", "https://plane-from-env.example.com")
        monkeypatch.setenv("PLANE_API_KEY", "plane_api_from_env")
        monkeypatch.setenv("PLANE_WORKSPACE_SLUG", "env-workspace")

        cfg = load_config()

        assert cfg == Config(
            base_url="https://plane-from-env.example.com",
            api_key="plane_api_from_env",
            workspace_slug="env-workspace",
        )

    def test_load_config_missing_variables(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        for key in ("PLANE_BASE_URL", "PLANE_API_KEY", "PLANE_WORKSPACE_SLUG"):
            monkeypatch.delenv(key, raising=False)
        monkeypatch.chdir(tmp_path)

        with pytest.raises(RuntimeError) as exc_info:
            load_config()

        message = str(exc_info.value)
        assert "PLANE_BASE_URL" in message
        assert "PLANE_API_KEY" in message
        assert "PLANE_WORKSPACE_SLUG" in message


class TestClient:
    @pytest.fixture
    def config(self) -> Config:
        return Config(
            base_url="https://plane.example.com",
            api_key="plane_api_test",
            workspace_slug="my-workspace",
        )

    @respx.mock
    async def test_get_user_me(self, config: Config) -> None:
        route = respx.get("https://plane.example.com/api/v1/users/me/").mock(
            return_value=Response(200, json={"id": "user-1", "email": "test@example.com"})
        )

        client = PlaneClient(config)
        try:
            result = await client.get_user_me()
        finally:
            await client.close()

        assert result["id"] == "user-1"
        assert route.called
        request = route.calls.last.request
        assert request.headers["X-API-Key"] == "plane_api_test"
        assert "plane-selfhost-mcp" in request.headers["User-Agent"]

    @respx.mock
    async def test_list_projects(self, config: Config) -> None:
        route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/"
        ).mock(return_value=Response(200, json={"results": [{"id": "proj-1", "name": "Alpha"}]}))

        client = PlaneClient(config)
        try:
            result = await client.list_projects()
        finally:
            await client.close()

        assert result == [{"id": "proj-1", "name": "Alpha"}]
        assert route.called

    @respx.mock
    async def test_list_project_issues(self, config: Config) -> None:
        route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/issues/"
        ).mock(return_value=Response(200, json={"results": [{"id": "iss-1", "name": "Bug"}]}))

        client = PlaneClient(config)
        try:
            result = await client.list_project_issues("proj-1")
        finally:
            await client.close()

        assert result == [{"id": "iss-1", "name": "Bug"}]
        assert route.called

    @respx.mock
    async def test_list_project_labels(self, config: Config) -> None:
        route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/labels/"
        ).mock(return_value=Response(200, json={"results": [{"id": "label-1", "name": "Bug"}]}))

        client = PlaneClient(config)
        try:
            result = await client.list_project_labels("proj-1")
        finally:
            await client.close()

        assert result == [{"id": "label-1", "name": "Bug"}]
        assert route.called

    @respx.mock
    async def test_create_project_label(self, config: Config) -> None:
        route = respx.post(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/labels/"
        ).mock(
            return_value=Response(
                201, json={"id": "label-1", "name": "Backend", "color": "#4F46E5"}
            )
        )

        client = PlaneClient(config)
        try:
            result = await client.create_project_label(
                project_id="proj-1", name="Backend", color="#4F46E5"
            )
        finally:
            await client.close()

        assert result["id"] == "label-1"
        assert route.called
        assert json.loads(route.calls.last.request.content) == {
            "name": "Backend",
            "color": "#4F46E5",
        }

    @respx.mock
    async def test_create_issue(self, config: Config) -> None:
        labels_route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/labels/"
        ).mock(
            return_value=Response(
                200,
                json={
                    "results": [
                        {"id": "label-1", "name": "Bug"},
                        {"id": "label-2", "name": "Backend"},
                    ]
                },
            )
        )
        route = respx.post(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/issues/"
        ).mock(return_value=Response(201, json={"id": "iss-new", "name": "New issue"}))

        client = PlaneClient(config)
        try:
            result = await client.create_issue(
                project_id="proj-1",
                name="New issue",
                description_html="<p>Details</p>",
                priority="high",
                labels=["Bug", "label-2"],
            )
        finally:
            await client.close()

        assert result["id"] == "iss-new"
        assert route.called
        assert labels_route.called
        assert json.loads(route.calls.last.request.content) == {
            "name": "New issue",
            "description_html": "<p>Details</p>",
            "priority": "high",
            "labels": ["label-1", "label-2"],
        }

    @respx.mock
    async def test_update_issue(self, config: Config) -> None:
        labels_route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/labels/"
        ).mock(return_value=Response(200, json={"results": [{"id": "label-1", "name": "Bug"}]}))
        route = respx.patch(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/issues/iss-1/"
        ).mock(return_value=Response(200, json={"id": "iss-1", "name": "Updated"}))

        client = PlaneClient(config)
        try:
            result = await client.update_issue(
                project_id="proj-1",
                issue_id="iss-1",
                name="Updated",
                priority="low",
                labels=["bug"],
            )
        finally:
            await client.close()

        assert result["name"] == "Updated"
        assert route.called
        assert labels_route.called
        assert json.loads(route.calls.last.request.content) == {
            "name": "Updated",
            "priority": "low",
            "labels": ["label-1"],
        }

    @respx.mock
    async def test_update_issue_rejects_unknown_label_name(self, config: Config) -> None:
        labels_route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/labels/"
        ).mock(return_value=Response(200, json={"results": [{"id": "label-1", "name": "Bug"}]}))
        route = respx.patch(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/issues/iss-1/"
        ).mock(return_value=Response(200, json={"id": "iss-1", "name": "Updated"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(ValueError) as exc_info:
                await client.update_issue(
                    project_id="proj-1",
                    issue_id="iss-1",
                    labels=["Missing"],
                )
        finally:
            await client.close()

        assert labels_route.called
        assert not route.called
        assert str(exc_info.value) == (
            "Label 'Missing' does not exist in project proj-1. "
            "Create it first with create_project_label or provide an existing label UUID."
        )

    @respx.mock
    async def test_resolve_label_ids_rejects_ambiguous_case_insensitive_match(
        self, config: Config
    ) -> None:
        labels_route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/labels/"
        ).mock(
            return_value=Response(
                200,
                json={
                    "results": [
                        {"id": "label-1", "name": "Bug"},
                        {"id": "label-2", "name": "BUG"},
                    ]
                },
            )
        )

        client = PlaneClient(config)
        try:
            with pytest.raises(ValueError) as exc_info:
                await client.resolve_label_ids("proj-1", ["bug"])
        finally:
            await client.close()

        assert labels_route.called
        assert str(exc_info.value) == (
            "Label 'bug' is ambiguous in project proj-1. Matching labels: Bug, BUG. "
            "Use a label UUID instead."
        )

    @respx.mock
    async def test_add_issue_comment(self, config: Config) -> None:
        route = respx.post(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/issues/iss-1/comments/"
        ).mock(return_value=Response(201, json={"id": "comment-1"}))

        client = PlaneClient(config)
        try:
            result = await client.add_issue_comment("proj-1", "iss-1", "<p>Nice work</p>")
        finally:
            await client.close()

        assert result["id"] == "comment-1"
        assert route.called

    @respx.mock
    async def test_list_states(self, config: Config) -> None:
        route = respx.get(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/states/"
        ).mock(return_value=Response(200, json={"results": [{"id": "st-1", "name": "Todo"}]}))

        client = PlaneClient(config)
        try:
            result = await client.list_states("proj-1")
        finally:
            await client.close()

        assert result == [{"id": "st-1", "name": "Todo"}]
        assert route.called
