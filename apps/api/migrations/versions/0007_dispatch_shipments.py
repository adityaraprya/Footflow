"""Add outbound shipments, pair allocations and tracking events.

Revision ID: 0007_dispatch_shipments
Revises: 0006_quality_control
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0007_dispatch_shipments"
down_revision = "0006_quality_control"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "shipments" not in existing:
        op.create_table(
            "shipments",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("shipment_number", sa.String(40), nullable=False),
            sa.Column("order_id", sa.String(36), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("carrier", sa.String(120), nullable=False),
            sa.Column("tracking_number", sa.String(160)),
            sa.Column("dispatch_reference", sa.String(120)),
            sa.Column("status", sa.String(30), nullable=False, server_default="dispatched"),
            sa.Column("notes", sa.Text()),
            sa.Column("dispatched_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("delivered_at", sa.DateTime(timezone=True)),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("shipment_number", name="uq_shipment_number"),
        )
        op.create_index("ix_shipments_shipment_number", "shipments", ["shipment_number"])
        op.create_index("ix_shipments_order_id", "shipments", ["order_id"])
        op.create_index("ix_shipments_tracking_number", "shipments", ["tracking_number"])
    if "shipment_pairs" not in existing:
        op.create_table(
            "shipment_pairs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("shipment_id", sa.String(36), sa.ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False),
            sa.Column("pair_id", sa.String(36), sa.ForeignKey("pair_units.id"), nullable=False),
            sa.UniqueConstraint("pair_id", name="uq_shipment_pair_pair"),
            sa.UniqueConstraint("shipment_id", "pair_id", name="uq_shipment_pair_link"),
        )
        op.create_index("ix_shipment_pairs_shipment_id", "shipment_pairs", ["shipment_id"])
        op.create_index("ix_shipment_pairs_pair_id", "shipment_pairs", ["pair_id"])
    if "shipment_tracking_events" not in existing:
        op.create_table(
            "shipment_tracking_events",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("shipment_id", sa.String(36), sa.ForeignKey("shipments.id", ondelete="CASCADE"), nullable=False),
            sa.Column("event_code", sa.String(40), nullable=False),
            sa.Column("description", sa.String(500), nullable=False),
            sa.Column("location", sa.String(180)),
            sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("recorded_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        )
        op.create_index("ix_shipment_tracking_events_shipment_id", "shipment_tracking_events", ["shipment_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "shipment_tracking_events" in existing:
        op.drop_table("shipment_tracking_events")
    if "shipment_pairs" in existing:
        op.drop_table("shipment_pairs")
    if "shipments" in existing:
        op.drop_table("shipments")
