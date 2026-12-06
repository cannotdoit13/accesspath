"""Constrained shortest-path search and independent route verification."""

from __future__ import annotations

import heapq
from dataclasses import dataclass
from math import inf

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Edge, Node
from app.schemas import HardConstraints, ParsedIntent, SoftPreferences


class NoRouteError(ValueError):
    """Raised when no graph path satisfies every hard constraint."""


@dataclass(frozen=True)
class PathResult:
    node_ids: list[int]
    edge_ids: list[int]
    total_distance_m: float
    total_cost: float


def _feasible(edge: Edge, constraints: HardConstraints) -> bool:
    if not edge.is_open:
        return False
    if constraints.step_free and (not edge.accessible or edge.edge_type == "stairs"):
        return False
    return constraints.minimum_width_m is None or edge.width_m >= constraints.minimum_width_m


def _cost(edge: Edge, preferences: SoftPreferences) -> float:
    cost = edge.distance_m
    if preferences.avoid_stairs and edge.edge_type == "stairs":
        cost += 75
    if preferences.avoid_narrow and edge.width_m < 1.2:
        cost += 40
    if preferences.prefer_elevator and edge.edge_type == "elevator":
        cost *= 0.7
    return round(cost, 6)


def find_route(
    session: Session, building_id: int, intent: ParsedIntent
) -> tuple[PathResult, list[Edge], list[Node]]:
    """Run deterministic Dijkstra over (node, elevator-used) search states."""

    nodes = list(
        session.scalars(
            select(Node).join(Node.floor).where(Node.floor.has(building_id=building_id))
        )
    )
    node_by_code = {node.code: node for node in nodes}
    if intent.start_code not in node_by_code or intent.destination_code not in node_by_code:
        raise ValueError("A parsed endpoint does not exist in this building.")
    edges = list(
        session.scalars(
            select(Edge)
            .where(Edge.building_id == building_id)
            .options(selectinload(Edge.features))
            .order_by(Edge.id)
        )
    )
    adjacency: dict[int, list[tuple[int, Edge]]] = {node.id: [] for node in nodes}
    for edge in edges:
        if _feasible(edge, intent.hard_constraints):
            adjacency[edge.from_node_id].append((edge.to_node_id, edge))
            adjacency[edge.to_node_id].append((edge.from_node_id, edge))

    start_id = node_by_code[intent.start_code].id
    target_id = node_by_code[intent.destination_code].id
    start_state = (start_id, False)
    distance: dict[tuple[int, bool], float] = {start_state: 0.0}
    previous: dict[tuple[int, bool], tuple[tuple[int, bool], int]] = {}
    queue: list[tuple[float, int, bool]] = [(0.0, start_id, False)]
    final_state: tuple[int, bool] | None = None

    while queue:
        current_cost, node_id, used_elevator = heapq.heappop(queue)
        state = (node_id, used_elevator)
        if current_cost != distance.get(state, inf):
            continue
        if node_id == target_id and (
            not intent.hard_constraints.require_elevator or used_elevator
        ):
            final_state = state
            break
        for neighbor_id, edge in adjacency.get(node_id, []):
            next_used = used_elevator or edge.edge_type == "elevator"
            next_state = (neighbor_id, next_used)
            candidate = round(current_cost + _cost(edge, intent.soft_preferences), 6)
            if candidate < distance.get(next_state, inf):
                distance[next_state] = candidate
                previous[next_state] = (state, edge.id)
                heapq.heappush(queue, (candidate, neighbor_id, next_used))

    if final_state is None:
        raise NoRouteError("No route satisfies all hard constraints in the current graph state.")

    node_ids = [final_state[0]]
    edge_ids: list[int] = []
    cursor = final_state
    while cursor != start_state:
        prior, edge_id = previous[cursor]
        edge_ids.append(edge_id)
        node_ids.append(prior[0])
        cursor = prior
    node_ids.reverse()
    edge_ids.reverse()
    edges_by_id = {edge.id: edge for edge in edges}
    nodes_by_id = {node.id: node for node in nodes}
    path_edges = [edges_by_id[edge_id] for edge_id in edge_ids]
    path_nodes = [nodes_by_id[node_id] for node_id in node_ids]
    return (
        PathResult(
            node_ids=node_ids,
            edge_ids=edge_ids,
            total_distance_m=round(sum(edge.distance_m for edge in path_edges), 2),
            total_cost=distance[final_state],
        ),
        path_edges,
        path_nodes,
    )


def verify_route(
    path: PathResult, edges: list[Edge], constraints: HardConstraints
) -> dict:
    """Re-check path continuity and constraints independently from Dijkstra."""

    errors: list[str] = []
    if len(path.node_ids) != len(edges) + 1:
        errors.append("Node/edge count is inconsistent.")
    for index, edge in enumerate(edges):
        pair = {path.node_ids[index], path.node_ids[index + 1]}
        if pair != {edge.from_node_id, edge.to_node_id}:
            errors.append(f"Edge {edge.id} does not connect path positions {index}-{index + 1}.")
        if not _feasible(edge, constraints):
            errors.append(f"Edge {edge.id} violates a hard constraint or is closed.")
    if constraints.require_elevator and not any(edge.edge_type == "elevator" for edge in edges):
        errors.append("Required elevator is absent.")
    return {
        "passed": not errors,
        "checks": ["continuity", "edge-open-state", "accessibility", "minimum-width", "elevator"],
        "errors": errors,
    }
