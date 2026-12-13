"""Add citizen profile, modern report fields, and status history.

Revision ID: 0002_citizen_and_workflow
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_citizen_and_workflow"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def _ensure_index(
    table_name: str,
    index_name: str,
    columns: list[str],
    *,
    unique: bool = False,
) -> None:
    inspector = sa.inspect(op.get_bind())
    if not any(index["name"] == index_name for index in inspector.get_indexes(table_name)):
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.String(100), nullable=True))
    op.add_column("users", sa.Column("email", sa.String(254), nullable=True))
    op.add_column("users", sa.Column("phone_number", sa.String(30), nullable=True))
    op.add_column(
        "users",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "users",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute("UPDATE users SET full_name = name WHERE full_name IS NULL")
    op.execute("UPDATE users SET role = upper(role)")
    op.execute("UPDATE users SET email = lower(email) WHERE email IS NOT NULL")
    op.execute(
        "UPDATE users SET email = lower(username) "
        "WHERE email IS NULL AND username LIKE '%@%'"
    )
    op.execute("UPDATE users SET is_active = CASE WHEN upper(status) = 'ACTIVE' THEN TRUE ELSE FALSE END")
    op.execute("UPDATE users SET updated_at = created_at")
    invalid_roles = op.get_bind().execute(
        sa.text("SELECT count(*) FROM users WHERE role NOT IN ('CITIZEN', 'ADMIN', 'RTO')")
    ).scalar_one()
    if invalid_roles:
        raise RuntimeError(
            "Existing user roles are not supported; map them to CITIZEN, ADMIN, or RTO "
            "before applying this migration."
        )
    duplicate_emails = op.get_bind().execute(
        sa.text(
            "SELECT count(*) FROM ("
            "SELECT lower(email) FROM users WHERE email IS NOT NULL "
            "GROUP BY lower(email) HAVING count(*) > 1"
            ") AS duplicate_emails"
        )
    ).scalar_one()
    if duplicate_emails:
        raise RuntimeError(
            "Existing users have duplicate email addresses; resolve them before "
            "applying this migration."
        )
    with op.batch_alter_table("users") as batch:
        batch.alter_column("full_name", existing_type=sa.String(100), nullable=False)
        batch.alter_column(
            "updated_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        batch.create_unique_constraint("uq_users_email", ["email"])
        batch.create_unique_constraint("uq_users_phone_number", ["phone_number"])
        batch.create_check_constraint(
            "ck_users_role",
            "role IN ('CITIZEN', 'ADMIN', 'RTO')",
        )

    op.add_column("reports", sa.Column("vehicle_number", sa.String(30), nullable=True))
    op.add_column("reports", sa.Column("location_address", sa.String(500), nullable=True))
    op.add_column("reports", sa.Column("report_status", sa.String(50), nullable=True))
    op.add_column(
        "reports",
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "reports",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE reports SET report_status = upper(COALESCE(status, 'SUBMITTED')) "
        "WHERE report_status IS NULL"
    )
    op.execute("UPDATE reports SET submitted_at = created_at")
    op.execute("UPDATE reports SET updated_at = created_at")
    invalid_coordinates = op.get_bind().execute(
        sa.text(
            "SELECT count(*) FROM reports "
            "WHERE latitude < -90 OR latitude > 90 "
            "OR longitude < -180 OR longitude > 180"
        )
    ).scalar_one()
    if invalid_coordinates:
        raise RuntimeError(
            "Existing report coordinates violate latitude/longitude ranges; "
            "review the data before applying this migration."
        )
    with op.batch_alter_table("reports") as batch:
        batch.alter_column("report_status", existing_type=sa.String(50), nullable=False)
        batch.alter_column(
            "submitted_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        batch.alter_column(
            "updated_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )
        batch.create_check_constraint(
            "ck_reports_latitude",
            "latitude >= -90 AND latitude <= 90",
        )
        batch.create_check_constraint(
            "ck_reports_longitude",
            "longitude >= -180 AND longitude <= 180",
        )

    op.create_table(
        "citizen_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("address", sa.String(500), nullable=True),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("pincode", sa.String(12), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("user_id", name="uq_citizen_profiles_user_id"),
    )
    op.create_table(
        "report_status_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "report_id",
            sa.Integer(),
            sa.ForeignKey("reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("old_status", sa.String(50), nullable=True),
        sa.Column("new_status", sa.String(50), nullable=False),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column(
            "updated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.execute(
        "INSERT INTO report_status_history "
        "(report_id, old_status, new_status, remarks, updated_by, created_at) "
        "SELECT id, NULL, report_status, 'Status captured during migration', NULL, created_at "
        "FROM reports"
    )
    for table_name, index_name, columns, unique in (
        ("users", "ix_users_id", ["id"], False),
        ("users", "ix_users_username", ["username"], True),
        ("users", "ix_users_role_active", ["role", "is_active"], False),
        ("reports", "ix_reports_id", ["id"], False),
        ("reports", "ix_reports_citizen_id", ["citizen_id"], False),
        (
            "reports",
            "ix_reports_citizen_status_submitted",
            ["citizen_id", "report_status", "submitted_at"],
            False,
        ),
        ("evidence", "ix_evidence_id", ["id"], False),
        ("evidence", "ix_evidence_report_id", ["report_id"], False),
        ("evidence", "ix_evidence_sha256", ["sha256"], False),
        ("ai_results", "ix_ai_results_id", ["id"], False),
        ("ai_results", "ix_ai_results_report_id", ["report_id"], False),
        ("ocr_results", "ix_ocr_results_id", ["id"], False),
        ("ocr_results", "ix_ocr_results_report_id", ["report_id"], False),
        ("reviews", "ix_reviews_id", ["id"], False),
        ("reviews", "ix_reviews_report_id", ["report_id"], False),
        ("reviews", "ix_reviews_reviewer_id", ["reviewer_id"], False),
        ("audit_logs", "ix_audit_logs_id", ["id"], False),
        ("audit_logs", "ix_audit_logs_actor_id", ["actor_id"], False),
        ("audit_logs", "ix_audit_logs_entity", ["entity_type", "entity_id"], False),
        (
            "report_status_history",
            "ix_report_status_history_report_created",
            ["report_id", "created_at"],
            False,
        ),
    ):
        _ensure_index(table_name, index_name, columns, unique=unique)


def downgrade() -> None:
    raise RuntimeError(
        "Downgrade would discard citizen profile, status-history, and migrated "
        "report/user data. Back up and perform an explicit data migration instead."
    )
