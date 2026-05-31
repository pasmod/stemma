"""Add category column to rules and classify existing rules.

Two categories are introduced:
  - kazem-stem        : Kazem's 9 stem-extraction rules + exception verbs.
                        Authoritative; controls /api/stems output.
  - sample-derivation : Illustrative word-formation rules awaiting Kazem's
                        verification.  Surfaced separately in the UI.

Revision ID: 0008
Revises: 0007
Create Date: 2026-05-15
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "rules",
        sa.Column(
            "category",
            sa.Text,
            nullable=False,
            server_default="sample-derivation",
        ),
    )
    op.create_index("ix_rules_category", "rules", ["category"])

    # Classify existing rows.  Anything whose rule_id is prefixed with
    # "kazem-stem-" or is a stem-extraction rule belongs to the kazem-stem
    # category; everything else falls into sample-derivation by default.
    op.execute(
        """
        UPDATE rules
        SET category = 'kazem-stem'
        WHERE rule_id LIKE 'kazem-stem-%%'
        """
    )


def downgrade() -> None:
    op.drop_index("ix_rules_category", table_name="rules")
    op.drop_column("rules", "category")
