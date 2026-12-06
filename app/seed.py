"""Idempotent seed for the single demonstration building."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Building, Edge, EdgeFeature, Floor, Node


def seed_demo(session: Session) -> Building:
    """Create a two-floor graph with stairs, elevator, and narrow ramp alternatives."""

    existing = session.scalar(select(Building).where(Building.name == "AccessPath Demo Center"))
    if existing:
        return existing

    building = Building(name="AccessPath Demo Center", graph_version=1)
    floor1 = Floor(building=building, level=1, name="Ground Floor")
    floor2 = Floor(building=building, level=2, name="Second Floor")
    nodes = {
        "L1_LOBBY": Node(floor=floor1, code="L1_LOBBY", name="Main Lobby", kind="entrance"),
        "L1_CAFE": Node(floor=floor1, code="L1_CAFE", name="Cafe", kind="destination"),
        "L1_STAIRS": Node(floor=floor1, code="L1_STAIRS", name="South Stairs"),
        "L1_ELEV": Node(floor=floor1, code="L1_ELEV", name="Main Elevator"),
        "L1_RAMP": Node(floor=floor1, code="L1_RAMP", name="Ramp Landing"),
        "L2_STAIRS": Node(floor=floor2, code="L2_STAIRS", name="South Stairs"),
        "L2_ELEV": Node(floor=floor2, code="L2_ELEV", name="Main Elevator"),
        "L2_RAMP": Node(floor=floor2, code="L2_RAMP", name="Ramp Landing"),
        "L2_CONF": Node(floor=floor2, code="L2_CONF", name="Conference Room", kind="destination"),
        "L2_TRAINING": Node(
            floor=floor2, code="L2_TRAINING", name="Training Room", kind="destination"
        ),
    }
    session.add_all(nodes.values())
    session.flush()

    edge_specs = [
        ("Lobby to cafe", "L1_LOBBY", "L1_CAFE", 12, "corridor", True, 1.8),
        ("Lobby to south stairs", "L1_LOBBY", "L1_STAIRS", 8, "corridor", True, 1.5),
        ("South stair flight", "L1_STAIRS", "L2_STAIRS", 12, "stairs", False, 1.3),
        ("Stairs to conference", "L2_STAIRS", "L2_CONF", 8, "corridor", True, 1.5),
        ("Lobby to elevator", "L1_LOBBY", "L1_ELEV", 15, "corridor", True, 1.8),
        ("Main elevator", "L1_ELEV", "L2_ELEV", 10, "elevator", True, 1.4),
        ("Elevator to conference", "L2_ELEV", "L2_CONF", 16, "corridor", True, 1.8),
        ("Lobby to ramp", "L1_LOBBY", "L1_RAMP", 10, "corridor", True, 1.1),
        ("Long inter-floor ramp", "L1_RAMP", "L2_RAMP", 30, "ramp", True, 1.0),
        ("Ramp to conference", "L2_RAMP", "L2_CONF", 10, "corridor", True, 1.1),
        ("Conference to training", "L2_CONF", "L2_TRAINING", 10, "corridor", True, 1.5),
    ]
    for name, from_code, to_code, distance, edge_type, accessible, width in edge_specs:
        edge = Edge(
            building_id=building.id,
            from_node_id=nodes[from_code].id,
            to_node_id=nodes[to_code].id,
            name=name,
            distance_m=distance,
            edge_type=edge_type,
            accessible=accessible,
            width_m=width,
        )
        edge.features.append(
            EdgeFeature(
                key="survey",
                value=f"{edge_type}; width={width}m; accessible={accessible}",
                evidence="Seeded demonstration survey record; not field-verified.",
            )
        )
        session.add(edge)
    session.commit()
    session.refresh(building)
    return building
