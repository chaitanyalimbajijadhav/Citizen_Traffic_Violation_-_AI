"""Persist AI job ids and all detections for idempotent worker results.

Revision ID: 0003_ai_job_results
Revises: 0002_citizen_and_workflow
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_ai_job_results"
down_revision = "0002_citizen_and_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ai_results", sa.Column("job_id", sa.String(36), nullable=True))
    op.add_column("ai_results", sa.Column("detections_json", sa.Text(), nullable=True))
    op.create_index("ix_ai_results_job_id", "ai_results", ["job_id"], unique=True)


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would discard AI job and detection data; use an explicit "
        "data migration after a verified backup."
    )
