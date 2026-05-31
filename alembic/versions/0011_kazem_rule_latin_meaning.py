"""Add a Latin-script meaning line to Kazem stem rules.

Each rule already has ``meaning`` (Persian).  This migration adds an
optional ``latin_meaning`` column so the Kazem stem rules can show the
same explanation in his Latin transliteration system underneath the
Persian one.

Revision ID: 0011
Revises: 0010
Create Date: 2026-05-16
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (rule_id, latin_meaning)
LATIN_MEANINGS = [
    ("kazem-stem-1",
     "Rule 1: strip -an from the end of every infinitive — stem1."),
    ("kazem-stem-2",
     "Rule 2: stem1 ending in -id → stem2 (drop -id)."),
    ("kazem-stem-3",
     "Rule 3: stem1 ending in -d → stem2 (drop -d)."),
    ("kazem-stem-4",
     "Rule 4: stem1 ending in -st → stem2 (drop -st)."),
    ("kazem-stem-5",
     "Rule 5: stem1 ending in -ād → stem2 (drop -ād)."),
    ("kazem-stem-6",
     "Rule 6: stem1 ending in -xt → stem2 (drop -t, x → z)."),
    ("kazem-stem-7",
     "Rule 7: stem1 ending in -ud → stem2 (drop -d, u → ā)."),
    ("kazem-stem-8",
     "Rule 8: stem1 ending in -št → stem2 (drop -t, š → r)."),
    ("kazem-stem-9",
     "Rule 9: stem1 ending in -ft → stem2 (drop -t, f → b)."),
    ("kazem-stem-1-4",
     "Sub-rule 1-4: if the stem2 base ends in K-a or K-ā, append h."),
    ("kazem-stem-2-4",
     "Sub-rule 2-4: if the stem2 base ends in K-o, change -o to -u."),
]


def upgrade() -> None:
    op.add_column("rules", sa.Column("latin_meaning", sa.Text, nullable=True))
    stmt = sa.text(
        "UPDATE rules SET latin_meaning = :lm WHERE rule_id = :rid"
    )
    conn = op.get_bind()
    for rid, lm in LATIN_MEANINGS:
        conn.execute(stmt, {"rid": rid, "lm": lm})


def downgrade() -> None:
    op.drop_column("rules", "latin_meaning")
