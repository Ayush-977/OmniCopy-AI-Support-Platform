"""Private knowledge articles and optional local MiniLM embeddings."""

from alembic import op
import sqlalchemy as sa

revision = "fe8db926b911"
down_revision = "d113770ec421"
branch_labels = depends_on = None
depends_on = None


def upgrade():
    op.create_table(
        "knowledge_articles",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(150), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("passages", sa.JSON, nullable=False),
        sa.Column("vectors", sa.JSON),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("owner", "fingerprint", name="uq_article_body"),
    )
    op.create_index("ix_knowledge_articles_owner", "knowledge_articles", ["owner"])


def downgrade():
    op.drop_table("knowledge_articles")
