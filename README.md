# AccessPath MVP

AccessPath is a local, deterministic, accessibility-aware indoor navigation
engine. It turns a small natural-language request into typed constraints and
preferences, computes a constrained shortest path through a relational graph,
independently verifies the selected path, and stores the route with its graph
version. The included two-floor building has stairs, an elevator, a narrow
inter-floor ramp, and alternate routes.

This MVP deliberately uses **no live LLM**. Extraction is transparent phrase
matching in `app/parser.py`; unsupported language fails rather than being
silently guessed.

## Run locally

Python 3.11+ is required.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. API documentation is at `/docs`. The default
SQLite database is `accesspath.db`. Tables and demo data are created
idempotently on startup.

Example request:

```bash
curl -X POST http://127.0.0.1:8000/api/routes ^
  -H "Content-Type: application/json" ^
  -d "{\"query\":\"From lobby to conference room, wheelchair, prefer elevator\"}"
```

Run quality checks:

```bash
pytest
ruff check .
```

## Architecture

The code uses a small clean-architecture split without abstracting the MVP
beyond its needs:

- `app/parser.py`: deterministic extraction into Pydantic `HardConstraints`
  and `SoftPreferences`, including matched-phrase evidence and assumptions.
- `app/routing.py`: domain algorithm. Infeasible edges are filtered before
  search. Dijkstra searches `(node, elevator_used)` state so an elevator
  requirement applies to the whole route. Costs are stable: distance is the
  base; narrow/stair preferences add fixed penalties; elevator preference
  applies a fixed multiplier. Edge IDs and node IDs provide deterministic
  queue ordering.
- `app/routing.py::verify_route`: independent second pass over continuity,
  open state, accessibility, width, and required-elevator conditions.
- `app/models.py`: SQLAlchemy relational persistence.
- `app/main.py`: HTTP composition, transaction boundaries, route recording,
  edge administration, and evidence-based response construction.
- `app/seed.py`: idempotent demo building.
- `app/static/`: dependency-free progressive frontend served by FastAPI.

## Relational model

`Building` owns a monotonic `graph_version`. `Floor` and `Node` describe
locations. Undirected `Edge` rows connect nodes and carry distance, type,
measured width, accessibility, open state, and an edge-local version.
`EdgeFeature` stores attributed evidence separately from routing columns.
Every open/close transition creates an immutable `EdgeAudit` with actor,
reason, old/new values, timestamp, and resulting graph version.
`RouteRecord` stores the original query, extracted typed intent, ordered nodes
and edges, weighted cost, graph-version snapshot, and verification evidence.

The database URL comes from `DATABASE_URL`. SQLite is the effortless fallback:

```text
sqlite:///./accesspath.db
```

PostgreSQL example:

```text
postgresql+psycopg://accesspath:accesspath@db:5432/accesspath
```

For PostgreSQL, run `docker compose up --build`; the app applies Alembic
migrations before starting.

## Seeded building and route behavior

The lobby-to-conference stairs route is 28m. Step-free routing rejects stairs
and normally selects the 41m elevator route. Closing the elevator makes the
50m narrow ramp route the accessible alternate. Requiring at least 1.2m width
while the elevator is closed correctly produces no route. The training room
extends the route another 10m.

Recognized places: lobby, cafe, conference room, and training room. Recognized
constraints/preferences include wheelchair/step-free/no stairs, elevator only,
minimum/at least `N`m, prefer elevator, avoid stairs, avoid narrow, and wide
route.

## Safety boundary

AccessPath is a decision-support prototype, **not a life-safety or emergency
navigation system**. Seeded accessibility attributes are demonstration
evidence, not a certified site survey. It has no sensor feed and cannot detect
crowds, smoke, temporary obstacles, locked doors, elevator outages, or changes
after the recorded graph version. A verified route means only that the stored
graph path satisfies the declared machine-checkable constraints. It does not
certify real-world accessibility. Users must follow posted instructions and
on-site staff; production deployment requires governed surveying, freshness
SLAs, authentication/authorization, monitoring, and emergency policy review.

See `docs/architecture.md` and `docs/adr/0001-deterministic-routing-core.md`.
