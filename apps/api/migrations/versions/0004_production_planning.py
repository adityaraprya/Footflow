"""Add product routing, bills of materials and order-item production plans.

Revision ID: 0004_production_planning
Revises: 0003_inventory
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0004_production_planning"
down_revision = "0003_inventory"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "product_route_stages" not in existing:
        op.create_table(
            "product_route_stages",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("product_id", sa.String(36), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("stage_code", sa.String(80), nullable=False),
            sa.Column("stage_name", sa.String(120), nullable=False),
            sa.Column("sequence", sa.Integer(), nullable=False),
            sa.Column("estimated_minutes_per_pair", sa.Numeric(10, 2), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("product_id", "sequence", name="uq_product_route_sequence"),
        )
        op.create_index("ix_product_route_stages_product_id", "product_route_stages", ["product_id"])
    if "product_bom" not in existing:
        op.create_table(
            "product_bom",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("product_id", sa.String(36), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("material_id", sa.String(36), sa.ForeignKey("materials.id"), nullable=False),
            sa.Column("quantity_per_pair", sa.Numeric(14, 4), nullable=False),
            sa.Column("wastage_percent", sa.Numeric(6, 2), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("product_id", "material_id", name="uq_product_bom_material"),
        )
        op.create_index("ix_product_bom_product_id", "product_bom", ["product_id"])
    if "production_plans" not in existing:
        op.create_table(
            "production_plans",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("order_item_id", sa.String(36), sa.ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("planned_start_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("planned_end_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("estimated_labor_minutes", sa.Numeric(14, 2), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="planned"),
            sa.Column("notes", sa.Text()),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_production_plans_order_item_id", "production_plans", ["order_item_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "production_plans" in existing:
        op.drop_table("production_plans")
    if "product_bom" in existing:
        op.drop_table("product_bom")
    if "product_route_stages" in existing:
        op.drop_table("product_route_stages")
