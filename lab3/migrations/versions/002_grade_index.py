"""Index latest attempts used by the progress report."""

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("CREATE INDEX idx_grades_latest ON grades(enrollment_id, assessment, attempt DESC)")


def downgrade():
    op.execute("DROP INDEX idx_grades_latest")
