"""Initial KYC schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-03-31
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    kyc_job_status = sa.Enum(
        "pending",
        "processing",
        "completed",
        "failed",
        name="kyc_job_status",
    )
    kyc_score_band = sa.Enum(
        "unverified",
        "low",
        "partial",
        "verified",
        name="kyc_score_band",
    )
    kyc_signal_type = sa.Enum(
        "ocr",
        "face_match",
        "mpesa",
        "otp",
        "device_fingerprint",
        "profile",
        name="kyc_signal_type",
    )
    kyc_signal_status = sa.Enum(
        "passed",
        "failed",
        "skipped",
        "pending",
        name="kyc_signal_status",
    )

    kyc_job_status.create(bind=bind, checkfirst=True)
    kyc_score_band.create(bind=bind, checkfirst=True)
    kyc_signal_type.create(bind=bind, checkfirst=True)
    kyc_signal_status.create(bind=bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "kyc_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "status",
            kyc_job_status,
            nullable=False,
            server_default=sa.text("'pending'::kyc_job_status"),
        ),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column(
            "score_band",
            kyc_score_band,
            nullable=False,
            server_default=sa.text("'unverified'::kyc_score_band"),
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("pdf_unlock_scheme", sa.String(length=64), nullable=True),
        sa.Column("pdf_unlock_code", sa.String(length=128), nullable=True),
        sa.Column("email_sent", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.CheckConstraint(
            "score IS NULL OR (score >= 0 AND score <= 100)",
            name="ck_kyc_jobs_score_range",
        ),
    )

    op.create_table(
        "kyc_signals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "kyc_job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("kyc_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("signal_type", kyc_signal_type, nullable=False),
        sa.Column("status", kyc_signal_status, nullable=False),
        sa.Column("score_awarded", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "result_data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "device_fingerprints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "kyc_job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("kyc_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("fingerprint_hash", sa.String(length=128), nullable=False),
        sa.Column(
            "raw_signals",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("is_trusted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
    )

    op.create_table(
        "otp_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phone_number", sa.String(length=32), nullable=False),
        sa.Column("code_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
    )


def downgrade() -> None:
    bind = op.get_bind()

    op.drop_table("otp_records")
    op.drop_table("device_fingerprints")
    op.drop_table("kyc_signals")
    op.drop_table("kyc_jobs")
    op.drop_table("users")

    kyc_signal_status = sa.Enum(
        "passed",
        "failed",
        "skipped",
        "pending",
        name="kyc_signal_status",
    )
    kyc_signal_status.drop(bind=bind, checkfirst=True)

    kyc_signal_type = sa.Enum(
        "ocr",
        "face_match",
        "mpesa",
        "otp",
        "device_fingerprint",
        "profile",
        name="kyc_signal_type",
    )
    kyc_signal_type.drop(bind=bind, checkfirst=True)

    kyc_score_band = sa.Enum(
        "unverified",
        "low",
        "partial",
        "verified",
        name="kyc_score_band",
    )
    kyc_score_band.drop(bind=bind, checkfirst=True)

    kyc_job_status = sa.Enum(
        "pending",
        "processing",
        "completed",
        "failed",
        name="kyc_job_status",
    )
    kyc_job_status.drop(bind=bind, checkfirst=True)

