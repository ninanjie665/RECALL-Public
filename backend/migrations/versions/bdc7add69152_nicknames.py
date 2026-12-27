"""Separate the login identifier and administrator-assigned display name."""

from alembic import op
import sqlalchemy as sa

revision = "bdc7add69152"
down_revision = "4c2f8a603a5d"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("users", "invitations"):
        op.add_column(table, sa.Column("nickname", sa.String(48), nullable=True))


def downgrade():
    for table in ("invitations", "users"):
        op.drop_column(table, "nickname")
