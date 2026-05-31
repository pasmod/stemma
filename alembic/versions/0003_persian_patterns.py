"""rewrite seeded rule patterns from English to Persian

The seed migration (0002) wrote patterns like "present-stem + نده", which
mixed English grammar terminology with Persian morphemes. This migration
rewrites those patterns to fully Persian: "بن مضارع + نده", "بن ماضی + ه",
etc. Only rows tagged with `created_by = 'seed'` are touched, so any rules
Kazem has added through POST /api/rules are left alone.

Revision ID: 0003
Revises: 0002
Create Date: 2026-05-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# (rule_id, new pattern in Persian, original English pattern for downgrade)
_TRANSLATIONS = [
    ("agent-ande",     "بن مضارع + نده",       "present-stem + نده"),
    ("verbal-sh",      "بن مضارع + ش",          "present-stem + ش"),
    ("stative-a",      "بن مضارع + ا",          "present-stem + ا"),
    ("participle-an",  "بن مضارع + ان",         "present-stem + ان"),
    ("agent-gar-p",    "بن مضارع + گار",        "present-stem + گار"),
    ("agent-gr",       "بن مضارع + گر",         "present-stem + گر"),
    ("inst-man",       "بن مضارع + مان",        "present-stem + مان"),
    ("locative-sh",    "بن مضارع + شگاه",       "present-stem + شگاه"),
    ("locative-gah",   "بن مضارع + گاه",        "present-stem + گاه"),
    ("abstract-ndegi", "بن مضارع + ندگی",       "present-stem + ندگی"),
    ("intensive-nak",  "بن مضارع + ناک",        "present-stem + ناک"),
    ("infinitive",     "بن ماضی + ن",           "past-stem + ن"),
    ("past-part",      "بن ماضی + ه",           "past-stem + ه"),
    ("neg-part",       "نا + بن ماضی + ه",      "نا + past-stem + ه"),
    ("gerundive",      "بن ماضی + نی",          "past-stem + نی"),
    ("result-ar",      "بن ماضی + ار",          "past-stem + ار"),
    ("enduring-gar",   "بن ماضی + گار",         "past-stem + گار"),
    ("abstract-gi",    "بن ماضی + گی",          "past-stem + گی"),
    ("locative-past",  "بن ماضی + گاه",         "past-stem + گاه"),
]


def upgrade() -> None:
    for rule_id, new_pattern, _old in _TRANSLATIONS:
        op.execute(sa.text(
            "UPDATE rules SET pattern = :p "
            "WHERE rule_id = :rid AND created_by = 'seed'"
        ).bindparams(p=new_pattern, rid=rule_id))


def downgrade() -> None:
    for rule_id, _new, old_pattern in _TRANSLATIONS:
        op.execute(sa.text(
            "UPDATE rules SET pattern = :p "
            "WHERE rule_id = :rid AND created_by = 'seed'"
        ).bindparams(p=old_pattern, rid=rule_id))
