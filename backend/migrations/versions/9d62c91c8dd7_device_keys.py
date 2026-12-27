"""Remember only the digests of recently used browser signatures."""

import sqlalchemy as sa
from alembic import op

revision = "9d62c91c8dd7"
down_revision = "cd02124e4d3d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "device_proofs",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("expires", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_device_proofs_expires", "device_proofs", ["expires"])


def downgrade():
    op.drop_table("device_proofs")
