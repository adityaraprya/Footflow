"""Add manufacturing costing assumptions and order cost entries.

Revision ID: 0009_costing
Revises: 0008_procurement
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0009_costing"
down_revision = "0008_procurement"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    if "selling_price_per_pair" not in {column["name"] for column in inspector.get_columns("order_items")}:
        op.add_column("order_items", sa.Column("selling_price_per_pair", sa.Numeric(14, 2), nullable=True))
    existing = set(inspector.get_table_names())
    if "factory_costing_assumptions" not in existing:
        op.create_table(
            "factory_costing_assumptions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
            sa.Column("labour_rate_per_hour", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("overhead_per_pair", sa.Numeric(14, 2), nullable=False, server_default="0"),
            sa.Column("updated_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
    if "order_cost_entries" not in existing:
        op.create_table(
            "order_cost_entries",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("order_id", sa.String(36), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
            sa.Column("order_item_id", sa.String(36), sa.ForeignKey("order_items.id", ondelete="SET NULL")),
            sa.Column("cost_type", sa.String(24), nullable=False),
            sa.Column("description", sa.String(300), nullable=False),
            sa.Column("labour_minutes", sa.Numeric(14, 2)),
            sa.Column("hourly_rate", sa.Numeric(14, 2)),
            sa.Column("amount", sa.Numeric(14, 2), nullable=False),
            sa.Column("recorded_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_order_cost_entries_order_id", "order_cost_entries", ["order_id"])
        op.create_index("ix_order_cost_entries_order_item_id", "order_cost_entries", ["order_item_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "order_cost_entries" in existing:
        op.drop_table("order_cost_entries")
    if "factory_costing_assumptions" in existing:
        op.drop_table("factory_costing_assumptions")
    columns = {column["name"] for column in inspect(op.get_bind()).get_columns("order_items")}
    if "selling_price_per_pair" in columns:
        op.drop_column("order_items", "selling_price_per_pair")
