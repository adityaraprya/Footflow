"""Merge the production-batch branch into the main schema history.

Revision ID: 0010_merge_heads
Revises: 0003_pair_batches, 0009_costing
"""
revision = "0010_merge_heads"
down_revision = ("0003_pair_batches", "0009_costing")
branch_labels = None
depends_on = None


def upgrade():
    # This is a graph-only merge. Both parent revisions already own their schema changes.
    pass


def downgrade():
    # A merge revision has no schema operations to reverse.
    pass
