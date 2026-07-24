"""MCP server exposing Plane tools for stdio/local usage."""

import asyncio
import json

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from plane_selfhost_mcp.client import PlaneClient
from plane_selfhost_mcp.config import Config, load_config


def create_mcp_server(client: PlaneClient) -> Server:
    server = Server("plane-selfhost-mcp")

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [
            Tool(
                name="get_user_me",
                description="Return the currently authenticated Plane user.",
                inputSchema={"type": "object", "properties": {}},
            ),
            Tool(
                name="list_projects",
                description="List all projects in the configured Plane workspace.",
                inputSchema={"type": "object", "properties": {}},
            ),
            Tool(
                name="list_project_issues",
                description="List issues for a given project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                    },
                    "required": ["project_id"],
                },
            ),
            Tool(
                name="list_project_labels",
                description="List labels for a given project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                    },
                    "required": ["project_id"],
                },
            ),
            Tool(
                name="list_project_pages",
                description=(
                    "List pages for a given project. Requires a Plane edition/build "
                    "with API-key-compatible Pages support; expected to fail "
                    "diagnostically on Plane Community v1.3.1."
                ),
                inputSchema={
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
                },
            ),
            Tool(
                name="create_project_page",
                description=(
                    "Create a new page inside a project. Requires a Plane edition/build "
                    "with API-key-compatible Pages support; expected to fail "
                    "diagnostically on Plane Community v1.3.1."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                        "name": {"type": "string", "description": "Page title."},
                        "description_html": {
                            "type": "string",
                            "description": "Optional HTML page body.",
                        },
                        "access": {
                            "type": "integer",
                            "description": "Optional integer page access level accepted by Plane.",
                        },
                        "color": {
                            "type": "string",
                            "description": "Optional page color, e.g. #4F46E5.",
                        },
                        "is_locked": {
                            "type": "boolean",
                            "description": "Optional locked state.",
                        },
                    },
                    "required": ["project_id", "name"],
                },
            ),
            Tool(
                name="update_project_page",
                description=(
                    "Update mutable fields of an existing project page. Requires a Plane "
                    "edition/build with API-key-compatible Pages support; expected to fail "
                    "diagnostically on Plane Community v1.3.1."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                        "page_id": {
                            "type": "string",
                            "description": "Plane page UUID or identifier.",
                        },
                        "name": {"type": "string"},
                        "description_html": {"type": "string"},
                        "access": {
                            "type": "integer",
                            "description": "Optional integer page access level accepted by Plane.",
                        },
                        "color": {"type": "string"},
                        "is_locked": {"type": "boolean"},
                    },
                    "required": ["project_id", "page_id"],
                },
            ),
            Tool(
                name="create_project_label",
                description="Create a new label inside a project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                        "name": {"type": "string", "description": "Label name."},
                        "color": {
                            "type": "string",
                            "description": "Optional label color, e.g. #4F46E5.",
                        },
                    },
                    "required": ["project_id", "name"],
                },
            ),
            Tool(
                name="create_issue",
                description="Create a new issue inside a project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                        "name": {"type": "string", "description": "Issue title."},
                        "description_html": {
                            "type": "string",
                            "description": "Optional HTML description.",
                        },
                        "priority": {
                            "type": "string",
                            "description": "Optional priority (e.g. urgent, high, medium, low).",
                        },
                        "state": {
                            "type": "string",
                            "description": "Optional state UUID to assign.",
                        },
                        "labels": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional project label UUIDs or names. Names are resolved to existing label UUIDs before sending to Plane.",
                        },
                    },
                    "required": ["project_id", "name"],
                },
            ),
            Tool(
                name="update_issue",
                description="Update mutable fields of an existing issue.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                        "issue_id": {
                            "type": "string",
                            "description": "Plane issue UUID or identifier.",
                        },
                        "name": {"type": "string"},
                        "description_html": {"type": "string"},
                        "priority": {"type": "string"},
                        "state": {"type": "string"},
                        "labels": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional project label UUIDs or names. Names are resolved to existing label UUIDs before sending to Plane.",
                        },
                        "assignees": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                        "target_date": {
                            "type": "string",
                            "description": "ISO date string, e.g. 2026-07-03.",
                        },
                    },
                    "required": ["project_id", "issue_id"],
                },
            ),
            Tool(
                name="add_issue_comment",
                description="Add a comment to an issue.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                        "issue_id": {
                            "type": "string",
                            "description": "Plane issue UUID or identifier.",
                        },
                        "comment_html": {
                            "type": "string",
                            "description": "HTML comment body.",
                        },
                    },
                    "required": ["project_id", "issue_id", "comment_html"],
                },
            ),
            Tool(
                name="set_issue_parent",
                description="Set an issue's parent in Plane's parent-child hierarchy. This is not a dependency relation.",
                inputSchema={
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
                },
            ),
            Tool(
                name="list_states",
                description="List workflow states for a project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_id": {
                            "type": "string",
                            "description": "Plane project UUID or identifier.",
                        },
                    },
                    "required": ["project_id"],
                },
            ),
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict | None) -> list[TextContent]:
        args = arguments or {}
        try:
            if name == "get_user_me":
                result = await client.get_user_me()
            elif name == "list_projects":
                result = await client.list_projects()
            elif name == "list_project_issues":
                result = await client.list_project_issues(args["project_id"])
            elif name == "list_project_labels":
                result = await client.list_project_labels(args["project_id"])
            elif name == "list_project_pages":
                result = await client.list_project_pages(
                    project_id=args["project_id"],
                    type=args.get("type"),
                    search=args.get("search"),
                    per_page=args.get("per_page"),
                    cursor=args.get("cursor"),
                )
            elif name == "create_project_page":
                result = await client.create_project_page(
                    project_id=args["project_id"],
                    name=args["name"],
                    description_html=args.get("description_html"),
                    access=args.get("access"),
                    color=args.get("color"),
                    is_locked=args.get("is_locked"),
                )
            elif name == "update_project_page":
                result = await client.update_project_page(
                    project_id=args["project_id"],
                    page_id=args["page_id"],
                    name=args.get("name"),
                    description_html=args.get("description_html"),
                    access=args.get("access"),
                    color=args.get("color"),
                    is_locked=args.get("is_locked"),
                )
            elif name == "create_project_label":
                result = await client.create_project_label(
                    project_id=args["project_id"],
                    name=args["name"],
                    color=args.get("color"),
                )
            elif name == "create_issue":
                result = await client.create_issue(
                    project_id=args["project_id"],
                    name=args["name"],
                    description_html=args.get("description_html"),
                    priority=args.get("priority"),
                    state=args.get("state"),
                    labels=args.get("labels"),
                )
            elif name == "update_issue":
                result = await client.update_issue(
                    project_id=args["project_id"],
                    issue_id=args["issue_id"],
                    name=args.get("name"),
                    description_html=args.get("description_html"),
                    priority=args.get("priority"),
                    state=args.get("state"),
                    labels=args.get("labels"),
                    assignees=args.get("assignees"),
                    target_date=args.get("target_date"),
                )
            elif name == "add_issue_comment":
                result = await client.add_issue_comment(
                    project_id=args["project_id"],
                    issue_id=args["issue_id"],
                    comment_html=args["comment_html"],
                )
            elif name == "set_issue_parent":
                result = await client.set_issue_parent(
                    project_id=args["project_id"],
                    child_issue_id=args["child_issue_id"],
                    parent_issue_id=args["parent_issue_id"],
                )
            elif name == "list_states":
                result = await client.list_states(args["project_id"])
            else:
                raise ValueError(f"Unknown tool: {name}")
        except Exception as exc:  # noqa: BLE001
            return [
                TextContent(
                    type="text",
                    text=json.dumps({"ok": False, "error": str(exc)}),
                )
            ]

        return [
            TextContent(
                type="text",
                text=json.dumps({"ok": True, "data": result}, default=str),
            )
        ]

    return server


async def amain() -> None:
    config = load_config()
    client = PlaneClient(config)
    try:
        server = create_mcp_server(client)
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )
    finally:
        await client.close()


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
