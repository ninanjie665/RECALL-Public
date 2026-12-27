"""Expand each student account to five approved devices."""

from alembic import op

revision = "f54c123b768a"
down_revision = "e8ac65bbad10"
branch_labels = None
depends_on = None


def _resize(maximum):
    op.execute("SET LOCAL lock_timeout = '4s'")
    op.drop_constraint("ck_device_state_slot", "devices", type_="check")
    op.create_check_constraint(
        "ck_device_state_slot",
        "devices",
        f"(state = 'approved' AND slot IS NOT NULL AND slot BETWEEN 1 AND {maximum}) OR "
        "(state IN ('pending','rejected','revoked') AND slot IS NULL)",
    )


def upgrade():
    _resize(5)


def downgrade():
    # PostgreSQL rolls back the change if a higher slot is still occupied.
    _resize(2)
