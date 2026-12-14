"""dialogue state: the twin's open offer lives on the assistant message that made it

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE messages ADD COLUMN IF NOT EXISTS pending_offer jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE messages DROP COLUMN IF EXISTS pending_offer")
