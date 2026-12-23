"""Add indexes for tenant-scoped ticket and feedback queries.

Revision ID: a18d6f42c901
Revises: 2df4f33dafb5
"""

from typing import Sequence, Union

from alembic import op


revision: str = "a18d6f42c901"
down_revision: Union[str, Sequence[str], None] = "2df4f33dafb5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_tickets_created_by",
        "tickets",
        ["created_by"],
        unique=False,
    )
    op.create_index(
        "ix_tickets_assigned_to",
        "tickets",
        ["assigned_to"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_feedback_ticket_id",
        "ticket_feedback",
        ["ticket_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_feedback_user_id",
        "ticket_feedback",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ticket_feedback_user_id",
        table_name="ticket_feedback",
    )
    op.drop_index(
        "ix_ticket_feedback_ticket_id",
        table_name="ticket_feedback",
    )
    op.drop_index(
        "ix_tickets_assigned_to",
        table_name="tickets",
    )
    op.drop_index(
        "ix_tickets_created_by",
        table_name="tickets",
    )
