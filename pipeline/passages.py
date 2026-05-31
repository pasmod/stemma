"""
Passage data model.

A "passage" is the indexed unit: a couplet for poetry, a paragraph for prose.
Each passage stores its own context (previous + next unit) so KWIC display is
a single ES read with no extra joins.

Affix extraction
----------------
Two modes are supported:

1. Morfessor mode (recommended for production):
   Call  set_segmenter(PersianMorfessorSegmenter)  before streaming.
   collect_affixes() will delegate to the segmenter and only index morpheme-
   boundary segments (e.g. "ار" from "خریدار" but NOT from "بازار").

2. Substring mode (fallback / dev without a trained model):
   All character n-grams up to AFFIX_MAX_LEN from each word end/start are
   indexed.  This is simple string matching and produces many false positives;
   it is retained so the pipeline works without Morfessor.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from pipeline.morfessor_segmenter import PersianMorfessorSegmenter


# Maximum n-gram length for the substring fallback.  All Persian derivational
# morphemes fit within 6 chars; 6 is retained for compatibility.
AFFIX_MAX_LEN = 6


# ── Module-level segmenter singleton ─────────────────────────────────────────
# Set once by build_index before streaming passages; every source module's
# call to collect_affixes() then uses Morfessor automatically.

_segmenter: Optional["PersianMorfessorSegmenter"] = None


def set_segmenter(seg: "PersianMorfessorSegmenter") -> None:
    """Configure the module-level Morfessor segmenter for all subsequent calls."""
    global _segmenter
    _segmenter = seg


def get_segmenter() -> Optional["PersianMorfessorSegmenter"]:
    return _segmenter


# ── Passage data model ────────────────────────────────────────────────────────

@dataclass
class Passage:
    passage_id: str
    text: str
    text_normalized: str
    words: list[str]
    suffixes: list[str]
    prefixes: list[str]
    corpus_layer: str  # classical_poetry | classical_prose | modern_standard | modern_news

    context_before: str = ""
    context_after: str = ""

    # Optional, source-dependent metadata
    poet: Optional[str] = None
    book: Optional[str] = None
    century: Optional[int] = None
    poem_id: Optional[int] = None
    verse_index: Optional[int] = None
    url: Optional[str] = None

    extra: dict = field(default_factory=dict)


# ── Affix extraction ──────────────────────────────────────────────────────────

def extract_affixes(word: str, max_len: int = AFFIX_MAX_LEN) -> tuple[list[str], list[str]]:
    """
    Substring fallback: ALL suffixes and prefixes of `word` up to `max_len`.

    This is the old, naïve implementation retained for when no Morfessor model
    is available.  It produces many false positives (e.g., "بازار" contributing
    suffix "ار" even though there is no morpheme boundary).

    >>> extract_affixes("روشنا", max_len=3)
    (['ا', 'نا', 'شنا'], ['ر', 'رو', 'روش'])
    """
    n = min(len(word), max_len)
    suffixes = [word[-i:] for i in range(1, n + 1)]
    prefixes = [word[:i]  for i in range(1, n + 1)]
    return suffixes, prefixes


def collect_affixes(
    words: list[str],
    max_len: int = AFFIX_MAX_LEN,
) -> tuple[list[str], list[str]]:
    """
    Return the union of affixes for all words in a passage.

    When a Morfessor segmenter has been registered via  set_segmenter(), only
    morpheme-boundary segments are returned (high precision).  Otherwise falls
    back to all character n-grams (high recall, low precision).
    """
    if _segmenter is not None:
        return _segmenter.collect_passage_affixes(words)
    return _collect_affixes_substring(words, max_len)


def _collect_affixes_substring(
    words: list[str],
    max_len: int = AFFIX_MAX_LEN,
) -> tuple[list[str], list[str]]:
    """Union of raw substring affixes. Deduped, insertion order preserved."""
    suf_seen: dict[str, None] = {}
    pre_seen: dict[str, None] = {}
    for w in words:
        s, p = extract_affixes(w, max_len)
        for x in s:
            suf_seen.setdefault(x, None)
        for x in p:
            pre_seen.setdefault(x, None)
    return list(suf_seen), list(pre_seen)


def passage_to_es_doc(p: Passage) -> dict:
    """Flatten a Passage to an ES-indexable dict. Drops None fields."""
    d = asdict(p)
    extra = d.pop("extra", {}) or {}
    d.update(extra)
    return {k: v for k, v in d.items() if v is not None}
