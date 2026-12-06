"""project publish metadata (title, caption, hashtags)

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as b:
        b.add_column(sa.Column("publish_title", sa.String(300), nullable=False, server_default=""))
        b.add_column(sa.Column("publish_caption", sa.Text(), nullable=False, server_default=""))
        b.add_column(sa.Column("publish_hashtags", sa.JSON(), nullable=False, server_default="[]"))


def downgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as b:
        b.drop_column("publish_hashtags")
        b.drop_column("publish_caption")
        b.drop_column("publish_title")
