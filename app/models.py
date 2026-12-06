"""Relational domain model for buildings, graph state, and route evidence."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Building(Base):
    __tablename__ = "buildings"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    graph_version: Mapped[int] = mapped_column(Integer, default=1)
    floors: Mapped[list[Floor]] = relationship(back_populates="building")


class Floor(Base):
    __tablename__ = "floors"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"))
    level: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(80))
    building: Mapped[Building] = relationship(back_populates="floors")
    nodes: Mapped[list[Node]] = relationship(back_populates="floor")


class Node(Base):
    __tablename__ = "nodes"
    id: Mapped[int] = mapped_column(primary_key=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id"))
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(40), default="waypoint")
    x: Mapped[float] = mapped_column(Float, default=0)
    y: Mapped[float] = mapped_column(Float, default=0)
    floor: Mapped[Floor] = relationship(back_populates="nodes")


class Edge(Base):
    __tablename__ = "edges"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"), index=True)
    from_node_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    to_node_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"))
    name: Mapped[str] = mapped_column(String(120))
    distance_m: Mapped[float] = mapped_column(Float)
    edge_type: Mapped[str] = mapped_column(String(30), default="corridor")
    accessible: Mapped[bool] = mapped_column(Boolean, default=True)
    width_m: Mapped[float] = mapped_column(Float, default=1.5)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    from_node: Mapped[Node] = relationship(foreign_keys=[from_node_id])
    to_node: Mapped[Node] = relationship(foreign_keys=[to_node_id])
    features: Mapped[list[EdgeFeature]] = relationship(
        back_populates="edge", cascade="all, delete-orphan"
    )


class EdgeFeature(Base):
    __tablename__ = "edge_features"
    id: Mapped[int] = mapped_column(primary_key=True)
    edge_id: Mapped[int] = mapped_column(ForeignKey("edges.id"))
    key: Mapped[str] = mapped_column(String(50))
    value: Mapped[str] = mapped_column(String(120))
    evidence: Mapped[str] = mapped_column(Text)
    edge: Mapped[Edge] = relationship(back_populates="features")


class EdgeAudit(Base):
    __tablename__ = "edge_audits"
    id: Mapped[int] = mapped_column(primary_key=True)
    edge_id: Mapped[int] = mapped_column(ForeignKey("edges.id"), index=True)
    old_open: Mapped[bool] = mapped_column(Boolean)
    new_open: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(String(120))
    graph_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RouteRecord(Base):
    __tablename__ = "route_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"))
    query: Mapped[str] = mapped_column(Text)
    start_code: Mapped[str] = mapped_column(String(40))
    destination_code: Mapped[str] = mapped_column(String(40))
    constraints: Mapped[dict] = mapped_column(JSON)
    preferences: Mapped[dict] = mapped_column(JSON)
    path_node_codes: Mapped[list] = mapped_column(JSON)
    path_edge_ids: Mapped[list] = mapped_column(JSON)
    total_cost: Mapped[float] = mapped_column(Float)
    graph_version: Mapped[int] = mapped_column(Integer)
    verified: Mapped[bool] = mapped_column(Boolean)
    verification_details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
