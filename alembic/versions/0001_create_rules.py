"""create rules table

Revision ID: 0001
Revises:
Create Date: 2026-05-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rules",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("rule_id", sa.Text, nullable=False, unique=True),
        sa.Column("pattern", sa.Text, nullable=False),
        sa.Column("morpheme", sa.Text, nullable=False),
        sa.Column("morpheme_type", sa.Text, nullable=False),
        sa.Column("meaning", sa.Text, nullable=False),
        sa.Column("confidence", sa.Text, nullable=False),
        sa.Column("active_layers", postgresql.ARRAY(sa.Text)),
        sa.Column("examples", postgresql.JSONB),
        sa.Column("corpus_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("century_min", sa.Integer),
        sa.Column("century_max", sa.Integer),
        sa.Column("source_ref", sa.Text),
        sa.Column("created_by", sa.Text, server_default="Kazem"),
        sa.Column("validated_at", sa.TIMESTAMP),
        sa.CheckConstraint(
            "morpheme_type IN ('suffix','prefix','infix')",
            name="rules_morpheme_type_check",
        ),
        sa.CheckConstraint(
            "confidence IN ('confirmed','needs_evidence','hypothesis')",
            name="rules_confidence_check",
        ),
    )
    op.create_index("ix_rules_morpheme", "rules", ["morpheme"])
    op.create_index("ix_rules_morpheme_type", "rules", ["morpheme_type"])


def downgrade() -> None:
    op.drop_index("ix_rules_morpheme_type", table_name="rules")
    op.drop_index("ix_rules_morpheme", table_name="rules")
    op.drop_table("rules")
