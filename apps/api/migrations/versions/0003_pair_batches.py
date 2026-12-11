"""Create production batch tracking structures.

Revision ID: 0003_pair_batches
Revises: 0002_product_catalogue
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_pair_batches"
down_revision = "0002_product_catalogue"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())
    if "production_batches" not in tables:
        op.create_table(
            "production_batches",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("batch_code", sa.String(80), nullable=False),
            sa.Column("stage", sa.String(80), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="completed"),
            sa.Column("notes", sa.Text()),
            sa.Column("recorded_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_production_batches_batch_code", "production_batches", ["batch_code"], unique=True)
    inspector = inspect(bind)
    if "production_batch_pairs" not in inspector.get_table_names():
        op.create_table(
            "production_batch_pairs",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("batch_id", sa.String(36), sa.ForeignKey("production_batches.id", ondelete="CASCADE"), nullable=False),
            sa.Column("pair_id", sa.String(36), sa.ForeignKey("pair_units.id", ondelete="CASCADE"), nullable=False),
            sa.UniqueConstraint("batch_id", "pair_id", name="uq_batch_pair"),
        )
        op.create_index("ix_production_batch_pairs_batch_id", "production_batch_pairs", ["batch_id"])
        op.create_index("ix_production_batch_pairs_pair_id", "production_batch_pairs", ["pair_id"])
    inspector = inspect(bind)
    if "batch_id" not in {c["name"] for c in inspector.get_columns("production_events")}:
        op.add_column("production_events", sa.Column("batch_id", sa.String(36), sa.ForeignKey("production_batches.id", ondelete="SET NULL")))
        op.create_index("ix_production_events_batch_id", "production_events", ["batch_id"])

def downgrade():
    op.drop_index("ix_production_events_batch_id", table_name="production_events")
    op.drop_column("production_events", "batch_id")
    op.drop_table("production_batch_pairs")
    op.drop_index("ix_production_batches_batch_code", table_name="production_batches")
    op.drop_table("production_batches")
