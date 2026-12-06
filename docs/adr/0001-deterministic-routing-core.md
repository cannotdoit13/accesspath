# ADR 0001: Deterministic constrained routing core

- Status: Accepted
- Date: 2026-12-06

## Context

Accessibility constraints must not depend on opaque model behavior. The MVP
also needs to run locally without external services while retaining an upgrade
path to PostgreSQL and richer language interpretation.

## Decision

Use phrase-based extraction into separate typed hard constraints and soft
preferences. Reject unknown endpoint language. Filter infeasible graph edges
before a deterministic Dijkstra search, represent route-wide requirements in
search state, and verify the resulting route in an independent pass. Persist
the extraction, path, evidence, and graph version.

SQLAlchemy models are database-neutral. SQLite is the local default and
PostgreSQL is configured with the same model through `DATABASE_URL`.

## Consequences

Behavior is reproducible, inspectable, and straightforward to test. The parser
has intentionally limited language coverage and does not infer unstated needs.
Future LLM extraction may propose a typed intent, but schema validation and the
deterministic routing/verifier boundary must remain authoritative.
