"""Fix stem terminology (بن اول/دوم → بن یک/دو) and add missing sub-rules 1-4 and 2-4.

Kazem's document explicitly states:
  "در این سایت بهتر است بن یک و بن دو گفته شود"

Also adds two sub-rules from the document that were missing:
  دستور ۱-۴: K-a/ā stem + h (e.g. خواست → خواه)
  دستور ۲-۴: K-o stem → K-u (e.g. گفتن → گو... via -ft rule)

Revision ID: 0007
Revises: 0006
Create Date: 2026-05-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Fix terminology in all existing kazem-stem rules
    op.execute("""
        UPDATE rules
        SET
            meaning  = REPLACE(REPLACE(meaning,  'بن اول', 'بن یک'), 'بن دوم', 'بن دو'),
            pattern  = REPLACE(REPLACE(pattern,  'بن اول', 'بن یک'), 'بن دوم', 'بن دو')
        WHERE rule_id LIKE 'kazem-stem-%'
    """)
    # Also fix the JSONB description field inside examples
    op.execute("""
        UPDATE rules
        SET examples = jsonb_set(
            examples,
            '{description}',
            to_jsonb(
                REPLACE(REPLACE(examples->>'description', 'بن اول', 'بن یک'), 'بن دوم', 'بن دو')
            )
        )
        WHERE rule_id LIKE 'kazem-stem-%'
          AND examples ? 'description'
    """)

    # Add the two missing sub-rules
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
            "rule_id": "kazem-stem-1-4",
            "pattern": "ماده بن دو [K-a/ā] → + h",
            "morpheme": "ه",
            "morpheme_type": "suffix",
            "meaning": "دستور ۱-۴: اگر ماده بن دو به K-a یا K-ā پایان یابد، با افزودن ه بن دو ساخته می‌شود",
            "confidence": "confirmed",
            "source_ref": "قواعد_مصدر_و_لاتین‌نویسی_کاظم_۲۰۲۶۰۵۱۴.docx",
            "created_by": "Kazem",
            "examples": {
                "stem": "sub-rule",
                "description": "اگر پس از حذف پسوند بن دو (دستورهای ۲، ۳، ۴) ماده به K-a یا K-ā ختم شود، ه افزوده می‌شود. مثال: خواست → خوا → خواه، آراست → آرا → آرای"
            },
        },
        {
            "rule_id": "kazem-stem-2-4",
            "pattern": "ماده بن دو [K-o] → K-u",
            "morpheme": "و",
            "morpheme_type": "suffix",
            "meaning": "دستور ۲-۴: اگر ماده بن دو به K-o پایان یابد، -o به -u تبدیل می‌شود",
            "confidence": "confirmed",
            "source_ref": "قواعد_مصدر_و_لاتین‌نویسی_کاظم_۲۰۲۶۰۵۱۴.docx",
            "created_by": "Kazem",
            "examples": {
                "stem": "sub-rule",
                "description": "اگر پس از حذف پسوند بن دو (دستورهای ۲، ۳، ۴) ماده به K-o ختم شود، -o به -u تبدیل می‌شود. مثال: شنود → شنو → شنو (بدون تغییر — چون u نه o)"
            },
        },
    ])


def downgrade() -> None:
    op.execute("DELETE FROM rules WHERE rule_id IN ('kazem-stem-1-4', 'kazem-stem-2-4')")
    op.execute("""
        UPDATE rules
        SET
            meaning  = REPLACE(REPLACE(meaning,  'بن یک', 'بن اول'), 'بن دو', 'بن دوم'),
            pattern  = REPLACE(REPLACE(pattern,  'بن یک', 'بن اول'), 'بن دو', 'بن دوم')
        WHERE rule_id LIKE 'kazem-stem-%'
    """)
