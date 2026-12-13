"""Remove the redundant username unique constraint.

Revision ID: 0004_username_unique_cleanup
Revises: 0003_ai_job_results
"""

from alembic import op
import sqlalchemy as sa

revision = "0004_username_unique_cleanup"
down_revision = "0003_ai_job_results"
branch_labels = None
depends_on = None


def _username_unique_index_exists() -> bool:
    inspector = sa.inspect(op.get_bind())
    return any(
        index["name"] == "ix_users_username"
        and index["column_names"] == ["username"]
        and index["unique"]
        for index in inspector.get_indexes("users")
    )


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    constraint_exists = any(
        constraint["name"] == "users_username_key"
        and constraint["column_names"] == ["username"]
        for constraint in inspector.get_unique_constraints("users")
    )
    if not constraint_exists or not _username_unique_index_exists():
        raise RuntimeError(
            "Expected users_username_key and unique ix_users_username before "
            "removing the redundant constraint."
        )

    op.drop_constraint("users_username_key", "users", type_="unique")


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    constraint_exists = any(
        constraint["name"] == "users_username_key"
        for constraint in inspector.get_unique_constraints("users")
    )
    if constraint_exists or not _username_unique_index_exists():
        raise RuntimeError(
            "Cannot restore users_username_key because the expected username "
            "uniqueness objects are not in the expected state."
        )

    op.create_unique_constraint(
        "users_username_key",
        "users",
        ["username"],
    )
