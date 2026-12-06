# Architecture

## Request flow

1. FastAPI validates the JSON envelope.
2. The deterministic parser resolves seeded location aliases and emits a
   typed `ParsedIntent`; hard constraints and soft preferences remain separate.
3. The repository query loads the current building graph and feature evidence.
4. Constrained Dijkstra removes closed/inaccessible/too-narrow edges, then
   minimizes a stable weighted cost across the remaining graph.
5. A separate verifier replays path continuity and every hard constraint.
6. The route and graph-version snapshot are committed before a response is
   returned.
7. The API explains each chosen segment using persisted attributes and evidence
   rather than generated claims.

## Mutation flow

The local admin API changes only edge availability. A real transition increments
both `Edge.version` and `Building.graph_version` in the same transaction and
adds an `EdgeAudit`. Repeating the current state is idempotent and does not
create a misleading audit event. Existing route records are immutable snapshots;
clients can compare their version with the current building version.

## Boundaries

- API/UI: `main.py`, `static/`
- Input interpretation: `parser.py`, `schemas.py`
- Routing domain: `routing.py`
- Persistence: `models.py`, `db.py`
- Demo data: `seed.py`

The routing module accepts a SQLAlchemy session for this vertical slice. A
repository interface can replace that dependency when multiple graph backends
or a larger domain justify it.

## Production evolution

Replace startup schema creation with migration-only deployment, add identity and
role-based administration, use optimistic mutation preconditions, validate
survey provenance, ingest live facility status, enforce data freshness, and
introduce observability and operational runbooks. PostgreSQL compatibility is
already available through `DATABASE_URL`; SQLite remains suitable only for the
single-process demo.
