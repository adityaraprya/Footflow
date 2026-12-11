"""Add product quality checklists, inspections and pair defects.

Revision ID: 0006_quality_control
Revises: 0005_factory_scheduling
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0006_quality_control"
down_revision = "0005_factory_scheduling"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "quality_checklist_items" not in existing:
        op.create_table(
            "quality_checklist_items",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("product_id", sa.String(36), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("code", sa.String(60), nullable=False),
            sa.Column("label", sa.String(180), nullable=False),
            sa.Column("instructions", sa.Text()),
            sa.Column("is_required", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.UniqueConstraint("product_id", "code", name="uq_quality_check_product_code"),
        )
        op.create_index("ix_quality_checklist_items_product_id", "quality_checklist_items", ["product_id"])
    if "quality_inspections" not in existing:
        op.create_table(
            "quality_inspections",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("pair_id", sa.String(36), sa.ForeignKey("pair_units.id"), nullable=False),
            sa.Column("inspector_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("outcome", sa.String(20), nullable=False),
            sa.Column("notes", sa.Text()),
            sa.Column("inspected_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_quality_inspections_pair_id", "quality_inspections", ["pair_id"])
    if "quality_inspection_results" not in existing:
        op.create_table(
            "quality_inspection_results",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("inspection_id", sa.String(36), sa.ForeignKey("quality_inspections.id", ondelete="CASCADE"), nullable=False),
            sa.Column("checklist_item_id", sa.String(36), sa.ForeignKey("quality_checklist_items.id"), nullable=False),
            sa.Column("result", sa.String(20), nullable=False),
            sa.Column("notes", sa.Text()),
            sa.UniqueConstraint("inspection_id", "checklist_item_id", name="uq_quality_result_item"),
        )
        op.create_index("ix_quality_inspection_results_inspection_id", "quality_inspection_results", ["inspection_id"])
    if "pair_defects" not in existing:
        op.create_table(
            "pair_defects",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("pair_id", sa.String(36), sa.ForeignKey("pair_units.id"), nullable=False),
            sa.Column("inspection_id", sa.String(36), sa.ForeignKey("quality_inspections.id"), nullable=False),
            sa.Column("defect_code", sa.String(60), nullable=False),
            sa.Column("category", sa.String(40), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("severity", sa.String(20), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("resolution_notes", sa.Text()),
            sa.Column("resolved_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("resolved_at", sa.DateTime(timezone=True)),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_pair_defects_pair_id", "pair_defects", ["pair_id"])
        op.create_index("ix_pair_defects_inspection_id", "pair_defects", ["inspection_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "pair_defects" in existing:
        op.drop_table("pair_defects")
    if "quality_inspection_results" in existing:
        op.drop_table("quality_inspection_results")
    if "quality_inspections" in existing:
        op.drop_table("quality_inspections")
    if "quality_checklist_items" in existing:
        op.drop_table("quality_checklist_items")
