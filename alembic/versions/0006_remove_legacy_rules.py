"""Remove legacy word-formation rules, keep only Kazem stem rules.

The 19 original word-formation rules (agent-ande, verbal-sh, etc.) are no
longer shown in the UI. Only the 9 kazem-stem-* rules remain.

Revision ID: 0006
Revises: 0005
Create Date: 2026-05-14
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DELETE FROM rules WHERE rule_id NOT LIKE 'kazem-stem-%'")


def downgrade() -> None:
    # Restoring the full seed data is handled by re-running 0002/0003/0004.
    # A bare downgrade here is a no-op — use alembic downgrade to 0004 instead.
    pass
