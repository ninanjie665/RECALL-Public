"""Separate personal enrollment, access grants and shared course translations."""

import sqlalchemy as sa
from alembic import op

revision = "c3fd6121a712"
down_revision = "d7214be7c041"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("subjects", sa.Column("icon", sa.Integer(), nullable=False, server_default="1"))
    for col in ("restricted", "archived"):
        op.add_column(
            "subjects", sa.Column(col, sa.Boolean(), nullable=False, server_default="false")
        )
    op.create_table(
        "course_memberships",
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id"), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("enrolled", sa.Boolean(), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "course_translations",
        sa.Column("subject_id", sa.Integer(), sa.ForeignKey("subjects.id"), primary_key=True),
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("translated", sa.String(), nullable=False),
    )
    op.execute("UPDATE subjects SET icon=id WHERE id IN (2,3)")
    op.execute(
        "INSERT INTO course_memberships SELECT s.id,u.id,true,false FROM subjects s CROSS JOIN users u"
    )
    op.execute(
        "SELECT setval(pg_get_serial_sequence('subjects','id'),coalesce(max(id),1),count(*)>0) FROM subjects"
    )


def downgrade():
    op.drop_table("course_translations")
    op.drop_table("course_memberships")
    for col in ("archived", "restricted", "icon"):
        op.drop_column("subjects", col)
