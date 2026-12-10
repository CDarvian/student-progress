"""Archive subjects without deleting their academic history."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("ALTER TABLE subjects ADD COLUMN archived BOOLEAN NOT NULL DEFAULT FALSE")


def downgrade():
    op.execute("ALTER TABLE subjects DROP COLUMN archived")
