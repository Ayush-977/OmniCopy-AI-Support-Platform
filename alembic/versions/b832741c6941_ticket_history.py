"""Keep the latest incident report and resolution timestamp per ticket."""

import sqlalchemy as sa
from alembic import op

revision = "b832741c6941"
down_revision = "a18d6f42c901"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tickets", sa.Column("resolved_at", sa.DateTime(), nullable=True))
    op.add_column("tickets", sa.Column("report", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("tickets", "report")
    op.drop_column("tickets", "resolved_at")
