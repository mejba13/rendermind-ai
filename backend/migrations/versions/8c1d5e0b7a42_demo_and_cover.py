"""demo flag and cover scene"""

import sqlalchemy as sa
from alembic import op

revision = "8c1d5e0b7a42"
down_revision = "4274616bcf75"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("demo", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("projects", sa.Column("cover_scene", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("projects", "cover_scene")
    op.drop_column("projects", "demo")
