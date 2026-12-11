"""Add factory material inventory, suppliers, movements and reservations.

Revision ID: 0003_inventory
Revises: 0002_product_catalogue
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_inventory"
down_revision = "0002_product_catalogue"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "materials" not in existing:
        op.create_table(
            "materials",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("sku", sa.String(80), nullable=False, unique=True),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("category", sa.String(30), nullable=False),
            sa.Column("unit", sa.String(20), nullable=False),
            sa.Column("leather_type", sa.String(100)),
            sa.Column("colour", sa.String(80)),
            sa.Column("grade", sa.String(40)),
            sa.Column("reorder_level", sa.Numeric(14, 3), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_materials_sku", "materials", ["sku"], unique=True)

    if "suppliers" not in existing:
        op.create_table(
            "suppliers",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("contact_name", sa.String(160)),
            sa.Column("email", sa.String(254)),
            sa.Column("phone", sa.String(30)),
            sa.Column("address", sa.Text()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_suppliers_name", "suppliers", ["name"])

    if "stock_movements" not in existing:
        op.create_table(
            "stock_movements",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("material_id", sa.String(36), sa.ForeignKey("materials.id"), nullable=False),
            sa.Column("movement_type", sa.String(20), nullable=False),
            sa.Column("quantity_delta", sa.Numeric(14, 3), nullable=False),
            sa.Column("unit_cost", sa.Numeric(14, 4)),
            sa.Column("supplier_id", sa.String(36), sa.ForeignKey("suppliers.id")),
            sa.Column("order_id", sa.String(36), sa.ForeignKey("orders.id")),
            sa.Column("reference", sa.String(120)),
            sa.Column("notes", sa.Text()),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_stock_movements_material_id", "stock_movements", ["material_id"])
        op.create_index("ix_stock_movements_order_id", "stock_movements", ["order_id"])

    if "material_reservations" not in existing:
        op.create_table(
            "material_reservations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("material_id", sa.String(36), sa.ForeignKey("materials.id"), nullable=False),
            sa.Column("order_id", sa.String(36), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
            sa.Column("issued_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column("notes", sa.Text()),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_material_reservations_material_id", "material_reservations", ["material_id"])
        op.create_index("ix_material_reservations_order_id", "material_reservations", ["order_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "material_reservations" in existing:
        op.drop_table("material_reservations")
    if "stock_movements" in existing:
        op.drop_table("stock_movements")
    if "suppliers" in existing:
        op.drop_table("suppliers")
    if "materials" in existing:
        op.drop_table("materials")
