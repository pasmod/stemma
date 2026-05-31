"""Add curated word examples to each seeded rule.

Each rule gets 1–2 hand-picked examples that clearly illustrate the pattern.
They are stored under examples->'curated' as [{word, base, gloss}] so the
existing _meta metadata is preserved.

Revision ID: 0004
Revises: 0003
Create Date: 2026-05-09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Curated examples per rule_id.
# Format: {"word": Persian form, "base": base verb / infinitive, "gloss": meaning}
_EXAMPLES = {
    # ── From present stem ──────────────────────────────────────────────────
    "agent-ande": [
        {"word": "نویسنده", "base": "نوشتن",  "gloss": "نویسنده / writer"},
        {"word": "خواننده", "base": "خواندن",  "gloss": "خواننده / singer or reader"},
    ],
    "verbal-sh": [
        {"word": "دانش",   "base": "دانستن", "gloss": "دانش / knowledge"},
        {"word": "بینش",   "base": "دیدن",   "gloss": "بینش / insight, vision"},
    ],
    "stative-a": [
        {"word": "توانا",  "base": "توانستن", "gloss": "توانا / capable, powerful"},
        {"word": "بینا",   "base": "دیدن",    "gloss": "بینا / sighted, perceptive"},
    ],
    "participle-an": [
        {"word": "خندان",  "base": "خندیدن",  "gloss": "خندان / laughing, smiling"},
        {"word": "گریان",  "base": "گریستن",  "gloss": "گریان / weeping, in tears"},
    ],
    "agent-gar-p": [
        {"word": "آموزگار",    "base": "آموختن",  "gloss": "آموزگار / teacher"},
        {"word": "پرهیزگار",   "base": "پرهیختن", "gloss": "پرهیزگار / pious, abstemious"},
    ],
    "agent-gr": [
        {"word": "آهنگر",  "base": "آهن",    "gloss": "آهنگر / blacksmith"},
        {"word": "ستمگر",  "base": "ستم",    "gloss": "ستمگر / oppressor, tyrant"},
    ],
    "inst-man": [
        {"word": "سازمان", "base": "ساختن",  "gloss": "سازمان / organization"},
        {"word": "دودمان", "base": "دود",    "gloss": "دودمان / lineage, dynasty"},
    ],
    "locative-sh": [
        {"word": "آموزشگاه",  "base": "آموختن",  "gloss": "آموزشگاه / training center, school"},
        {"word": "پرورشگاه",  "base": "پروردن",  "gloss": "پرورشگاه / nursery, foster home"},
    ],
    "locative-gah": [
        {"word": "خوابگاه",   "base": "خوابیدن", "gloss": "خوابگاه / dormitory, bedroom"},
        {"word": "آرامگاه",   "base": "آرامیدن", "gloss": "آرامگاه / resting place, mausoleum"},
    ],
    "abstract-ndegi": [
        {"word": "نویسندگی",  "base": "نوشتن",   "gloss": "نویسندگی / the profession of writing"},
        {"word": "زندگی",     "base": "زیستن",   "gloss": "زندگی / life, living"},
    ],
    "intensive-nak": [
        {"word": "دردناک",    "base": "درد",     "gloss": "دردناک / painful"},
        {"word": "ترسناک",    "base": "ترس",     "gloss": "ترسناک / frightening, scary"},
    ],
    # ── From past stem ─────────────────────────────────────────────────────
    "infinitive": [
        {"word": "نوشتن",     "base": "نوشت",    "gloss": "نوشتن / to write"},
        {"word": "خواندن",    "base": "خواند",   "gloss": "خواندن / to read or sing"},
    ],
    "past-part": [
        {"word": "نوشته",     "base": "نوشتن",   "gloss": "نوشته / written"},
        {"word": "خوانده",    "base": "خواندن",  "gloss": "خوانده / read, sung"},
    ],
    "neg-part": [
        {"word": "ناخوانده",  "base": "خواندن",  "gloss": "ناخوانده / unread, uninvited"},
        {"word": "نانوشته",   "base": "نوشتن",   "gloss": "نانوشته / unwritten"},
    ],
    "gerundive": [
        {"word": "خواندنی",   "base": "خواندن",  "gloss": "خواندنی / worth reading, readable"},
        {"word": "دیدنی",     "base": "دیدن",    "gloss": "دیدنی / worth seeing, spectacular"},
    ],
    "result-ar": [
        {"word": "خریدار",    "base": "خریدن",   "gloss": "خریدار / buyer, customer"},
        {"word": "گرفتار",    "base": "گرفتن",   "gloss": "گرفتار / caught, entangled"},
    ],
    "enduring-gar": [
        {"word": "ماندگار",   "base": "ماندن",   "gloss": "ماندگار / lasting, enduring"},
        {"word": "آفریدگار",  "base": "آفریدن",  "gloss": "آفریدگار / the Creator"},
    ],
    "abstract-gi": [
        {"word": "خستگی",     "base": "خستن",    "gloss": "خستگی / tiredness, fatigue"},
        {"word": "آمادگی",    "base": "آمادن",   "gloss": "آمادگی / readiness, preparedness"},
    ],
    "locative-past": [
        {"word": "آرمیدگاه",  "base": "آرمیدن",  "gloss": "آرمیدگاه / place of rest"},
        {"word": "گذرگاه",    "base": "گذشتن",   "gloss": "گذرگاه / passage, crossing point"},
    ],
}


def upgrade() -> None:
    import json
    conn = op.get_bind()
    for rule_id, examples in _EXAMPLES.items():
        curated_json = json.dumps(examples, ensure_ascii=False)
        conn.execute(
            sa.text("""
                UPDATE rules
                   SET examples = COALESCE(examples, '{}'::jsonb)
                                  || jsonb_build_object('curated', CAST(:curated AS jsonb))
                 WHERE rule_id = :rule_id
            """),
            {"curated": curated_json, "rule_id": rule_id},
        )


def downgrade() -> None:
    conn = op.get_bind()
    for rule_id in _EXAMPLES:
        conn.execute(
            sa.text("UPDATE rules SET examples = examples - 'curated' WHERE rule_id = :rid"),
            {"rid": rule_id},
        )
