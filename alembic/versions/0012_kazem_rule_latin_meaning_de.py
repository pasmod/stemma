"""Translate Kazem stem-rule Latin meanings to German.

The Latin-script meaning shown under each Persian description is meant for
non-Persian readers of the Mosaic magazine, which is German.  Replace the
earlier English seed text with German equivalents.

Revision ID: 0012
Revises: 0011
Create Date: 2026-05-16
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


GERMAN_MEANINGS = [
    ("kazem-stem-1",
     "Regel 1: -an am Ende jedes Infinitivs entfernen — Stamm 1."),
    ("kazem-stem-2",
     "Regel 2: Stamm 1 endet auf -id → Stamm 2 (-id entfernen)."),
    ("kazem-stem-3",
     "Regel 3: Stamm 1 endet auf -d → Stamm 2 (-d entfernen)."),
    ("kazem-stem-4",
     "Regel 4: Stamm 1 endet auf -st → Stamm 2 (-st entfernen)."),
    ("kazem-stem-5",
     "Regel 5: Stamm 1 endet auf -ād → Stamm 2 (-ād entfernen)."),
    ("kazem-stem-6",
     "Regel 6: Stamm 1 endet auf -xt → Stamm 2 (-t entfernen, x → z)."),
    ("kazem-stem-7",
     "Regel 7: Stamm 1 endet auf -ud → Stamm 2 (-d entfernen, u → ā)."),
    ("kazem-stem-8",
     "Regel 8: Stamm 1 endet auf -št → Stamm 2 (-t entfernen, š → r)."),
    ("kazem-stem-9",
     "Regel 9: Stamm 1 endet auf -ft → Stamm 2 (-t entfernen, f → b)."),
    ("kazem-stem-1-4",
     "Unterregel 1-4: Endet die Basis von Stamm 2 auf K-a oder K-ā, "
     "wird h angehängt."),
    ("kazem-stem-2-4",
     "Unterregel 2-4: Endet die Basis von Stamm 2 auf K-o, "
     "wird -o zu -u."),
]


def upgrade() -> None:
    stmt = sa.text("UPDATE rules SET latin_meaning = :lm WHERE rule_id = :rid")
    conn = op.get_bind()
    for rid, lm in GERMAN_MEANINGS:
        conn.execute(stmt, {"rid": rid, "lm": lm})


def downgrade() -> None:
    # English seed from 0011 — kept for symmetry.
    english = [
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
    stmt = sa.text("UPDATE rules SET latin_meaning = :lm WHERE rule_id = :rid")
    conn = op.get_bind()
    for rid, lm in english:
        conn.execute(stmt, {"rid": rid, "lm": lm})
