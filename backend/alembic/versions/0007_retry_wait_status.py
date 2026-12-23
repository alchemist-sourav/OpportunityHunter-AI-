"""Align discovery_jobs status check constraint with the model.

The DiscoveryJob model and discovery_orchestrator use the 'retry_wait'
lifecycle status, but the constraint created in 0002 only allows
('pending', 'running', 'completed', 'failed', 'cancelled').  This
revision reconciles the database constraint with the model.

Revision ID: 0007_retry_wait_status
Revises: 0006_job_claims_and_lifecycle
Create Date: 2026-12-22
"""

from alembic import op


revision = "0007_retry_wait_status"
down_revision = "0006_job_claims_and_lifecycle"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_discovery_jobs_status", "discovery_jobs", type_="check")
    op.create_check_constraint(
        "ck_discovery_jobs_status",
        "discovery_jobs",
        "status IN ('pending', 'running', 'retry_wait', 'completed', 'failed', 'cancelled')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_discovery_jobs_status", "discovery_jobs", type_="check")
    op.create_check_constraint(
        "ck_discovery_jobs_status",
        "discovery_jobs",
        "status IN ('pending', 'running', 'completed', 'failed', 'cancelled')",
    )
