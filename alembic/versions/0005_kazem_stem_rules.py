"""Seed Kazem's 9 verb-stem derivation rules (بن اول / بن دوم)

Source: قواعد_مصدر_و_لاتین‌نویسی_کاظم_۲۰۲۶۰۵۱۴.docx

These rules describe how to extract بن اول (past stem) and بن دوم
(present stem) from a Persian infinitive (مصدر). They are stored
alongside the word-formation rules so the قواعد tab shows the full
linguistic system in one place.

Rule IDs use the "kazem-stem-N" prefix so the UI can render them in
a separate "قواعد مصدر" section distinct from the word-formation rules.

Revision ID: 0005
Revises: 0004
Create Date: 2026-05-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (rule_id, pattern, morpheme, morpheme_type, meaning, examples_json)
_STEM_RULES = [
    (
        "kazem-stem-1",
        "مصدر ← بن اول + ن",
        "ن",
        "suffix",
        "دستور ۱: حذف ن از پایان مصدر — بن اول",
        {"stem": "infinitive", "description": "حذف پایانهٔ ن از مصدر → بن اول (بن ماضی). مثال: نوشتن → نوشت، رفتن → رفت"},
    ),
    (
        "kazem-stem-2",
        "بن اول[−ید] → بن دوم",
        "ید",
        "suffix",
        "دستور ۲: بن اول با پایان ید — بن دوم",
        {"stem": "past", "description": "اگر بن اول به ید پایان یابد، با حذف ید بن دوم بدست می‌آید. مثال: رسید → رس، پوسید → پوس"},
    ),
    (
        "kazem-stem-3",
        "بن اول[−د] → بن دوم",
        "د",
        "suffix",
        "دستور ۳: بن اول با پایان د — بن دوم",
        {"stem": "past", "description": "اگر بن اول به د پایان یابد (نه ید/اد/ود)، با حذف د بن دوم بدست می‌آید. مثال: خواند → خوان، ماند → مان"},
    ),
    (
        "kazem-stem-4",
        "بن اول[−ست] → بن دوم",
        "ست",
        "suffix",
        "دستور ۴: بن اول با پایان ست — بن دوم",
        {"stem": "past", "description": "اگر بن اول به ست پایان یابد، با حذف ست بن دوم بدست می‌آید؛ اگر پایه به ا ختم شود، ه افزوده می‌شود. مثال: خواست → خواه، آراست → آرا"},
    ),
    (
        "kazem-stem-5",
        "بن اول[−اد] → بن دوم",
        "اد",
        "suffix",
        "دستور ۵: بن اول با پایان اد — بن دوم",
        {"stem": "past", "description": "اگر بن اول به اد پایان یابد، با حذف اد بن دوم بدست می‌آید. مثال: افتاد → افت"},
    ),
    (
        "kazem-stem-6",
        "بن اول[−خت، خ→ز] → بن دوم",
        "خت",
        "suffix",
        "دستور ۶: بن اول با پایان خت، تبدیل خ به ز — بن دوم",
        {"stem": "past", "description": "اگر بن اول به خت پایان یابد، با حذف ت و تبدیل خ به ز بن دوم ساخته می‌شود. مثال: سوخت → سوز، آموخت → آموز"},
    ),
    (
        "kazem-stem-7",
        "بن اول[−ود، و→ا] → بن دوم",
        "ود",
        "suffix",
        "دستور ۷: بن اول با پایان ود، تبدیل و به ا — بن دوم",
        {"stem": "past", "description": "اگر بن اول به ود پایان یابد، با حذف د و تبدیل و به ا بن دوم ساخته می‌شود. مثال: آزمود → آزما، فرمود → فرما"},
    ),
    (
        "kazem-stem-8",
        "بن اول[−شت، ش→ر] → بن دوم",
        "شت",
        "suffix",
        "دستور ۸: بن اول با پایان شت، تبدیل ش به ر — بن دوم",
        {"stem": "past", "description": "اگر بن اول به شت پایان یابد، با حذف ت و تبدیل ش به ر بن دوم ساخته می‌شود. مثال: داشت → دار، کاشت → کار"},
    ),
    (
        "kazem-stem-9",
        "بن اول[−فت، ف→ب] → بن دوم",
        "فت",
        "suffix",
        "دستور ۹: بن اول با پایان فت، تبدیل ف به ب — بن دوم",
        {"stem": "past", "description": "اگر بن اول به فت پایان یابد، با حذف ت و تبدیل ف به ب بن دوم ساخته می‌شود. مثال: تافت → تاب، بافت → باف"},
    ),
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
        sa.column("source_ref", sa.Text),
        sa.column("created_by", sa.Text),
        sa.column("examples", postgresql.JSONB),
    )
    op.bulk_insert(rules, [
        {
            "rule_id": rule_id,
            "pattern": pattern,
            "morpheme": morpheme,
            "morpheme_type": morpheme_type,
            "meaning": meaning,
            "confidence": "confirmed",
            "source_ref": "قواعد_مصدر_و_لاتین‌نویسی_کاظم_۲۰۲۶۰۵۱۴.docx",
            "created_by": "Kazem",
            "examples": examples,
        }
        for rule_id, pattern, morpheme, morpheme_type, meaning, examples in _STEM_RULES
    ])


def downgrade() -> None:
    op.execute(
        "DELETE FROM rules WHERE rule_id LIKE 'kazem-stem-%'"
    )
