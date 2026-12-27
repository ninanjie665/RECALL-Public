"""device_approval"""

from alembic import op
import sqlalchemy as sa

revision = "cd02124e4d3d"
down_revision = "5ab20cb9a040"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "devices",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(), nullable=False),
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("slot", sa.Integer(), nullable=True),
        sa.Column("decided_by", sa.Integer(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(state = 'approved' AND slot IS NOT NULL AND slot IN (1,2)) OR (state IN ('pending','rejected','revoked') AND slot IS NULL)",
            name="ck_device_state_slot",
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("digest"),
        sa.UniqueConstraint("user_id", "slot", name="uq_device_slot"),
    )
    op.create_index(op.f("ix_devices_decided_by"), "devices", ["decided_by"], unique=False)
    op.create_index(op.f("ix_devices_user_id"), "devices", ["user_id"], unique=False)
    op.add_column("sessions", sa.Column("device_id", sa.Integer(), nullable=True))
    op.create_index(op.f("ix_sessions_device_id"), "sessions", ["device_id"], unique=False)
    op.create_foreign_key("fk_sessions_device", "sessions", "devices", ["device_id"], ["id"])
    op.execute(
        "DELETE FROM sessions USING users WHERE sessions.user_id = users.id AND users.role = 'student'"
    )


def downgrade():
    op.execute("DELETE FROM sessions WHERE device_id IS NOT NULL")
    op.drop_constraint("fk_sessions_device", "sessions", type_="foreignkey")
    op.drop_index(op.f("ix_sessions_device_id"), table_name="sessions")
    op.drop_column("sessions", "device_id")
    op.drop_index(op.f("ix_devices_user_id"), table_name="devices")
    op.drop_index(op.f("ix_devices_decided_by"), table_name="devices")
    op.drop_table("devices")
