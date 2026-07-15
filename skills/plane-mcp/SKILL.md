---
name: plane-mcp
description: Plane, Plane MCP, plane-selfhost, create issue, update issue, list projects. Use the custom Plane self-hosted MCP safely and consistently.
---

# Skill: plane-mcp

## Activation Contract

Use this skill when the user wants to query or mutate Plane through the custom `plane-selfhost-mcp` server.

Do NOT use this skill for the official Plane MCP, generic project-management advice, or Plane setups that authenticate with bearer tokens instead of `X-API-Key`.

## Hard Rules

- Assume this MCP targets a self-hosted Plane instance that requires `X-API-Key` auth.
- Verify the MCP is configured before using it: `PLANE_BASE_URL`, `PLANE_API_KEY`, and `PLANE_WORKSPACE_SLUG` must reach the MCP process either from the repository root `.env` file or from the MCP `env` block.
- Treat the MCP `env` block as an optional override, not the only supported credential source.
- Never invent `project_id`, `issue_id`, or `state` values; resolve them from MCP responses first.
- For issue bodies and comments, send HTML strings in `description_html` and `comment_html`.
- Treat tool output as authoritative only when the returned payload has `ok: true`; if `ok: false`, surface the error and stop.

## Decision Gates

| Situation | Action |
| --- | --- |
| Need to confirm auth/config works | Call `get_user_me` first |
| User mentions a project by name only | Call `list_projects`, then match the project and capture its id |
| User wants to create an issue in a specific workflow state | Call `list_states` first and resolve the state id |
| User wants to edit an existing issue | Resolve `project_id` first, then call `list_project_issues` to find the issue id before `update_issue` |
| User wants to leave a note on an issue | Use `add_issue_comment` with HTML content |

## Execution Steps

1. Confirm the request really targets the custom Plane self-hosted MCP.
2. Validate access with `get_user_me` when the session has not yet proven the connection.
3. Resolve the target project with `list_projects` and store the selected `project_id`.
4. If the task depends on workflow placement, resolve the target state with `list_states`.
5. Execute the mutation or query with the exact MCP tool:
   - `list_project_issues`
   - `create_issue`
   - `update_issue`
   - `add_issue_comment`
6. Read the JSON result, confirm `ok: true`, and report the concrete IDs and changed fields.

## Output Contract

Return:

- The MCP tool or tool sequence used.
- The resolved identifiers (`project_id`, `issue_id`, `state`) when applicable.
- A short summary of what was created, updated, listed, or why the action failed.
- Any missing configuration or next user action needed.

## Configuration Notes

- Preferred setup: keep Plane credentials in the repository root `.env` file and let the MCP load them at startup.
- Optional override: set `PLANE_BASE_URL`, `PLANE_API_KEY`, or `PLANE_WORKSPACE_SLUG` in the OpenCode MCP `env` block only when you intentionally need per-process overrides.
- If auth fails, check the repo-root `.env` first, then any explicit MCP `env` override.

## References

- `README.md` - installation, env vars, OpenCode MCP config, and tool list.
- `src/plane_selfhost_mcp/server.py` - authoritative tool names and input schemas.
