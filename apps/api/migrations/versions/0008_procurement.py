"""Add supplier quotations, purchase orders and goods receipts.

Revision ID: 0008_procurement
Revises: 0007_dispatch_shipments
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0008_procurement"
down_revision = "0007_dispatch_shipments"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "supplier_quotations" not in existing:
        op.create_table(
            "supplier_quotations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("quotation_number", sa.String(40), nullable=False),
            sa.Column("supplier_id", sa.String(36), sa.ForeignKey("suppliers.id"), nullable=False),
            sa.Column("valid_until", sa.DateTime(timezone=True)),
            sa.Column("lead_time_days", sa.Integer()),
            sa.Column("payment_terms", sa.String(240)),
            sa.Column("notes", sa.Text()),
            sa.Column("status", sa.String(20), nullable=False, server_default="received"),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("quotation_number", name="uq_supplier_quotation_number"),
        )
        op.create_index("ix_supplier_quotations_quotation_number", "supplier_quotations", ["quotation_number"])
        op.create_index("ix_supplier_quotations_supplier_id", "supplier_quotations", ["supplier_id"])
    if "supplier_quotation_lines" not in existing:
        op.create_table(
            "supplier_quotation_lines",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("quotation_id", sa.String(36), sa.ForeignKey("supplier_quotations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("material_id", sa.String(36), sa.ForeignKey("materials.id"), nullable=False),
            sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
            sa.Column("minimum_order_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"),
            sa.Column("lead_time_days", sa.Integer()),
            sa.Column("notes", sa.Text()),
            sa.UniqueConstraint("quotation_id", "material_id", name="uq_supplier_quote_material"),
        )
        op.create_index("ix_supplier_quotation_lines_quotation_id", "supplier_quotation_lines", ["quotation_id"])
        op.create_index("ix_supplier_quotation_lines_material_id", "supplier_quotation_lines", ["material_id"])
    if "purchase_orders" not in existing:
        op.create_table(
            "purchase_orders",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("po_number", sa.String(40), nullable=False),
            sa.Column("supplier_id", sa.String(36), sa.ForeignKey("suppliers.id"), nullable=False),
            sa.Column("quotation_id", sa.String(36), sa.ForeignKey("supplier_quotations.id")),
            sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
            sa.Column("expected_delivery_at", sa.DateTime(timezone=True)),
            sa.Column("payment_terms", sa.String(240)),
            sa.Column("notes", sa.Text()),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("approved_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("approved_at", sa.DateTime(timezone=True)),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("po_number", name="uq_purchase_order_number"),
        )
        op.create_index("ix_purchase_orders_po_number", "purchase_orders", ["po_number"])
        op.create_index("ix_purchase_orders_supplier_id", "purchase_orders", ["supplier_id"])
    if "purchase_order_lines" not in existing:
        op.create_table(
            "purchase_order_lines",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("purchase_order_id", sa.String(36), sa.ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False),
            sa.Column("material_id", sa.String(36), sa.ForeignKey("materials.id"), nullable=False),
            sa.Column("quotation_line_id", sa.String(36), sa.ForeignKey("supplier_quotation_lines.id")),
            sa.Column("ordered_quantity", sa.Numeric(14, 3), nullable=False),
            sa.Column("received_quantity", sa.Numeric(14, 3), nullable=False, server_default="0"),
            sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
            sa.Column("notes", sa.Text()),
        )
        op.create_index("ix_purchase_order_lines_purchase_order_id", "purchase_order_lines", ["purchase_order_id"])
        op.create_index("ix_purchase_order_lines_material_id", "purchase_order_lines", ["material_id"])
    if "goods_receipts" not in existing:
        op.create_table(
            "goods_receipts",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("grn_number", sa.String(40), nullable=False),
            sa.Column("purchase_order_id", sa.String(36), sa.ForeignKey("purchase_orders.id"), nullable=False),
            sa.Column("supplier_delivery_note", sa.String(120)),
            sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("received_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("notes", sa.Text()),
            sa.UniqueConstraint("grn_number", name="uq_goods_receipt_number"),
        )
        op.create_index("ix_goods_receipts_grn_number", "goods_receipts", ["grn_number"])
        op.create_index("ix_goods_receipts_purchase_order_id", "goods_receipts", ["purchase_order_id"])
    if "goods_receipt_lines" not in existing:
        op.create_table(
            "goods_receipt_lines",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("goods_receipt_id", sa.String(36), sa.ForeignKey("goods_receipts.id", ondelete="CASCADE"), nullable=False),
            sa.Column("purchase_order_line_id", sa.String(36), sa.ForeignKey("purchase_order_lines.id"), nullable=False),
            sa.Column("received_quantity", sa.Numeric(14, 3), nullable=False),
            sa.Column("accepted_quantity", sa.Numeric(14, 3), nullable=False),
            sa.Column("rejected_quantity", sa.Numeric(14, 3), nullable=False),
            sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
            sa.Column("notes", sa.Text()),
        )
        op.create_index("ix_goods_receipt_lines_goods_receipt_id", "goods_receipt_lines", ["goods_receipt_id"])
        op.create_index("ix_goods_receipt_lines_purchase_order_line_id", "goods_receipt_lines", ["purchase_order_line_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    for table in ("goods_receipt_lines", "goods_receipts", "purchase_order_lines", "purchase_orders", "supplier_quotation_lines", "supplier_quotations"):
        if table in existing:
            op.drop_table(table)
