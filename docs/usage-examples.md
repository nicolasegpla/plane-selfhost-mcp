# Usage examples

This page shows the most common operations against a self-hosted Plane instance through the `plane-selfhost-mcp` server.

Each example has two forms:

| Form | When to use |
| --- | --- |
| Direct Python | Verify the connection outside OpenCode, or debug the MCP |
| OpenCode `/plane` command | Daily use once the MCP is configured |

## Prerequisites

1. Copy `.env.example` to `.env` and set real values.
2. Activate the virtual environment: `source .venv/bin/activate`
3. For OpenCode commands, the `plane-selfhost` MCP server must be enabled in `~/.config/opencode/opencode.jsonc`.

---

## 1. Verify auth and config

Always start here before creating or updating anything.

### Direct Python

```python
import asyncio
from plane_selfhost_mcp.config import load_config
from plane_selfhost_mcp.client import PlaneClient

async def main():
    cfg = load_config()
    client = PlaneClient(cfg)
    try:
        me = await client.get_user_me()
        print(me)
    finally:
        await client.close()

asyncio.run(main())
```

### OpenCode command

```text
/plane whoami
```

**Expected result:** a JSON payload with `ok: true` and your Plane user object. If `ok: false`, fix auth before continuing.

---

## 2. List projects

Resolve a project ID before any issue operation.

### Direct Python

```python
projects = await client.list_projects()
print(projects)
```

### OpenCode command

```text
/plane list projects
```

**What to capture:** the `id` of the project you want. Do not guess it; resolve it from this response.

---

## 3. List workflow states

Use this before moving an issue to a state such as `Done`.

### Direct Python

```python
states = await client.list_states(project_id="your-project-id")
print(states)
```

### OpenCode command

```text
/plane list states for <project-name>
```

**What to capture:** the `id` of the target state. Plane slugs vary (`done`, `completed`, `closed`, etc.), so always resolve from the live list.

---

## 4. Create an issue

### Direct Python

```python
issue = await client.create_issue(
    project_id="your-project-id",
    name="Fix login redirect",
    description_html="<p>After OAuth, users land on 404 instead of dashboard.</p>",
    labels=["Bug", "Frontend"],
)
print(issue)
```

### OpenCode command

```text
/plane create issue "Fix login redirect" in <project-name>
```

**Tip:** use `description_html` for rich text. Plain text is accepted, but HTML preserves formatting.

**Label behavior:** `labels` may contain existing project label UUIDs or existing project label names. This MCP resolves names to UUIDs before sending the request to Plane.

---

## 5. List project labels

Use this before assigning labels by name, or when you need the exact label UUID.

### Direct Python

```python
labels = await client.list_project_labels(project_id="your-project-id")
print(labels)
```

### OpenCode command

```text
/plane list labels for <project-name>
```

**What to capture:** either the label `id` or the exact label `name`.

---

## 6. Create a project label

Create the label explicitly if it does not already exist.

### Direct Python

```python
label = await client.create_project_label(
    project_id="your-project-id",
    name="Frontend",
    color="#2563EB",
)
print(label)
```

### OpenCode command

```text
/plane create label "Frontend" in <project-name> with color #2563EB
```

**Deterministic rule:** issue create/update tools do **not** auto-create missing labels. If a label name does not exist, the MCP returns a clear error and you must create it first.

**Verified behavior:** after restarting OpenCode so the MCP reloaded the updated tool schema, we verified live issue creation with labels against the self-hosted Plane instance.

---

## 7. Move an issue to done

### Step 1: resolve the issue ID

```text
/plane list issues for <project-name>
```

Capture the issue `id` (not just the human-readable sequence ID).

### Step 2: resolve the done state ID

```text
/plane list states for <project-name>
```

Capture the `id` of the done/completed state.

### Step 3: update the issue

#### Direct Python

```python
updated = await client.update_issue(
    project_id="your-project-id",
    issue_id="your-issue-id",
    state="your-done-state-id",
)
print(updated)
```

#### OpenCode command

```text
/plane move issue <sequence-id> to done in <project-name>
```

**Check:** the response must contain `ok: true` and show the new `state`.

---

## 8. Add a comment

### Direct Python

```python
comment = await client.add_issue_comment(
    project_id="your-project-id",
    issue_id="your-issue-id",
    comment_html="<p>Deployed fix to staging. Ready for QA.</p>",
)
print(comment)
```

### OpenCode command

```text
/plane comment on issue <sequence-id> in <project-name>: "Deployed fix to staging. Ready for QA."
```

**Tip:** comments are HTML. Escape angle brackets if you include code snippets.

---

## Troubleshooting patterns

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Missing required environment variable` | MCP env block not passed | Check `~/.config/opencode/opencode.jsonc` and restart OpenCode |
| `401 Unauthorized` | No credentials reached Plane | Verify `PLANE_API_KEY` is in the MCP `env` block |
| `403 Forbidden` | Credentials invalid or workspace mismatch | Rotate the API key; confirm workspace slug |
| `Project not found` | Wrong workspace slug or stale `project_id` | Run `list_projects` and use the returned `id` |
| `State not found` | Invented state slug or wrong project | Run `list_states` for the target project |
| `Label 'X' does not exist in project ...` | Tried to assign a label name that is not defined in the project | Run `list_project_labels` or `create_project_label` first |
| `Label 'X' is ambiguous in project ...` | Multiple labels only differ by case | Use the label UUID instead of the name |
| `ok: false` with detail | Plane rejected the payload | Read the `error` field; usually a missing required field |

### Quick diagnostic script

Save as `smoke_test.py` and run it before reporting connection issues:

```python
import asyncio
from plane_selfhost_mcp.config import load_config
from plane_selfhost_mcp.client import PlaneClient

async def main():
    cfg = load_config()
    client = PlaneClient(cfg)
    try:
        print("ME:", await client.get_user_me())
        print("PROJECTS:", await client.list_projects())
    finally:
        await client.close()

asyncio.run(main())
```

If this script succeeds but OpenCode fails, the problem is almost always the MCP `env` block, not the server.

---

## Operational rules

- Do **not** invent `project_id`, `issue_id`, or state values. Resolve them from live responses.
- Labels in `create_issue` and `update_issue` must already exist in the target project.
- Label names are resolved to UUIDs before the issue request is sent.
- Use `description_html` and `comment_html` for rich text fields.
- Self-hosted Plane expects `X-API-Key` auth; bearer tokens will fail.
- Treat a response as successful only when `ok: true`.
