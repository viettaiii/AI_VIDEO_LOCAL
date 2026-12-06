"""per-shot review state

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("scenes", schema=None) as b:
        b.add_column(sa.Column("review_status", sa.String(16), nullable=False, server_default="draft"))
        b.add_column(sa.Column("review_note", sa.Text(), nullable=False, server_default=""))
        b.add_column(sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    with op.batch_alter_table("scenes", schema=None) as b:
        b.drop_column("revision")
        b.drop_column("review_note")
        b.drop_column("review_status")
