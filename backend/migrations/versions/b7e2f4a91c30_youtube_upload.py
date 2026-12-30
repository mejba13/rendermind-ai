"""record which video file is on YouTube"""

import sqlalchemy as sa
from alembic import op

revision = "b7e2f4a91c30"
down_revision = "8c1d5e0b7a42"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("youtube_id", sa.String(), nullable=True))
    op.add_column("projects", sa.Column("youtube_digest", sa.String(), nullable=True))
    op.add_column("projects", sa.Column("youtube_at", sa.TIMESTAMP(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("projects", "youtube_at")
    op.drop_column("projects", "youtube_digest")
    op.drop_column("projects", "youtube_id")
