"""Standardise Kazem stem-rule patterns and add Latin notation field.

Adds a ``latin_pattern`` column (nullable) and rewrites the Persian
``pattern`` strings so every kazem-stem rule reads in one direction:
input → output, with the operation bracketed.

Revision ID: 0010
Revises: 0009
Create Date: 2026-05-16
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (rule_id, persian_pattern, latin_pattern)
KAZEM_PATTERNS = [
    ("kazem-stem-1",   "مصدر[−ن] → بن یک",                "-an"),
    ("kazem-stem-2",   "بن یک[−ید] → بن دو",               "-id"),
    ("kazem-stem-3",   "بن یک[−د] → بن دو",                "-d"),
    ("kazem-stem-4",   "بن یک[−ست] → بن دو",               "-st"),
    ("kazem-stem-5",   "بن یک[−اد] → بن دو",               "-ād"),
    ("kazem-stem-6",   "بن یک[−خت، خ→ز] → بن دو",          "-xt → -z"),
    ("kazem-stem-7",   "بن یک[−ود، و→ا] → بن دو",          "-ud → -ā"),
    ("kazem-stem-8",   "بن یک[−شت، ش→ر] → بن دو",          "-št → -r"),
    ("kazem-stem-9",   "بن یک[−فت، ف→ب] → بن دو",          "-ft → -b"),
    ("kazem-stem-1-4", "ماده بن دو[K-a/-ā] → +h",          "K-a / K-ā → +h"),
    ("kazem-stem-2-4", "ماده بن دو[K-o] → K-u",            "K-o → K-u"),
]


def upgrade() -> None:
    op.add_column(
        "rules",
        sa.Column("latin_pattern", sa.Text, nullable=True),
    )
    stmt = sa.text(
        "UPDATE rules SET pattern = :pattern, latin_pattern = :latin "
        "WHERE rule_id = :rid"
    )
    conn = op.get_bind()
    for rid, pattern, latin in KAZEM_PATTERNS:
        conn.execute(stmt, {"rid": rid, "pattern": pattern, "latin": latin})


def downgrade() -> None:
    op.drop_column("rules", "latin_pattern")
