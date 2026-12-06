"""Vertical-slice tests for deterministic parsing and constrained routing."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import app
from app.models import Edge
from app.parser import parse_query
from app.routing import NoRouteError, find_route, verify_route
from app.schemas import HardConstraints
from app.seed import seed_demo


@pytest.fixture
def session() -> Session:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            seed_demo(db)
            yield db
    finally:
        engine.dispose()


@pytest.fixture
def client() -> TestClient:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed_demo(db)

    def override_session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_parser_extracts_typed_constraints_and_preferences() -> None:
    intent = parse_query(
        "From main lobby to conference room, wheelchair, minimum 1.2m, prefer elevator"
    )
    assert intent.start_code == "L1_LOBBY"
    assert intent.destination_code == "L2_CONF"
    assert intent.hard_constraints.step_free is True
    assert intent.hard_constraints.minimum_width_m == 1.2
    assert intent.soft_preferences.prefer_elevator is True


def test_parser_rejects_ambiguous_shape_and_constraint_validation() -> None:
    with pytest.raises(ValueError, match="Use the form"):
        parse_query("Take me upstairs")
    with pytest.raises(ValidationError):
        HardConstraints(minimum_width_m=0.2)


def test_default_route_uses_short_stairs_and_verifies(session: Session) -> None:
    building = seed_demo(session)
    intent = parse_query("From lobby to conference room")
    path, edges, _ = find_route(session, building.id, intent)
    assert [edge.edge_type for edge in edges] == ["corridor", "stairs", "corridor"]
    assert path.total_distance_m == 28
    assert verify_route(path, edges, intent.hard_constraints)["passed"] is True


def test_step_free_route_uses_elevator(session: Session) -> None:
    building = seed_demo(session)
    intent = parse_query("From lobby to training room, wheelchair, avoid narrow")
    path, edges, _ = find_route(session, building.id, intent)
    assert "elevator" in [edge.edge_type for edge in edges]
    assert "stairs" not in [edge.edge_type for edge in edges]
    assert path.total_distance_m == 51


def test_closing_elevator_forces_ramp_alternate(session: Session) -> None:
    building = seed_demo(session)
    elevator = session.scalar(select(Edge).where(Edge.name == "Main elevator"))
    assert elevator is not None
    elevator.is_open = False
    elevator.version += 1
    building.graph_version += 1
    session.commit()

    intent = parse_query("From lobby to conference room, step-free")
    _, edges, _ = find_route(session, building.id, intent)
    assert "ramp" in [edge.edge_type for edge in edges]
    assert all(edge.is_open for edge in edges)


def test_no_route_when_accessible_vertical_edges_closed(session: Session) -> None:
    building = seed_demo(session)
    for edge in session.scalars(
        select(Edge).where(Edge.name.in_(["Main elevator", "Long inter-floor ramp"]))
    ):
        edge.is_open = False
    session.commit()
    intent = parse_query("From lobby to conference room, wheelchair")
    with pytest.raises(NoRouteError):
        find_route(session, building.id, intent)


def test_minimum_width_filters_narrow_ramp(session: Session) -> None:
    building = seed_demo(session)
    elevator = session.scalar(select(Edge).where(Edge.name == "Main elevator"))
    assert elevator is not None
    elevator.is_open = False
    session.commit()
    intent = parse_query("From lobby to conference room, step-free, minimum 1.2m")
    with pytest.raises(NoRouteError):
        find_route(session, building.id, intent)


def test_route_api_persists_verified_record(client: TestClient) -> None:
    response = client.post(
        "/api/routes",
        json={"query": "From lobby to conference room, wheelchair, prefer elevator"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verified"] is True
    assert body["route_id"] > 0
    assert "elevator" in [edge["type"] for edge in body["edges"]]


def test_admin_closure_is_versioned_and_audited(client: TestClient) -> None:
    edges = client.get("/api/admin/edges").json()
    elevator = next(edge for edge in edges if edge["name"] == "Main elevator")
    response = client.patch(
        f"/api/admin/edges/{elevator['id']}",
        json={"is_open": False, "reason": "Maintenance test", "actor": "pytest"},
    )
    assert response.status_code == 200
    assert response.json()["changed"] is True
    assert response.json()["graph_version"] == 2
    audit = client.get("/api/admin/audit").json()
    assert audit[0]["reason"] == "Maintenance test"
    assert audit[0]["new_open"] is False
