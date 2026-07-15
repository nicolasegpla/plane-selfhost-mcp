# Makefile for plane-selfhost-mcp
#
# Assumes a local virtual environment at .venv and that the package has been
# installed in editable mode (`make install` or `pip install -e ".[dev]"`).

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest

# Export user-provided parameters so the inline Python helpers below can read
# them from os.environ instead of interpolating shell strings into source code.
export PROJECT_ID ISSUE_ID STATE_ID TITLE COMMENT

.DEFAULT_GOAL := help

.PHONY: help install run smoke-test whoami list-projects list-states create-test-issue move-issue comment test

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-15s %s\n", $$1, $$2}'

install: ## Install the package and dev dependencies in the local venv
	$(PIP) install -e ".[dev]"

run: ## Run the MCP server using the local venv
	@if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	$(PYTHON) -m plane_selfhost_mcp

smoke-test: ## Verify config loads; sources .env automatically if present
	@if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	$(PYTHON) -c "from plane_selfhost_mcp.config import load_config; cfg = load_config(); print('OK:', cfg)"

whoami: ## Print the authenticated Plane user (sources .env automatically if present)
	@if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	printf '%s\n' \
	'import asyncio' \
	'from plane_selfhost_mcp.config import load_config' \
	'from plane_selfhost_mcp.client import PlaneClient' \
	'' \
	'async def main():' \
	'    cfg = load_config()' \
	'    client = PlaneClient(cfg)' \
	'    try:' \
	'        print(await client.get_user_me())' \
	'    finally:' \
	'        await client.close()' \
	'' \
	'asyncio.run(main())' \
	| $(PYTHON) -

list-projects: ## List workspace projects (sources .env automatically if present)
	@if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	printf '%s\n' \
	'import asyncio' \
	'from plane_selfhost_mcp.config import load_config' \
	'from plane_selfhost_mcp.client import PlaneClient' \
	'' \
	'async def main():' \
	'    cfg = load_config()' \
	'    client = PlaneClient(cfg)' \
	'    try:' \
	'        for project in await client.list_projects():' \
	'            print(project)' \
	'    finally:' \
	'        await client.close()' \
	'' \
	'asyncio.run(main())' \
	| $(PYTHON) -

list-states: ## List workflow states for a project (requires PROJECT_ID=..., sources .env automatically if present)
	@if [ -z "$(PROJECT_ID)" ]; then \
		echo "Error: PROJECT_ID is required. Usage: make list-states PROJECT_ID=<project-id>"; \
		exit 1; \
	fi; \
	if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	printf '%s\n' \
	'import asyncio' \
	'import os' \
	'from plane_selfhost_mcp.config import load_config' \
	'from plane_selfhost_mcp.client import PlaneClient' \
	'' \
	'async def main():' \
	'    cfg = load_config()' \
	'    client = PlaneClient(cfg)' \
	'    try:' \
	'        for state in await client.list_states(os.environ["PROJECT_ID"]):' \
	'            print(state)' \
	'    finally:' \
	'        await client.close()' \
	'' \
	'asyncio.run(main())' \
	| $(PYTHON) -

create-test-issue: ## Create a test issue in a project (requires PROJECT_ID=... TITLE=..., sources .env automatically if present)
	@if [ -z "$(PROJECT_ID)" ]; then \
		echo "Error: PROJECT_ID is required. Usage: make create-test-issue PROJECT_ID=<project-id> TITLE=\"<title>\""; \
		exit 1; \
	fi; \
	if [ -z "$(TITLE)" ]; then \
		echo "Error: TITLE is required. Usage: make create-test-issue PROJECT_ID=<project-id> TITLE=\"<title>\""; \
		exit 1; \
	fi; \
	if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	printf '%s\n' \
	'import asyncio' \
	'import os' \
	'from plane_selfhost_mcp.config import load_config' \
	'from plane_selfhost_mcp.client import PlaneClient' \
	'' \
	'async def main():' \
	'    cfg = load_config()' \
	'    client = PlaneClient(cfg)' \
	'    try:' \
	'        issue = await client.create_issue(os.environ["PROJECT_ID"], os.environ["TITLE"])' \
	'        print(issue)' \
	'    finally:' \
	'        await client.close()' \
	'' \
	'asyncio.run(main())' \
	| $(PYTHON) -

move-issue: ## Move an issue to a target state (requires PROJECT_ID=... ISSUE_ID=... STATE_ID=..., sources .env automatically if present)
	@if [ -z "$(PROJECT_ID)" ]; then \
		echo "Error: PROJECT_ID is required. Usage: make move-issue PROJECT_ID=<project-id> ISSUE_ID=<issue-id> STATE_ID=<state-id>"; \
		exit 1; \
	fi; \
	if [ -z "$(ISSUE_ID)" ]; then \
		echo "Error: ISSUE_ID is required. Usage: make move-issue PROJECT_ID=<project-id> ISSUE_ID=<issue-id> STATE_ID=<state-id>"; \
		exit 1; \
	fi; \
	if [ -z "$(STATE_ID)" ]; then \
		echo "Error: STATE_ID is required. Usage: make move-issue PROJECT_ID=<project-id> ISSUE_ID=<issue-id> STATE_ID=<state-id>"; \
		exit 1; \
	fi; \
	if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	printf '%s\n' \
	'import asyncio' \
	'import os' \
	'from plane_selfhost_mcp.config import load_config' \
	'from plane_selfhost_mcp.client import PlaneClient' \
	'' \
	'async def main():' \
	'    cfg = load_config()' \
	'    client = PlaneClient(cfg)' \
	'    try:' \
	'        issue = await client.update_issue(os.environ["PROJECT_ID"], os.environ["ISSUE_ID"], state=os.environ["STATE_ID"])' \
	'        print(issue)' \
	'    finally:' \
	'        await client.close()' \
	'' \
	'asyncio.run(main())' \
	| $(PYTHON) -

comment: ## Add an HTML/plain comment to an issue (requires PROJECT_ID=... ISSUE_ID=... COMMENT="...", sources .env automatically if present)
	@if [ -z "$(PROJECT_ID)" ]; then \
		echo "Error: PROJECT_ID is required. Usage: make comment PROJECT_ID=<project-id> ISSUE_ID=<issue-id> COMMENT=\"<comment>\""; \
		exit 1; \
	fi; \
	if [ -z "$(ISSUE_ID)" ]; then \
		echo "Error: ISSUE_ID is required. Usage: make comment PROJECT_ID=<project-id> ISSUE_ID=<issue-id> COMMENT=\"<comment>\""; \
		exit 1; \
	fi; \
	if [ -z "$(COMMENT)" ]; then \
		echo "Error: COMMENT is required. Usage: make comment PROJECT_ID=<project-id> ISSUE_ID=<issue-id> COMMENT=\"<comment>\""; \
		exit 1; \
	fi; \
	if [ -f .env ]; then set -a; . ./.env; set +a; fi; \
	printf '%s\n' \
	'import asyncio' \
	'import os' \
	'from plane_selfhost_mcp.config import load_config' \
	'from plane_selfhost_mcp.client import PlaneClient' \
	'' \
	'async def main():' \
	'    cfg = load_config()' \
	'    client = PlaneClient(cfg)' \
	'    try:' \
	'        comment = await client.add_issue_comment(os.environ["PROJECT_ID"], os.environ["ISSUE_ID"], os.environ["COMMENT"])' \
	'        print(comment)' \
	'    finally:' \
	'        await client.close()' \
	'' \
	'asyncio.run(main())' \
	| $(PYTHON) -

test: ## Run the pytest suite
	$(PYTEST)
