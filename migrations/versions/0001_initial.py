"""Initial AccessPath relational schema."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "buildings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("graph_version", sa.Integer(), nullable=False),
    )
    op.create_table(
        "floors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("building_id", sa.Integer(), sa.ForeignKey("buildings.id"), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
    )
    op.create_table(
        "nodes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("floor_id", sa.Integer(), sa.ForeignKey("floors.id"), nullable=False),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
    )
    op.create_index("ix_nodes_code", "nodes", ["code"])
    op.create_table(
        "edges",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("building_id", sa.Integer(), sa.ForeignKey("buildings.id"), nullable=False),
        sa.Column("from_node_id", sa.Integer(), sa.ForeignKey("nodes.id"), nullable=False),
        sa.Column("to_node_id", sa.Integer(), sa.ForeignKey("nodes.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("distance_m", sa.Float(), nullable=False),
        sa.Column("edge_type", sa.String(30), nullable=False),
        sa.Column("accessible", sa.Boolean(), nullable=False),
        sa.Column("width_m", sa.Float(), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
    )
    op.create_index("ix_edges_building_id", "edges", ["building_id"])
    op.create_table(
        "edge_features",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("edge_id", sa.Integer(), sa.ForeignKey("edges.id"), nullable=False),
        sa.Column("key", sa.String(50), nullable=False),
        sa.Column("value", sa.String(120), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
    )
    op.create_table(
        "edge_audits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("edge_id", sa.Integer(), sa.ForeignKey("edges.id"), nullable=False),
        sa.Column("old_open", sa.Boolean(), nullable=False),
        sa.Column("new_open", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("graph_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_edge_audits_edge_id", "edge_audits", ["edge_id"])
    op.create_table(
        "route_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("building_id", sa.Integer(), sa.ForeignKey("buildings.id"), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("start_code", sa.String(40), nullable=False),
        sa.Column("destination_code", sa.String(40), nullable=False),
        sa.Column("constraints", sa.JSON(), nullable=False),
        sa.Column("preferences", sa.JSON(), nullable=False),
        sa.Column("path_node_codes", sa.JSON(), nullable=False),
        sa.Column("path_edge_ids", sa.JSON(), nullable=False),
        sa.Column("total_cost", sa.Float(), nullable=False),
        sa.Column("graph_version", sa.Integer(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("verification_details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("route_records")
    op.drop_index("ix_edge_audits_edge_id", table_name="edge_audits")
    op.drop_table("edge_audits")
    op.drop_table("edge_features")
    op.drop_index("ix_edges_building_id", table_name="edges")
    op.drop_table("edges")
    op.drop_index("ix_nodes_code", table_name="nodes")
    op.drop_table("nodes")
    op.drop_table("floors")
    op.drop_table("buildings")
