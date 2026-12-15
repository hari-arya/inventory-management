# CLAUDE.md

Factory Inventory Management System Demo with GitHub integration - Full-stack application with Vue 3 frontend, Python FastAPI backend, and in-memory mock data (no database).

> ⚠️ **This repository and any fork you create are PUBLIC.** Do not commit credentials, internal hostnames, or private registry URLs. `client/.npmrc` pins the public npm registry and `client/package-lock.json` is gitignored to prevent locally-configured registries from leaking into commits — leave both in place.

## Critical Tool Usage Rules

### Subagents
Use the Task tool with these specialized subagents for appropriate tasks:

- **vue-expert**: Use for Vue 3 frontend features, UI components, styling, and client-side functionality
  - Examples: Creating components, fixing reactivity issues, performance optimization, complex state management
  - **MANDATORY RULE: ANY time you need to create or significantly modify a .vue file, you MUST delegate to vue-expert**
- **code-reviewer**: Use after writing significant code to review quality and best practices
- **Explore**: Use for understanding codebase structure, searching for patterns, or answering questions about how components work
- **general-purpose**: Use for complex multi-step tasks or when other agents don't fit

### Skills
- **backend-api-test** skill: Use when writing or modifying tests in `tests/backend` directory with pytest and FastAPI TestClient

### MCP Tools
- **ALWAYS use GitHub MCP tools** (`mcp__github__*`) for ALL GitHub operations
  - Exception: Local branches only - use `git checkout -b` instead of `mcp__github__create_branch`
- **ALWAYS use Playwright MCP tools** (`mcp__playwright__*`) for browser testing
  - Test against: `http://localhost:3000` (frontend), `http://localhost:8001` (API)

## Stack
- **Frontend**: Vue 3 + Composition API + Vite (port 3000)
- **Backend**: Python FastAPI (port 8001)
- **Data**: JSON files in `server/data/` loaded via `server/mock_data.py`

## Commands

```bash
# Run both (macOS/Linux only; scripts/*.sh don't work on Windows)
./scripts/start.sh        # backend :8001, frontend :3000 (logs in /tmp/inventory-*.log); ./scripts/stop.sh to stop

# Backend (from server/) - uv is the documented path
uv venv && uv sync && uv run python main.py
# No uv? pip works: python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt && .venv/Scripts/python main.py

# Frontend (from client/); requires Node ^20.19 or >=22.12 (Vite 8)
npm install && npm run dev
npm run build             # outputs client/dist/; there is no lint step and no frontend test runner

# Backend tests (run from tests/, not server/; pytest.ini sets testpaths=backend)
cd tests && uv run pytest backend/ -v
cd tests && uv run pytest backend/test_inventory.py::TestName::test_name -v   # single test
```

Test deps (pytest, httpx, pytest-cov, ...) live in `server/pyproject.toml` dev-dependencies, not `requirements.txt`, so a pip-only install needs them added manually.

## Architecture

- **Backend is two files.** `server/main.py` holds all routes, Pydantic models and the shared `filter_by_month` / `apply_filters` helpers. `server/mock_data.py` loads every `server/data/*.json` file once at import time into module-level lists, so edits to JSON need a server restart and nothing persists. `generate_data.py` regenerates the JSON.
- **Models gate the data.** Endpoints use `response_model`, so a JSON field that doesn't match its Pydantic model fails at response time, not at load time.
- **Frontend state is shared via composables, not a store.** `client/src/composables/useFilters.js` (module-level refs for the 4 global filters), `useAuth.js` and `useI18n.js` (strings in `client/src/locales/en.js` and `ja.js`; add keys to both). Views in `client/src/views/` read the filters and call `client/src/api.js`, the only place that talks to `http://localhost:8001`.
- **Vue files use the Options-API-wrapped `setup()` form** (`export default { setup() {...} }`), not `<script setup>`.
- **Claude tooling lives in `.claude/`** (agents, slash commands such as `/start`, `/stop`, `/test`, the `backend-api-test` skill, a post-tool-use hook). `.mcp.json` needs `GITHUB_PERSONAL_ACCESS_TOKEN` in the environment for the GitHub MCP server.

## Key Patterns

**Filter System**: 4 filters (Time Period, Warehouse, Category, Order Status) apply to all data via query params
**Data Flow**: Vue filters → `client/src/api.js` → FastAPI → In-memory filtering → Pydantic validation → Computed properties
**Reactivity**: Raw data in refs (`allOrders`, `inventoryItems`), derived data in computed properties

## API Endpoints
- `GET /api/inventory` - Filters: warehouse, category
- `GET /api/orders` - Filters: warehouse, category, status, month
- `GET /api/dashboard/summary` - All filters
- `GET /api/demand`, `/api/backlog` - No filters
- `GET /api/spending/*` - Summary, monthly, categories, transactions

## Common Issues
1. Use unique keys in v-for (not `index`) - use `sku`, `month`, etc.
2. Validate dates before `.getMonth()` calls
3. Update Pydantic models when changing JSON data structure
4. Inventory filters don't support month (no time dimension)
5. Revenue goals: $800K/month single, $9.6M YTD all months

## File Locations
- Views: `client/src/views/*.vue`
- API Client: `client/src/api.js`
- Backend: `server/main.py`, `server/mock_data.py`
- Data: `server/data/*.json`
- Styles: `client/src/App.vue`

## Design System
- Colors: Slate/gray (#0f172a, #64748b, #e2e8f0)
- Status: green/blue/yellow/red
- Charts: Custom SVG, CSS Grid for layouts
- No emojis in UI
