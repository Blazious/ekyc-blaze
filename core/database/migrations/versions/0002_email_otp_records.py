"""add email column to otp records

Revision ID: 0002_email_otp_records
Revises: 0001_initial
Create Date: 2026-04-25
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0002_email_otp_records"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("otp_records", sa.Column("email", sa.String(length=255), nullable=True))
    op.execute("UPDATE otp_records SET email = phone_number WHERE email IS NULL")
    op.alter_column("otp_records", "email", nullable=False)
    op.create_index("ix_otp_records_email", "otp_records", ["email"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_otp_records_email", table_name="otp_records")
    op.drop_column("otp_records", "email")
