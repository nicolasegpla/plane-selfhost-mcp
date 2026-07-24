"""Unit tests for the Plane MCP client and config."""

import json

import pytest
import respx
from httpx import HTTPStatusError, Response
from mcp.types import CallToolRequest, CallToolRequestParams, ListToolsRequest

from plane_selfhost_mcp.client import PlaneClient
from plane_selfhost_mcp.config import Config, load_config
from plane_selfhost_mcp.server import create_mcp_server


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
    async def test_list_project_pages(self, config: Config) -> None:
        route = respx.get(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/"
        ).mock(return_value=Response(200, json={"results": [{"id": "page-1", "name": "Spec"}]}))

        client = PlaneClient(config)
        try:
            result = await client.list_project_pages(
                project_id="proj-1",
                type="private",
                search="spec",
                per_page=50,
                cursor="cursor-1",
            )
        finally:
            await client.close()

        assert result == [{"id": "page-1", "name": "Spec"}]
        assert route.called
        assert dict(route.calls.last.request.url.params) == {
            "type": "private",
            "search": "spec",
            "per_page": "50",
            "cursor": "cursor-1",
        }

    @respx.mock
    async def test_list_project_pages_404_has_page_api_diagnostic(
        self, config: Config
    ) -> None:
        respx.get(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/"
        ).mock(return_value=Response(404, json={"detail": "Not found"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(HTTPStatusError) as exc_info:
                await client.list_project_pages(project_id="proj-1")
        finally:
            await client.close()

        message = str(exc_info.value)
        assert "Plane project pages API returned 404" in message
        assert "list_project_pages" in message
        assert "self-hosted project pages route under /api/workspaces/" in message
        assert "projects.pages:read" in message
        assert "plane_api_test" not in message

    @respx.mock
    async def test_list_project_pages_401_has_page_auth_diagnostic(
        self, config: Config
    ) -> None:
        respx.get(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/"
        ).mock(return_value=Response(401, json={"detail": "Unauthorized"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(HTTPStatusError) as exc_info:
                await client.list_project_pages(project_id="proj-1")
        finally:
            await client.close()

        message = str(exc_info.value)
        assert "Plane project pages API returned 401" in message
        assert "list_project_pages" in message
        assert "route exists" in message
        assert "rejected the current X-API-Key authentication" in message
        assert "session, JWT, cookie auth" in message
        assert "Required scope: projects.pages:read" in message
        assert "plane_api_test" not in message

    @respx.mock
    async def test_create_project_page(self, config: Config) -> None:
        route = respx.post(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/"
        ).mock(return_value=Response(201, json={"id": "page-1", "name": "Spec"}))

        client = PlaneClient(config)
        try:
            result = await client.create_project_page(
                project_id="proj-1",
                name="Spec",
                description_html="<p>Details</p>",
                access=0,
                color="#4F46E5",
                is_locked=True,
            )
        finally:
            await client.close()

        assert result == {"id": "page-1", "name": "Spec"}
        assert route.called
        assert json.loads(route.calls.last.request.content) == {
            "name": "Spec",
            "description_html": "<p>Details</p>",
            "access": 0,
            "color": "#4F46E5",
            "is_locked": True,
        }

    @respx.mock
    async def test_create_project_page_404_has_page_api_diagnostic(
        self, config: Config
    ) -> None:
        respx.post(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/"
        ).mock(return_value=Response(404, json={"detail": "Not found"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(HTTPStatusError) as exc_info:
                await client.create_project_page(project_id="proj-1", name="Spec")
        finally:
            await client.close()

        message = str(exc_info.value)
        assert "Plane project pages API returned 404" in message
        assert "create_project_page" in message
        assert "API key lacks projects.pages:write" in message
        assert "plane_api_test" not in message

    @respx.mock
    async def test_create_project_page_401_has_page_auth_diagnostic(
        self, config: Config
    ) -> None:
        respx.post(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/"
        ).mock(return_value=Response(401, json={"detail": "Unauthorized"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(HTTPStatusError) as exc_info:
                await client.create_project_page(project_id="proj-1", name="Spec")
        finally:
            await client.close()

        message = str(exc_info.value)
        assert "Plane project pages API returned 401" in message
        assert "create_project_page" in message
        assert "route exists" in message
        assert "rejected the current X-API-Key authentication" in message
        assert "session, JWT, cookie auth" in message
        assert "Required scope: projects.pages:write" in message
        assert "plane_api_test" not in message

    @respx.mock
    async def test_update_project_page(self, config: Config) -> None:
        route = respx.patch(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/page-1/"
        ).mock(return_value=Response(200, json={"id": "page-1", "name": "Updated"}))

        client = PlaneClient(config)
        try:
            result = await client.update_project_page(
                project_id="proj-1",
                page_id="page-1",
                name="Updated",
                description_html="<p>Updated</p>",
                access=0,
                color="#111827",
                is_locked=False,
            )
        finally:
            await client.close()

        assert result == {"id": "page-1", "name": "Updated"}
        assert route.called
        assert route.calls.last.request.method == "PATCH"
        assert json.loads(route.calls.last.request.content) == {
            "name": "Updated",
            "description_html": "<p>Updated</p>",
            "access": 0,
            "color": "#111827",
            "is_locked": False,
        }

    @respx.mock
    async def test_update_project_page_404_has_page_api_diagnostic(
        self, config: Config
    ) -> None:
        respx.patch(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/page-1/"
        ).mock(return_value=Response(404, json={"detail": "Not found"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(HTTPStatusError) as exc_info:
                await client.update_project_page(project_id="proj-1", page_id="page-1")
        finally:
            await client.close()

        message = str(exc_info.value)
        assert "Plane project pages API returned 404" in message
        assert "update_project_page" in message
        assert "API key lacks projects.pages:write" in message
        assert "plane_api_test" not in message

    @respx.mock
    async def test_update_project_page_401_has_page_auth_diagnostic(
        self, config: Config
    ) -> None:
        respx.patch(
            "https://plane.example.com/api/workspaces/my-workspace/projects/proj-1/pages/page-1/"
        ).mock(return_value=Response(401, json={"detail": "Unauthorized"}))

        client = PlaneClient(config)
        try:
            with pytest.raises(HTTPStatusError) as exc_info:
                await client.update_project_page(project_id="proj-1", page_id="page-1")
        finally:
            await client.close()

        message = str(exc_info.value)
        assert "Plane project pages API returned 401" in message
        assert "update_project_page" in message
        assert "route exists" in message
        assert "rejected the current X-API-Key authentication" in message
        assert "session, JWT, cookie auth" in message
        assert "Required scope: projects.pages:write" in message
        assert "plane_api_test" not in message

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
    async def test_set_issue_parent(self, config: Config) -> None:
        route = respx.patch(
            "https://plane.example.com/api/v1/workspaces/my-workspace/projects/proj-1/work-items/child-1/"
        ).mock(return_value=Response(200, json={"id": "child-1", "parent": "parent-1"}))

        client = PlaneClient(config)
        try:
            result = await client.set_issue_parent(
                project_id="proj-1",
                child_issue_id="child-1",
                parent_issue_id="parent-1",
            )
        finally:
            await client.close()

        assert result == {"id": "child-1", "parent": "parent-1"}
        assert route.called
        assert route.calls.last.request.method == "PATCH"
        assert json.loads(route.calls.last.request.content) == {"parent": "parent-1"}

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


class TestServer:
    async def test_page_tool_schemas(self) -> None:
        server = create_mcp_server(_FakePlaneClient())

        result = await server.request_handlers[ListToolsRequest](ListToolsRequest())

        tools = {tool.name: tool for tool in result.root.tools}
        assert tools["list_project_pages"].inputSchema == {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "Plane project UUID or identifier.",
                },
                "type": {
                    "type": "string",
                    "enum": ["all", "public", "private", "shared", "archived"],
                    "description": "Optional page visibility filter.",
                },
                "search": {
                    "type": "string",
                    "description": "Optional search query.",
                },
                "per_page": {
                    "type": "integer",
                    "maximum": 100,
                    "description": "Optional page size. Plane documents a maximum of 100.",
                },
                "cursor": {
                    "type": "string",
                    "description": "Optional pagination cursor.",
                },
            },
            "required": ["project_id"],
        }
        assert tools["create_project_page"].inputSchema["required"] == [
            "project_id",
            "name",
        ]
        assert tools["create_project_page"].inputSchema["properties"]["access"] == {
            "type": "integer",
            "description": "Optional integer page access level accepted by Plane.",
        }
        assert tools["update_project_page"].inputSchema["required"] == [
            "project_id",
            "page_id",
        ]
        assert tools["update_project_page"].inputSchema["properties"]["access"] == {
            "type": "integer",
            "description": "Optional integer page access level accepted by Plane.",
        }

    async def test_page_tool_call_paths(self) -> None:
        client = _FakePlaneClient()
        server = create_mcp_server(client)

        list_result = await server.request_handlers[CallToolRequest](
            CallToolRequest(
                params=CallToolRequestParams(
                    name="list_project_pages",
                    arguments={
                        "project_id": "proj-1",
                        "type": "private",
                        "search": "spec",
                        "per_page": 50,
                        "cursor": "cursor-1",
                    },
                )
            )
        )
        create_result = await server.request_handlers[CallToolRequest](
            CallToolRequest(
                params=CallToolRequestParams(
                    name="create_project_page",
                    arguments={
                        "project_id": "proj-1",
                        "name": "Spec",
                        "description_html": "<p>Details</p>",
                        "access": 0,
                        "color": "#4F46E5",
                        "is_locked": True,
                    },
                )
            )
        )
        update_result = await server.request_handlers[CallToolRequest](
            CallToolRequest(
                params=CallToolRequestParams(
                    name="update_project_page",
                    arguments={
                        "project_id": "proj-1",
                        "page_id": "page-1",
                        "name": "Updated",
                        "description_html": "<p>Updated</p>",
                        "access": 0,
                        "color": "#111827",
                        "is_locked": False,
                    },
                )
            )
        )

        assert client.list_project_pages_call == {
            "project_id": "proj-1",
            "type": "private",
            "search": "spec",
            "per_page": 50,
            "cursor": "cursor-1",
        }
        assert client.create_project_page_call == {
            "project_id": "proj-1",
            "name": "Spec",
            "description_html": "<p>Details</p>",
            "access": 0,
            "color": "#4F46E5",
            "is_locked": True,
        }
        assert client.update_project_page_call == {
            "project_id": "proj-1",
            "page_id": "page-1",
            "name": "Updated",
            "description_html": "<p>Updated</p>",
            "access": 0,
            "color": "#111827",
            "is_locked": False,
        }
        assert json.loads(list_result.root.content[0].text) == {
            "ok": True,
            "data": [{"id": "page-1", "name": "Spec"}],
        }
        assert json.loads(create_result.root.content[0].text) == {
            "ok": True,
            "data": {"id": "page-1", "name": "Spec"},
        }
        assert json.loads(update_result.root.content[0].text) == {
            "ok": True,
            "data": {"id": "page-1", "name": "Updated"},
        }

    async def test_update_project_page_tool_wraps_errors(self) -> None:
        client = _FakePlaneClient(error=ValueError("page update failed"))
        server = create_mcp_server(client)

        result = await server.request_handlers[CallToolRequest](
            CallToolRequest(
                params=CallToolRequestParams(
                    name="update_project_page",
                    arguments={"project_id": "proj-1", "page_id": "page-1"},
                )
            )
        )

        assert json.loads(result.root.content[0].text) == {
            "ok": False,
            "error": "page update failed",
        }

    async def test_set_issue_parent_tool_schema(self) -> None:
        server = create_mcp_server(_FakePlaneClient())

        result = await server.request_handlers[ListToolsRequest](ListToolsRequest())

        tool = next(tool for tool in result.root.tools if tool.name == "set_issue_parent")
        assert "parent-child hierarchy" in tool.description
        assert "not a dependency relation" in tool.description
        assert tool.inputSchema == {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "Plane project UUID or identifier.",
                },
                "child_issue_id": {
                    "type": "string",
                    "description": "Plane issue/work-item UUID or identifier for the child item.",
                },
                "parent_issue_id": {
                    "type": "string",
                    "description": "Plane issue/work-item UUID or identifier for the parent item.",
                },
            },
            "required": ["project_id", "child_issue_id", "parent_issue_id"],
        }

    async def test_set_issue_parent_tool_call_path(self) -> None:
        client = _FakePlaneClient()
        server = create_mcp_server(client)

        result = await server.request_handlers[CallToolRequest](
            CallToolRequest(
                params=CallToolRequestParams(
                    name="set_issue_parent",
                    arguments={
                        "project_id": "proj-1",
                        "child_issue_id": "child-1",
                        "parent_issue_id": "parent-1",
                    },
                )
            )
        )

        assert client.set_issue_parent_call == {
            "project_id": "proj-1",
            "child_issue_id": "child-1",
            "parent_issue_id": "parent-1",
        }
        assert json.loads(result.root.content[0].text) == {
            "ok": True,
            "data": {"id": "child-1", "parent": "parent-1"},
        }

    async def test_set_issue_parent_tool_wraps_errors(self) -> None:
        client = _FakePlaneClient(error=ValueError("parent update failed"))
        server = create_mcp_server(client)

        result = await server.request_handlers[CallToolRequest](
            CallToolRequest(
                params=CallToolRequestParams(
                    name="set_issue_parent",
                    arguments={
                        "project_id": "proj-1",
                        "child_issue_id": "child-1",
                        "parent_issue_id": "parent-1",
                    },
                )
            )
        )

        assert json.loads(result.root.content[0].text) == {
            "ok": False,
            "error": "parent update failed",
        }


class _FakePlaneClient:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.list_project_pages_call: dict[str, object] | None = None
        self.create_project_page_call: dict[str, object] | None = None
        self.update_project_page_call: dict[str, object] | None = None
        self.set_issue_parent_call: dict[str, str] | None = None

    async def list_project_pages(
        self,
        project_id: str,
        type: str | None = None,
        search: str | None = None,
        per_page: int | None = None,
        cursor: str | None = None,
    ) -> list[dict[str, str]]:
        self.list_project_pages_call = {
            "project_id": project_id,
            "type": type,
            "search": search,
            "per_page": per_page,
            "cursor": cursor,
        }
        if self.error is not None:
            raise self.error
        return [{"id": "page-1", "name": "Spec"}]

    async def create_project_page(
        self,
        project_id: str,
        name: str,
        description_html: str | None = None,
        access: int | None = None,
        color: str | None = None,
        is_locked: bool | None = None,
    ) -> dict[str, str]:
        self.create_project_page_call = {
            "project_id": project_id,
            "name": name,
            "description_html": description_html,
            "access": access,
            "color": color,
            "is_locked": is_locked,
        }
        if self.error is not None:
            raise self.error
        return {"id": "page-1", "name": name}

    async def update_project_page(
        self,
        project_id: str,
        page_id: str,
        name: str | None = None,
        description_html: str | None = None,
        access: int | None = None,
        color: str | None = None,
        is_locked: bool | None = None,
    ) -> dict[str, str]:
        self.update_project_page_call = {
            "project_id": project_id,
            "page_id": page_id,
            "name": name,
            "description_html": description_html,
            "access": access,
            "color": color,
            "is_locked": is_locked,
        }
        if self.error is not None:
            raise self.error
        return {"id": page_id, "name": name or "Spec"}

    async def set_issue_parent(
        self,
        project_id: str,
        child_issue_id: str,
        parent_issue_id: str,
    ) -> dict[str, str]:
        self.set_issue_parent_call = {
            "project_id": project_id,
            "child_issue_id": child_issue_id,
            "parent_issue_id": parent_issue_id,
        }
        if self.error is not None:
            raise self.error
        return {"id": child_issue_id, "parent": parent_issue_id}
