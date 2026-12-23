"""Organization membership, optional ticket sharing, audit records and AI operations."""

from alembic import op
import sqlalchemy as sa

revision = "d113770ec421"
down_revision = "b832741c6941"
branch_labels = depends_on = None


def upgrade():
    C, I, S, D = sa.Column, sa.Integer, sa.String, sa.DateTime

    def org():
        return C("org_id", I, sa.ForeignKey("organizations.id"), nullable=False)

    def tid(pk=True):
        return C(
            "ticket_id",
            I,
            sa.ForeignKey("tickets.id", ondelete="CASCADE"),
            primary_key=pk,
            nullable=False,
        )

    def created():
        return C("created_at", D, nullable=False)

    op.create_table(
        "organizations", C("id", I, primary_key=True), C("name", S(100), nullable=False)
    )
    op.create_table(
        "memberships",
        C("user_id", I, sa.ForeignKey("users.id"), primary_key=True),
        org(),
        C("role", S(20), nullable=False),
    )
    op.create_table(
        "invitations",
        C("code", S(80), primary_key=True),
        org(),
        C("role", S(20), nullable=False),
        C("expires", D, nullable=False),
    )
    op.create_table("shared_tickets", tid(), org())
    op.create_table(
        "audit_events",
        C("id", I, primary_key=True),
        C("actor", I, nullable=False),
        C("org_id", I),
        C("ticket_id", I),
        C("action", S(90), nullable=False),
        created(),
    )
    op.create_table(
        "ai_runs",
        C("id", S(40), primary_key=True),
        C("owner", I, nullable=False),
        tid(False),
        C("state", S(24), nullable=False),
        C("stage", S(160), nullable=False),
        C("stats", sa.JSON, nullable=False),
        created(),
        C("updated_at", D, nullable=False),
    )
    op.create_table(
        "reviewed_outcomes",
        tid(),
        C("owner", I, nullable=False),
        C("review", sa.JSON, nullable=False),
        created(),
    )
    for table, cols in {
        "memberships": ["org_id"],
        "shared_tickets": ["org_id"],
        "audit_events": ["actor", "org_id"],
        "ai_runs": ["owner", "ticket_id"],
        "reviewed_outcomes": ["owner"],
    }.items():
        for col in cols:
            op.create_index(f"ix_{table}_{col}", table, [col])
    op.create_index(
        "uq_active_report",
        "ai_runs",
        ["ticket_id"],
        unique=True,
        postgresql_where=sa.text("state IN ('queued','running')"),
        sqlite_where=sa.text("state IN ('queued','running')"),
    )


def downgrade():
    for table in (
        "reviewed_outcomes",
        "ai_runs",
        "audit_events",
        "shared_tickets",
        "invitations",
        "memberships",
        "organizations",
    ):
        op.drop_table(table)
