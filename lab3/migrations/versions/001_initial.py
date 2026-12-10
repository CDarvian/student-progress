"""Baseline schema of laboratory 2."""

from pathlib import Path

from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.get_bind().exec_driver_sql(Path(__file__).parents[1].joinpath("initial.sql").read_text())


def downgrade():
    raise RuntimeError("Use a verified backup to roll back the baseline")
