"""Version translations independently from the source question."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "d7214be7c041"
down_revision = "bdc7add69152"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("questions", sa.Column("translation", JSONB(), nullable=True))


def downgrade():
    op.drop_column("questions", "translation")
