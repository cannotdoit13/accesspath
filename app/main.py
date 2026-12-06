"""FastAPI composition root for the AccessPath MVP."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.db import Base, SessionLocal, engine, get_session
from app.models import Building, Edge, EdgeAudit, RouteRecord
from app.parser import parse_query
from app.routing import NoRouteError, find_route, verify_route
from app.schemas import EdgeStateUpdate, RouteRequest, RouteResponse
from app.seed import seed_demo

STATIC_DIR = Path(__file__).parent / "static"
SessionDep = Annotated[Session, Depends(get_session)]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create local schema and seed demo data; production uses Alembic."""

    Base.metadata.create_all(engine)
    if settings.seed_demo_data:
        with SessionLocal() as session:
            seed_demo(session)
    yield


app = FastAPI(
    title="AccessPath",
    version="0.1.0",
    description="Deterministic accessibility-aware indoor navigation MVP.",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _building(session: Session) -> Building:
    building = session.scalar(select(Building).order_by(Building.id))
    if not building:
        raise HTTPException(503, "Demo building is not initialized.")
    return building


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/building")
def get_building(session: SessionDep) -> dict:
    building = _building(session)
    return {"id": building.id, "name": building.name, "graph_version": building.graph_version}


@app.get("/api/admin/edges")
def list_edges(session: SessionDep) -> list[dict]:
    building = _building(session)
    edges = session.scalars(
        select(Edge)
        .where(Edge.building_id == building.id)
        .options(selectinload(Edge.from_node), selectinload(Edge.to_node))
        .order_by(Edge.id)
    )
    return [
        {
            "id": edge.id,
            "name": edge.name,
            "from": edge.from_node.name,
            "to": edge.to_node.name,
            "type": edge.edge_type,
            "width_m": edge.width_m,
            "accessible": edge.accessible,
            "is_open": edge.is_open,
            "version": edge.version,
        }
        for edge in edges
    ]


@app.patch("/api/admin/edges/{edge_id}")
def update_edge(
    edge_id: int, update: EdgeStateUpdate, session: SessionDep
) -> dict:
    building = _building(session)
    edge = session.get(Edge, edge_id)
    if not edge or edge.building_id != building.id:
        raise HTTPException(404, "Edge not found.")
    if edge.is_open == update.is_open:
        return {
            "id": edge.id,
            "is_open": edge.is_open,
            "edge_version": edge.version,
            "graph_version": building.graph_version,
            "changed": False,
        }
    old_open = edge.is_open
    edge.is_open = update.is_open
    edge.version += 1
    building.graph_version += 1
    session.add(
        EdgeAudit(
            edge_id=edge.id,
            old_open=old_open,
            new_open=edge.is_open,
            reason=update.reason,
            actor=update.actor,
            graph_version=building.graph_version,
        )
    )
    session.commit()
    return {
        "id": edge.id,
        "is_open": edge.is_open,
        "edge_version": edge.version,
        "graph_version": building.graph_version,
        "changed": True,
    }


@app.get("/api/admin/audit")
def list_audit(session: SessionDep) -> list[dict]:
    audits = session.scalars(select(EdgeAudit).order_by(EdgeAudit.id.desc()).limit(100))
    return [
        {
            "id": audit.id,
            "edge_id": audit.edge_id,
            "old_open": audit.old_open,
            "new_open": audit.new_open,
            "reason": audit.reason,
            "actor": audit.actor,
            "graph_version": audit.graph_version,
            "created_at": audit.created_at,
        }
        for audit in audits
    ]


@app.post("/api/routes", response_model=RouteResponse)
def create_route(request: RouteRequest, session: SessionDep) -> RouteResponse:
    building = _building(session)
    try:
        intent = parse_query(request.query)
        path, edges, nodes = find_route(session, building.id, intent)
    except NoRouteError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    verification = verify_route(path, edges, intent.hard_constraints)
    evidence = [
        f"{edge.name}: {edge.edge_type}, {edge.distance_m:g}m, "
        f"{edge.width_m:g}m wide, {'accessible' if edge.accessible else 'not step-free'}; "
        f"evidence: {edge.features[0].evidence if edge.features else 'none recorded'}"
        for edge in edges
    ]
    explanation = [
        f"Selected {len(edges)} segments totaling {path.total_distance_m:g}m.",
        *evidence,
        f"Independent verification {'passed' if verification['passed'] else 'failed'}.",
    ]
    record = RouteRecord(
        building_id=building.id,
        query=request.query,
        start_code=intent.start_code,
        destination_code=intent.destination_code,
        constraints=intent.hard_constraints.model_dump(),
        preferences=intent.soft_preferences.model_dump(),
        path_node_codes=[node.code for node in nodes],
        path_edge_ids=path.edge_ids,
        total_cost=path.total_cost,
        graph_version=building.graph_version,
        verified=verification["passed"],
        verification_details=verification,
    )
    session.add(record)
    session.commit()
    session.refresh(record)
    return RouteResponse(
        route_id=record.id,
        graph_version=building.graph_version,
        parsed_intent=intent,
        nodes=[
            {"code": node.code, "name": node.name, "floor": node.floor.level}
            for node in nodes
        ],
        edges=[
            {
                "id": edge.id,
                "name": edge.name,
                "type": edge.edge_type,
                "distance_m": edge.distance_m,
                "width_m": edge.width_m,
            }
            for edge in edges
        ],
        total_distance_m=path.total_distance_m,
        total_cost=path.total_cost,
        verified=verification["passed"],
        verification=verification,
        explanation=explanation,
        limitations=[
            "Demo graph and accessibility attributes are seeded, not field-verified.",
            "Closures may change after this route's graph-version snapshot.",
            "This MVP does not detect crowds, temporary obstacles, emergencies, "
            "or elevator health.",
            "Users must follow posted signs and request on-site assistance when needed.",
        ],
    )
