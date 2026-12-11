"""Add product catalogue description and active flag.

Revision ID: 0002_product_catalogue
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_product_catalogue"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    inspector = inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("products")}
    if "description" not in columns:
        op.add_column("products", sa.Column("description", sa.Text(), nullable=True))
    if "is_active" not in columns:
        op.add_column("products", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))

def downgrade():
    inspector = inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("products")}
    if "is_active" in columns:
        op.drop_column("products", "is_active")
    if "description" in columns:
        op.drop_column("products", "description")
