"""seed rules from pipeline/build_db.py literals

Inserts the 19 hand-curated derivational rules currently hardcoded in
RULES_FROM_PRESENT and RULES_FROM_PAST so they're queryable through the new
/api/rules surface. The paradigm builder still reads the in-code literals;
see docs/architecture.md §8 for the duplication rationale.

Revision ID: 0002
Revises: 0001
Create Date: 2026-05-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (rule_id, pattern, morpheme, morpheme_type, meaning, examples_json)
# `examples` is reused as a metadata holder for paradigm-builder knobs that
# don't have first-class columns: stem ("present"/"past"), category, and
# productivity_hint. This is an explicit Phase 1 trade-off (see
# docs/architecture.md §8) rather than schema bloat.
_SEED = [
    # From RULES_FROM_PRESENT
    ("agent-ande",    "present-stem + نده",   "نده",   "suffix", "اسم فاعل",          "nominal",    "high",     "present"),
    ("verbal-sh",     "present-stem + ش",      "ش",     "suffix", "اسم مصدر",          "nominal",    "medium",   "present"),
    ("stative-a",     "present-stem + ا",      "ا",     "suffix", "صفت توانایی",       "adjectival", "low",      "present"),
    ("participle-an", "present-stem + ان",     "ان",    "suffix", "صفت حالت",          "adjectival", "medium",   "present"),
    ("agent-gar-p",   "present-stem + گار",    "گار",   "suffix", "اسم فاعل استمراری", "nominal",    "low",      "present"),
    ("agent-gr",      "present-stem + گر",     "گر",    "suffix", "اسم فاعل حرفه‌ای",  "nominal",    "medium",   "present"),
    ("inst-man",      "present-stem + مان",    "مان",   "suffix", "اسم سازمانی",       "nominal",    "low",      "present"),
    ("locative-sh",   "present-stem + شگاه",   "شگاه",  "suffix", "اسم مکان (مصدری)",  "nominal",    "emerging", "present"),
    ("locative-gah",  "present-stem + گاه",    "گاه",   "suffix", "اسم مکان",          "nominal",    "medium",   "present"),
    ("abstract-ndegi","present-stem + ندگی",   "ندگی",  "suffix", "اسم انتزاعی فاعلی", "nominal",    "high",     "present"),
    ("intensive-nak", "present-stem + ناک",    "ناک",   "suffix", "صفت سببی",          "adjectival", "medium",   "present"),
    # From RULES_FROM_PAST
    ("infinitive",    "past-stem + ن",         "ن",     "suffix", "مصدر",              "nominal",    "high",     "past"),
    ("past-part",     "past-stem + ه",         "ه",     "suffix", "صفت مفعولی",        "adjectival", "high",     "past"),
    ("neg-part",      "نا + past-stem + ه",    "ه",     "suffix", "صفت مفعولی منفی",   "adjectival", "high",     "past"),
    ("gerundive",     "past-stem + نی",        "نی",    "suffix", "صفت لیاقت",         "adjectival", "high",     "past"),
    ("result-ar",     "past-stem + ار",        "ار",    "suffix", "اسم نتیجه",         "nominal",    "medium",   "past"),
    ("enduring-gar",  "past-stem + گار",       "گار",   "suffix", "صفت پایداری",       "adjectival", "low",      "past"),
    ("abstract-gi",   "past-stem + گی",        "گی",    "suffix", "اسم انتزاعی",       "nominal",    "low",      "past"),
    ("locative-past", "past-stem + گاه",       "گاه",   "suffix", "اسم مکان",          "nominal",    "medium",   "past"),
]


def upgrade() -> None:
    rules = sa.table(
        "rules",
        sa.column("rule_id", sa.Text),
        sa.column("pattern", sa.Text),
        sa.column("morpheme", sa.Text),
        sa.column("morpheme_type", sa.Text),
        sa.column("meaning", sa.Text),
        sa.column("confidence", sa.Text),
        sa.column("examples", postgresql.JSONB),
        sa.column("source_ref", sa.Text),
        sa.column("created_by", sa.Text),
    )
    rows = [
        {
            "rule_id": rid,
            "pattern": pattern,
            "morpheme": morph,
            "morpheme_type": mtype,
            "meaning": meaning,
            "confidence": "confirmed",
            "examples": {"_meta": {"category": cat, "productivity_hint": prod, "stem": stem}},
            "source_ref": "stemma seed (build_db.py)",
            "created_by": "seed",
        }
        for rid, pattern, morph, mtype, meaning, cat, prod, stem in _SEED
    ]
    op.bulk_insert(rules, rows)


def downgrade() -> None:
    op.execute(
        "DELETE FROM rules WHERE created_by = 'seed' AND source_ref = 'stemma seed (build_db.py)'"
    )
