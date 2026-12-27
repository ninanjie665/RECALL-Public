"""learning_tools"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "4c2f8a603a5d"
down_revision = "add1bd9f1b84"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "processing_issues",
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("detail", sa.String(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source_files.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_processing_issues_source_id"), "processing_issues", ["source_id"], unique=False
    )
    op.create_table(
        "question_links",
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("point_id", sa.Integer(), nullable=False),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["point_id"],
            ["knowledge_points.id"],
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id", "point_id"),
    )
    op.create_index(
        op.f("ix_question_links_point_id"), "question_links", ["point_id"], unique=False
    )
    op.create_index(
        op.f("ix_question_links_question_id"), "question_links", ["question_id"], unique=False
    )
    op.create_table(
        "saved_memories",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("point_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(), nullable=False),
        sa.Column("content", sa.String(), nullable=False),
        sa.Column("shared", sa.Boolean(), nullable=False),
        sa.Column("updated", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["point_id"],
            ["knowledge_points.id"],
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_saved_memories_point_id"), "saved_memories", ["point_id"], unique=False
    )
    op.create_index(
        op.f("ix_saved_memories_question_id"), "saved_memories", ["question_id"], unique=False
    )
    op.create_index(op.f("ix_saved_memories_user_id"), "saved_memories", ["user_id"], unique=False)
    op.add_column(
        "test_sessions",
        sa.Column("settings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade():
    op.drop_column("test_sessions", "settings")
    op.drop_index(op.f("ix_saved_memories_user_id"), table_name="saved_memories")
    op.drop_index(op.f("ix_saved_memories_question_id"), table_name="saved_memories")
    op.drop_index(op.f("ix_saved_memories_point_id"), table_name="saved_memories")
    op.drop_table("saved_memories")
    op.drop_index(op.f("ix_question_links_question_id"), table_name="question_links")
    op.drop_index(op.f("ix_question_links_point_id"), table_name="question_links")
    op.drop_table("question_links")
    op.drop_index(op.f("ix_processing_issues_source_id"), table_name="processing_issues")
    op.drop_table("processing_issues")
