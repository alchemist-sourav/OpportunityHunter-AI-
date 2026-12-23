"""GSD-M3: Durable background job architecture.

Revision ID: 0006_job_claims_and_lifecycle
Revises: 0005_rls_and_roles
Create Date: 2026-12-21 18:00:00.000000
"""

import sqlalchemy as sa

from alembic import op


revision = "0006_job_claims_and_lifecycle"
down_revision = "0005_rls_and_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "attempt_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Monotonically incremented per attempt; reset on status change to pending",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "max_attempts",
            sa.Integer(),
            nullable=False,
            server_default="2",
            comment="Maximum retry attempts from discovery_max_retries config",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "next_retry_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Earliest timestamp this job may be retried; NULL when not applicable",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "claimed_by",
            sa.String(length=36),
            nullable=True,
            comment="user_id or worker identifier that currently claims this job; NULL when unclaimed",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "claim_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Lease expiration; after this time the claim is stale and can be re-assigned",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "claim_generation",
            sa.Integer(),
            nullable=False,
            server_default="0",
            comment="Monotonically increasing fencing token; every successful claim increments it",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
            comment="Last error message from failed attempt; persisted for diagnostics",
        ),
    )
    op.add_column(
        "discovery_jobs",
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=True,
            comment="Timestamp when job transitioned to 'running' state",
        ),
    )


def downgrade() -> None:
    op.drop_column("discovery_jobs", "started_at")
    op.drop_column("discovery_jobs", "last_error")
    op.drop_column("discovery_jobs", "claim_generation")
    op.drop_column("discovery_jobs", "claimed_by")
    op.drop_column("discovery_jobs", "claim_expires_at")
    op.drop_column("discovery_jobs", "next_retry_at")
    op.drop_column("discovery_jobs", "max_attempts")
    op.drop_column("discovery_jobs", "attempt_count")
