"""Per-account saved questions."""

import sqlalchemy as sa
from alembic import op

revision = "e8ac65bbad10"
down_revision = "c3fd6121a712"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("SET LOCAL lock_timeout = '4s'")
    op.create_table(
        "question_favorites",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("question_id", sa.Integer(), sa.ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        if_not_exists=True,
    )
    op.create_index("ix_question_favorites_question_id", "question_favorites", ["question_id"], if_not_exists=True)


def downgrade():
    op.drop_table("question_favorites")
