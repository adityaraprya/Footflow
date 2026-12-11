"""Add workstations, operators, shifts and workstation schedules.

Revision ID: 0005_factory_scheduling
Revises: 0004_production_planning
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0005_factory_scheduling"
down_revision = "0004_production_planning"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "workstations" not in existing:
        op.create_table(
            "workstations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("code", sa.String(40), nullable=False, unique=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("department", sa.String(80), nullable=False),
            sa.Column("parallel_capacity", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_workstations_code", "workstations", ["code"])
    if "factory_operators" not in existing:
        op.create_table(
            "factory_operators",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("employee_code", sa.String(40), nullable=False, unique=True),
            sa.Column("full_name", sa.String(160), nullable=False),
            sa.Column("skill_department", sa.String(80), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_factory_operators_employee_code", "factory_operators", ["employee_code"])
    if "factory_shifts" not in existing:
        op.create_table(
            "factory_shifts",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("name", sa.String(80), nullable=False),
            sa.Column("weekday", sa.Integer(), nullable=False),
            sa.Column("start_time", sa.String(5), nullable=False),
            sa.Column("end_time", sa.String(5), nullable=False),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.UniqueConstraint("weekday", "name", name="uq_factory_shift_day_name"),
        )
    if "workstation_schedules" not in existing:
        op.create_table(
            "workstation_schedules",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("production_plan_id", sa.String(36), sa.ForeignKey("production_plans.id", ondelete="CASCADE"), nullable=False),
            sa.Column("workstation_id", sa.String(36), sa.ForeignKey("workstations.id"), nullable=False),
            sa.Column("operator_id", sa.String(36), sa.ForeignKey("factory_operators.id")),
            sa.Column("stage_code", sa.String(80), nullable=False),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="scheduled"),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_workstation_schedules_production_plan_id", "workstation_schedules", ["production_plan_id"])
        op.create_index("ix_workstation_schedules_workstation_id", "workstation_schedules", ["workstation_id"])


def downgrade():
    existing = set(inspect(op.get_bind()).get_table_names())
    if "workstation_schedules" in existing:
        op.drop_table("workstation_schedules")
    if "factory_shifts" in existing:
        op.drop_table("factory_shifts")
    if "factory_operators" in existing:
        op.drop_table("factory_operators")
    if "workstations" in existing:
        op.drop_table("workstations")
