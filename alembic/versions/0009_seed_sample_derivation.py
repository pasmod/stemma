"""Seed a small set of sample derivation rules.

These rules describe standard Persian word-formation patterns built on the
stems Kazem's rules extract.  They are tagged ``sample-derivation`` and
``needs_evidence`` — placeholders awaiting Kazem's formal review.  They
exist so the UI has examples in the second rule category without claiming
authoritative status.

Revision ID: 0009
Revises: 0008
Create Date: 2026-05-15
"""

import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (rule_id, pattern, morpheme, morpheme_type, meaning, examples_json)
RULES = [
    (
        "sample-deriv-1",
        "بن دوم + نده",
        "نده",
        "suffix",
        "اسم فاعل — انجام‌دهندهٔ کنش (مثل خواننده، نویسنده)",
        [{"word": "خواننده", "stem": "خوان", "suffix": "نده"},
         {"word": "نویسنده", "stem": "نویس", "suffix": "نده"}],
    ),
    (
        "sample-deriv-2",
        "بن دوم + ش",
        "ش",
        "suffix",
        "اسم مصدر — حاصل کنش (مثل کوشش، خواهش)",
        [{"word": "کوشش", "stem": "کوش", "suffix": "ش"},
         {"word": "خواهش", "stem": "خواه", "suffix": "ش"}],
    ),
    (
        "sample-deriv-3",
        "بن دوم + گاه",
        "گاه",
        "suffix",
        "اسم مکان — جای انجام کنش (مثل آموزگاه، خوابگاه)",
        [{"word": "آموزگاه", "stem": "آموز", "suffix": "گاه"},
         {"word": "خوابگاه", "stem": "خواب", "suffix": "گاه"}],
    ),
    (
        "sample-deriv-4",
        "بن اول + ه",
        "ه",
        "suffix",
        "صفت مفعولی — حاصل وقوع (مثل خوانده، رفته)",
        [{"word": "خوانده", "stem": "خواند", "suffix": "ه"},
         {"word": "رفته", "stem": "رفت", "suffix": "ه"}],
    ),
    (
        "sample-deriv-5",
        "بن اول + ار",
        "ار",
        "suffix",
        "اسم نتیجه — برآیند کنش (مثل گفتار، رفتار)",
        [{"word": "گفتار", "stem": "گفت", "suffix": "ار"},
         {"word": "رفتار", "stem": "رفت", "suffix": "ار"}],
    ),
]


def upgrade() -> None:
    conn = op.get_bind()
    stmt = sa.text(
        "INSERT INTO rules (rule_id, pattern, morpheme, morpheme_type, "
        "meaning, confidence, active_layers, examples, category, "
        "created_by, source_ref) "
        "VALUES (:rule_id, :pattern, :morpheme, :morpheme_type, :meaning, "
        ":confidence, :active_layers, CAST(:examples AS jsonb), :category, "
        ":created_by, :source_ref) "
        "ON CONFLICT (rule_id) DO NOTHING"
    )
    for rule_id, pattern, morpheme, morpheme_type, meaning, examples in RULES:
        conn.execute(stmt, {
            "rule_id": rule_id,
            "pattern": pattern,
            "morpheme": morpheme,
            "morpheme_type": morpheme_type,
            "meaning": meaning,
            "confidence": "needs_evidence",
            "active_layers": ["classical_poetry"],
            "examples": json.dumps(examples, ensure_ascii=False),
            "category": "sample-derivation",
            "created_by": "system",
            "source_ref": "Standard Persian morphology — pending Kazem review",
        })


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("DELETE FROM rules WHERE rule_id LIKE 'sample-deriv-%'"))
