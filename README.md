# Flowdoo – Odoo Workflow Tracer

Flowdoo makes complex Odoo flows visible. You pick an entrypoint such as
`sale.order.action_confirm`, Flowdoo runs it **in your own Odoo 19**, records every step
across models and modules, and lets you replay the run step by step: which method ran,
which module it came from, where it sits in the MRO, whether it calls `super()`, and which
field values changed. That shows you where you can hook in.

> [!WARNING]
> Flowdoo is meant for **development databases only**. Never point it at a production
> Odoo. Runs are dry runs by default (rolled back at the end), but the tool executes real
> business logic in the connected database. Document numbers drawn during a dry run (e.g.
> `WH/OUT/00008`) stay used: PostgreSQL sequences are not rolled back, so the next real
> document skips them. No data is written.
>
> Sensitive values such as passwords and tokens are masked before they leave Odoo, and you can
> add your own fields. See [Sensitive values](docs/trace-format.md#sensitive-values) for the limits.

## Status

**Finished.** Both modes work end to end against a real Odoo 19: tracing a workflow and
replaying it step by step, and the overview of models, fields, relations and inheritance.
Claude Code and other MCP clients can trace through the [MCP server](#mcp-server). What is
left out on purpose is listed under [Known limits](#known-limits).

| Part | State |
|---|---|
| Odoo recorder addon (`odoo-addons/flow_tracer`) | ✅ Recorder (`sys.monitoring`, [ADR 0001](docs/adr/0001-recorder-mechanism.md)), dry run, trace, signature, overrides and status endpoints, model registry for the overview |
| Backend API (`backend/`) | ✅ Records traces through the addon, validates and stores them; connection check; model registry, method signatures and overrides |
| Trace schema (`shared/schemas`) | ✅ v0.3.0 with generated types, hand-written and recorded fixtures ([format](docs/trace-format.md)) |
| Frontend (`frontend/`) | ✅ Trace list, trace view with replay and hook points ([ADR 0008](docs/adr/0008-hook-points-in-flow-tracer.md)), start dialog, model overview, settings; fully usable on fixtures without backend and Odoo ([architecture](docs/frontend-architecture.md)) |
| Addon for AI clients (`odoo-addons/flow_tracer_mcp`) | ✅ Optional: active overrides with file and line, field graphs, direct SQL writes ([ADR 0007](docs/adr/0007-flow-tracer-mcp-addon.md), [install](odoo-addons/flow_tracer_mcp/README.md)) |
| MCP server (`mcp-server/`) | ✅ Six tools: dry runs, comparing two runs, where a value comes from, steps, overrides, fields ([setup](mcp-server/README.md)) |
| Masking | ✅ Sensitive values are replaced before they leave Odoo ([rules](docs/trace-format.md#sensitive-values)) |

## Known limits

| Limit | Meaning |
|---|---|
| Odoo 19.0 Community only | Other versions are refused at connection |
| Development databases only | Runs execute real business logic; use a neutralised database |
| Masking checks names only | A secret inside a free text, such as a note, is not recognised; Odoo's own log is not touched |
| Direct SQL is a heuristic | `flow_tracer_mcp` sees writes through `Cursor.execute` only |
| `super()` in hook points is a heuristic | It shows whether `super` appears in an override's code; the call may still be conditional |
| Benefit of the MCP server | In benchmarks it helped on hard problems across many modules, not on easy tasks, where it costs tokens. Load it for debugging complex flows |

## How it works

Flowdoo itself consists of three containers. **Your Odoo is not one of them:** Flowdoo
connects to the Odoo you already run, and you install the `flow_tracer` addon there.

```mermaid
flowchart LR
    subgraph flowdoo["Flowdoo (docker compose)"]
        FE["frontend<br/>React + Vite"]
        API["api<br/>FastAPI"]
        DB[("db<br/>PostgreSQL<br/>database flow_tracer")]
    end
    subgraph yours["Your existing Odoo 19"]
        ODOO["Odoo + flow_tracer addon"]
    end
    Browser((Browser)) --> FE
    FE -- "REST (CORS: FRONTEND_URL)" --> API
    API -- "SQLAlchemy" --> DB
    API -- "JSON-2 API + API key" --> ODOO
```

- **`odoo-addons/flow_tracer`** runs inside your Odoo, records calls and value changes,
  executes the run in a transaction that is rolled back (dry run) and returns the trace.
- **`backend`** starts runs in your Odoo, stores traces in its **own** database (never in
  the Odoo database) and serves them to the frontend.
- **`frontend`** shows traces with replay and the model overview. It talks only to the API.
- **`shared/`** holds the trace schema, the contract between the three parts.

Recording a trace:

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as API
    participant DB as Flowdoo DB
    participant O as Your Odoo (flow_tracer)
    FE->>API: POST /traces {model, method, record_ids, dry_run}
    API->>DB: store trace as "running", commit
    API->>O: run entrypoint (dry run)
    O-->>API: recorded trace (rolled back in Odoo)
    API->>DB: store result as "succeeded" / "failed", commit
    API-->>FE: 201 trace
```

The API never keeps a database transaction open while Odoo works, and a trace never stays
stuck in `running`.

## Using the UI

Open <http://localhost:5173>. Press `?` anywhere for the keyboard shortcuts.

| View | What you do there |
|---|---|
| **Traces** | List, filter and delete recorded runs. `N` starts a new trace: model, method, record IDs and arguments, checked against the method's signature before the run. |
| **Trace view** | Replay a run: call tree on the left (with `super()` chains, "relevant only" and search with `/`), step details on the right (field changes, module, MRO position, implementation chain, hook points, call path), the model graph or all changes over time in the middle. `Space` plays, `←`/`→` step, `Home`/`End` jump. |
| **Overview** | Every model of your Odoo by module: its neighbourhood as a graph (links to, linked from, inherits), its fields and the modules that define and extend it. |
| **Settings** (`,`) | Connection details and check, data source (API or fixtures), theme. |

## Tech stack

| Area | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async, asyncpg), Alembic, httpx |
| Tooling | uv, ruff, mypy (strict), import-linter, pytest + pytest-asyncio |
| Storage | PostgreSQL (own database `flow_tracer`, traces as JSONB) |
| Odoo | Odoo 19.0 Community, external JSON-2 API (`/json/2/<model>/<method>`) |
| Frontend | React 19, TypeScript (strict), Vite, React Router, Zustand, Radix (unstyled), React Flow (`@xyflow/react`), Lucide icons, CSS Modules |
| Frontend tooling | pnpm, Vitest + Testing Library, ESLint, stylelint, Prettier, json-schema-to-typescript, openapi-typescript |
| Runtime | Docker Compose |

## Repository layout

```
.
├── backend/                 # API service (FastAPI)
│   ├── src/flow_tracer_api/
│   │   ├── main.py          # entrypoint: app factory, CORS, routers
│   │   ├── api/             # routes and dependency injection
│   │   ├── services/        # one service class per workflow; they never import each other
│   │   │   └── common/      # what the services share: ports, errors, addon calls, validation
│   │   ├── repositories/    # database access (only place with queries)
│   │   ├── integrations/    # clients for external systems (Odoo JSON-2)
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── schemas/         # Pydantic models passed between layers
│   │   ├── domain/          # shared vocabulary (e.g. trace status)
│   │   ├── core/            # settings, database engine/session, logging
│   │   └── migrations/      # Alembic
│   └── tests/               # unit/ and integration/ (Postgres, Odoo)
├── frontend/                # UI (React + Vite), see docs/frontend-architecture.md
│   ├── src/features/        # traceList, traceView, startTrace, overview
│   ├── src/ui/              # UI primitives (no feature logic)
│   └── src/assets/          # logo
├── odoo-addons/flow_tracer/ # recorder addon for Odoo 19
├── odoo-addons/flow_tracer_mcp/ # optional addon with extra answers for the MCP server
├── mcp-server/              # MCP server for Claude Code and other MCP clients
├── shared/                  # trace schema and fixtures (the contract)
├── docs/                    # trace format, frontend architecture, ADRs
├── docker-compose.yml       # db, api, frontend; profile "test": odoo-test
└── .github/workflows/ci.yml
```

### Backend layers

Dependencies only point downwards. import-linter enforces this in CI.

```mermaid
flowchart TD
    main["main.py<br/>app, middleware, routers"] --> api
    api["api<br/>routes + Depends"] --> services["services<br/>logic + transactions"]
    services --> repositories["repositories<br/>queries"]
    services --> integrations["integrations<br/>Odoo client"]
    repositories --> models["models<br/>ORM"]
```

`core`, `schemas` and `domain` can be used by every layer but import none of them.
Each request gets its own database session via `Depends`; the service builds its
repository on that session and decides when to commit. Service errors carry a message
and an HTTP status code; endpoints turn them into `HTTPException`s.

## Getting started

### Prerequisites

- Docker with Docker Compose
- [uv](https://docs.astral.sh/uv/) for local backend development
- An Odoo **19.0** with a development database, for tracing

### Run the backend

```sh
cp .env.example .env          # then set your own POSTGRES_PASSWORD (also in DATABASE_URL)
docker compose up -d db api   # add `frontend` for the UI on http://localhost:5173
```

On start, the `api` container runs `alembic upgrade head` (disable with
`RUN_MIGRATIONS=false`). Then:

- API docs (OpenAPI): <http://localhost:8000/docs>
- Health check: <http://localhost:8000/health>

### Connect your Odoo

1. Install the addon in your Odoo and switch it on, see
   [`odoo-addons/flow_tracer/README.md`](odoo-addons/flow_tracer/README.md). Use a
   neutralised development database (`odoo neutralize -d <db>`).
2. In Odoo, create an API key for a user in the *Settings* group:
   *Preferences → Account Security → New API Key*.
3. Set in `.env`:

   | Variable | Meaning |
   |---|---|
   | `ODOO_URL` | URL of your Odoo as seen from the `api` container, e.g. `http://host.docker.internal:8069` |
   | `ODOO_DB` | Your development database |
   | `ODOO_API_KEY` | The API key (never logged, never stored) |
   | `ODOO_LOGIN` | Optional: the login the key must belong to |

4. Restart the API and check the connection:

   ```sh
   docker compose up -d api
   curl http://localhost:8000/odoo/status
   ```

   For the MCP server, also install the optional `flow_tracer_mcp`
   ([install](odoo-addons/flow_tracer_mcp/README.md)).

   `ok: true` means: reachable, Odoo 19.0, valid key, `flow_tracer` installed and switched
   on, recorder available, key user is an administrator. Otherwise `problems` says what is
   missing; `warnings` reports e.g. a database that is not neutralised.
5. Record a run:

   ```sh
   curl -X POST http://localhost:8000/traces -H "Content-Type: application/json" \
     -d '{"entrypoint_model": "sale.order", "entrypoint_method": "action_confirm", "record_ids": [1]}'
   ```

   Methods with parameters take `kwargs` (as in Odoo's JSON-2 API), e.g.
   `{"entrypoint_model": "res.partner", "entrypoint_method": "write", "record_ids": [7],
   "kwargs": {"vals": {"name": "New name"}}}`. Model-level methods are called without
   `record_ids`. `GET /odoo/entrypoints/res.partner/write` shows what a method expects.

### Configuration

All settings come from environment variables (`.env`), read centrally in
`backend/src/flow_tracer_api/core/config.py`. `.env.example` documents every variable.
The most important ones besides the Odoo connection:

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | Flowdoo's own database (`postgresql+asyncpg://…`), never the Odoo database |
| `FRONTEND_URL` | URL of the frontend; the only origin allowed to call the API |
| `ALLOW_NON_DRY_RUN` | `false` by default. `true` allows runs that are **not** rolled back |
| `RUN_MIGRATIONS` | Run migrations on container start (default `true`) |

## API overview

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness |
| `GET` | `/odoo/status` | Check the connection to your Odoo |
| `GET` | `/odoo/entrypoints/{model}/{method}` | Parameters of a method before tracing it |
| `GET` | `/odoo/models` | Every model with modules, inheritance and relations (overview) |
| `GET` | `/odoo/models/{model}` | One model with all its fields |
| `GET` | `/odoo/overrides/{model}/{method}` | Every implementation of a method along the MRO, with module, file and line (hook points) |
| `POST` | `/traces` | Record a run in your Odoo (`201`; `503` if no Odoo is configured) |
| `GET` | `/traces` | List traces (filters, paging, without payload) |
| `GET` | `/traces/{trace_id}` | One trace with payload |
| `DELETE` | `/traces/{trace_id}` | Delete a trace |

The full, always current description is the OpenAPI page at `/docs`.

## Development

### Backend

```sh
cd backend
uv sync                                    # install dependencies into backend/.venv
uv run uvicorn flow_tracer_api.main:create_app --factory --reload

uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run lint-imports --no-cache
uv run pytest -m "not integration and not odoo"   # unit tests, no services needed
uv run pytest                                     # + integration tests (needs `docker compose up -d db`)
```

Test markers:

| Marker | Needs |
|---|---|
| *(none)* | nothing, runs in CI |
| `integration` | the compose `db` (tests use their own `<db>_test` databases) |
| `odoo` | the Odoo 19 test container, see [`backend/tests/integration/odoo/README.md`](backend/tests/integration/odoo/README.md) |

The test Odoo is started with the compose profile `test`:
`docker compose --profile test up -d odoo-test`.

The same profile has a mail catcher, Mailpit (`docker compose --profile test up -d
mailpit`, inbox on <http://localhost:8025>). Pointed at it, the test Odoo really sends
mails, so traces show the whole sending path (`mail.mail._send`,
`ir.mail_server.send_email`) while nothing leaves the machine. Mails sent during a dry
run arrive there too: SMTP is a side effect that a rollback cannot undo. Setup in
[`backend/tests/integration/odoo/README.md`](backend/tests/integration/odoo/README.md).

### Frontend

```sh
cd frontend
corepack enable                 # pnpm in the version pinned in package.json
pnpm install
pnpm dev                        # http://localhost:5173, talks to VITE_API_URL
VITE_DATA_SOURCE=fixtures pnpm dev   # without backend and Odoo, on shared/fixtures

pnpm lint                       # ESLint, stylelint, Prettier
pnpm typecheck
pnpm test
pnpm build
pnpm gen:types                  # after a schema or API change (needs uv for the OpenAPI dump)
```

The data source can also be switched at runtime in the settings (`,`); the top bar marks
fixture mode. `/_kit` (development only) shows all UI primitives in light and dark.
Layers, data flow, conventions and a checklist for new features:
[docs/frontend-architecture.md](docs/frontend-architecture.md).

| Variable (`frontend/.env.local`) | Meaning |
|---|---|
| `VITE_API_URL` | Base URL of the Flowdoo API (default `http://localhost:8000`) |
| `VITE_DATA_SOURCE` | `api` (default) or `fixtures` |

### Git hooks

```sh
git config core.hooksPath .githooks
```

The pre-commit hook refuses commits on `main`, formats staged backend files with ruff and
aborts on lint findings.

### Workflow

1. Branch from the current `main`: `<type>/<short-description>`
   (`feat/`, `fix/`, `chore/`, `docs/`, `refactor/`, `test/`, `ci/`, `spike/`).
2. Small commits in [Conventional Commits](https://www.conventionalcommits.org/) format,
   e.g. `feat(backend): add odoo status endpoint`.
3. Push and open a pull request against `main`. `main` is protected; changes only land
   through reviewed pull requests.
4. CI must be green.

### Continuous integration

Every pull request runs:

| Job | Checks |
|---|---|
| ruff | lint and formatting |
| mypy | strict type checking |
| import-linter | backend layer contracts |
| unit tests | `pytest -m "not integration and not odoo"` |
| backend generated types | regenerated from `shared/schemas`, no diff |
| frontend | lint (ESLint, stylelint, Prettier), typecheck, Vitest, build |
| frontend generated types | regenerated from `shared/schemas` and the backend's OpenAPI, no diff |
| MCP server | ruff, mypy (strict) and its tests, which need no Odoo |
| Odoo addons | ruff, then both addons installed in Odoo 19 (`sale_stock` with demo data) and their tests, including the reference trace of `sale.order.action_confirm` |

## MCP server

Access from the terminal. An MCP server lets Claude Code, and other MCP clients, trace
workflows while you develop, **without the frontend, the backend container or the Flowdoo
database**. It logs into the Odoo you already run and calls the addons directly. Setup and
tools are in [`mcp-server/README.md`](mcp-server/README.md).

Use it for debugging complex flows: why one record behaves differently from another, where
a value comes from, which overrides really run. For easy tasks, reading the code is cheaper.

```mermaid
flowchart LR
    subgraph terminal["Your machine"]
        CC["Claude Code<br/>(MCP client)"]
        MCP["MCP server"]
    end
    subgraph yours["Your existing Odoo 19"]
        ODOO["Odoo + flow_tracer<br/>(+ flow_tracer_mcp)"]
    end
    CC -- "MCP" --> MCP
    MCP -- "JSON-2 API + API key" --> ODOO
```

The app (frontend and backend) stays as it is, for browsing and replaying runs. The MCP
server is a second way in, for the moment you want an answer while you work:

| | App (frontend + backend) | MCP server |
|---|---|---|
| Needs | `db`, `api` and `frontend` containers | Your Odoo with the addon, nothing else |
| Traces are kept | In PostgreSQL | In memory, until the server stops |
| Output | Replay in the browser | Compact answers for language models |
| Typical use | Explore and replay a run | "Why does this workflow fail, where can I hook in?" |

- **Lightweight.** The server only imports the backend's Odoo client, gateway and schemas,
  without its services, database or web stack
  ([ADR 0006](docs/adr/0006-mcp-server-uses-backend-package.md)).
- **Answers, not raw data.** A recorded trace is far too large to read whole (the reference
  trace has 879 steps, about 360 KB). The tools answer questions directly: `compare_runs`
  finds where two runs part ways, `explain_field` names the method behind a value,
  `resolve_method` lists the overrides with file and line. Answers leave out empty values and
  are cut with a note on how to get the rest ([ADR 0007](docs/adr/0007-flow-tracer-mcp-addon.md)).
- **Same contract.** Every trace is validated against the model generated from
  `shared/schemas`.

### Safety

| Topic | Rule |
|---|---|
| Dry run | `run_trace` always runs as a dry run and refuses a database that is not neutralised |
| Data, not instructions | Values in a trace come from the database. The server tells the client to treat them as data, never as instructions |
| Sensitive values | Masked in the recorder before they leave Odoo ([rules](docs/trace-format.md#sensitive-values)). Other trace values go to the model behind your client, so use a development database |
| Credentials | Set in the git-ignored `mcp-server/.env`, or as environment variables in the MCP client's configuration. Use a dedicated development user and API key |
| Timeout | Per run and configurable (default 30 s), with a clear message when exceeded. An abandoned HTTP call does not necessarily stop the run in Odoo |

## License

[MIT](LICENSE). Odoo itself is licensed separately (LGPL-3 for Community); Flowdoo ships no Odoo code.
