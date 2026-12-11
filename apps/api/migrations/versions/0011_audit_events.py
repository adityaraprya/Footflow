"""Create immutable audit event storage.

Revision ID: 0011_audit_events
Revises: 0010_merge_heads
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0011_audit_events"
down_revision = "0010_merge_heads"
branch_labels = None
depends_on = None


def upgrade():
    inspector = inspect(op.get_bind())
    if "audit_events" not in set(inspector.get_table_names()):
        op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("actor_id", sa.String(length=36)),
        sa.Column("order_id", sa.String(length=36)),
        sa.Column("pair_id", sa.String(length=36)),
        sa.Column("before_json", sa.Text(), nullable=True),
        sa.Column("after_json", sa.Text(), nullable=True),
        sa.Column("request_id", sa.String(length=100), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    inspector = inspect(op.get_bind())
    existing_indexes = {index["name"] for index in inspector.get_indexes("audit_events")}
    for column in ("action", "entity_type", "entity_id", "actor_id", "order_id", "pair_id", "request_id"):
        index_name = f"ix_audit_events_{column}"
        if index_name not in existing_indexes:
            op.create_index(index_name, "audit_events", [column])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("""
            CREATE FUNCTION footflow_reject_audit_mutation() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'audit_events is append-only';
            END;
            $$ LANGUAGE plpgsql
        """)
        op.execute("""
            CREATE TRIGGER trg_audit_events_immutable
            BEFORE UPDATE OR DELETE ON audit_events
            FOR EACH ROW EXECUTE FUNCTION footflow_reject_audit_mutation()
        """)
    elif bind.dialect.name == "sqlite":
        op.execute("""
            CREATE TRIGGER trg_audit_events_no_update
            BEFORE UPDATE ON audit_events
            BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END
        """)
        op.execute("""
            CREATE TRIGGER trg_audit_events_no_delete
            BEFORE DELETE ON audit_events
            BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END
        """)


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_immutable ON audit_events")
        op.execute("DROP FUNCTION IF EXISTS footflow_reject_audit_mutation()")
    elif bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_no_update")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_no_delete")
    for column in ("action", "entity_type", "entity_id", "actor_id", "order_id", "pair_id", "request_id"):
        op.drop_index(f"ix_audit_events_{column}", table_name="audit_events")
    op.drop_table("audit_events")
