"""
Shared verb-stem utilities used by api/search.py and api/rules.py.

Backed by api.verb_index, which derives the verb table at runtime from
the annotated ES corpus + Kazem's stem rules.  No verbs.json dependency.

Provides:
  _load_stems()           → {"present": {stems}, "past": {stems}, "infinitive": {…}}
  _load_verb_index()      → (by_present_stem, by_past_stem) lookup dicts
  _derived_words()        → INPUT word forms for affix-based corpus search
  _word_breakdown()       → enriched breakdown dict including verb paradigm info
"""

from __future__ import annotations

from typing import Optional

from api.verb_index import load_stems as _vi_load_stems
from api.verb_index import load_verb_index as _vi_load_verb_index


def _load_stems() -> dict[str, set[str]]:
    return _vi_load_stems()


def _load_verb_index() -> tuple[dict, dict]:
    return _vi_load_verb_index()


def _derived_words(
    morpheme: str,
    morpheme_type: str,
    stem_type: str,
) -> list[str] | None:
    """
    Return all valid derived word forms for a verbal morpheme rule.

    Returns None when stem_type is unknown, signalling the caller to fall back
    to the generic ES affix-field query.

    For stem_type="present": appends/prepends morpheme to present stems.
      _derived_words("نده", "suffix", "present") → ["نویسنده", "خواننده", ...]

    For stem_type="past": returns past stems that already end/start with the
    morpheme (Kazem pattern rules — the morpheme IS the stem ending, not appended).
      _derived_words("شت", "suffix", "past") → ["نوشت", "داشت", "گشت", ...]
    """
    if stem_type not in ("present", "past", "infinitive"):
        return None
    stems = _load_stems().get(stem_type, set())
    if not stems:
        return None
    if stem_type == "infinitive":
        return list(stems) or None
    if stem_type == "past":
        if morpheme_type == "suffix":
            longer = {m for m in ("ید", "اد", "ود", "خت", "شت", "فت", "ست") if m.endswith(morpheme) and m != morpheme}
            return [s for s in stems if s.endswith(morpheme) and not any(s.endswith(l) for l in longer)] or None
        if morpheme_type == "prefix":
            return [s for s in stems if s.startswith(morpheme)] or None
        return None
    if morpheme_type == "suffix":
        return [s + morpheme for s in stems]
    if morpheme_type == "prefix":
        return [morpheme + s for s in stems]
    return None


def _word_breakdown(
    word: str,
    morpheme: str,
    morpheme_type: str,
    stem_type: Optional[str] = None,
) -> dict | None:
    """
    Split a derived word into its stem + morpheme and enrich with verb paradigm
    info when stem_type is known.
    """
    if not word or not morpheme:
        return None

    stem: str | None = None
    if morpheme_type == "suffix" and word.endswith(morpheme) and len(word) > len(morpheme):
        stem = word[: -len(morpheme)]
        result: dict = {"stem": stem, "morpheme": morpheme, "display": f"{stem} + {morpheme}"}
    elif morpheme_type == "prefix" and word.startswith(morpheme) and len(word) > len(morpheme):
        stem = word[len(morpheme):]
        result = {"stem": stem, "morpheme": morpheme, "display": f"{morpheme} + {stem}"}
    else:
        return None

    if stem_type in ("present", "past", "infinitive"):
        by_present, by_past = _load_verb_index()
        if stem_type == "present":
            verb = by_present.get(stem)
        elif stem_type == "past":
            verb = by_past.get(word)
        else:
            verb = by_past.get(stem)
        if verb:
            result["infinitive"]   = verb.get("infinitive", "")
            result["present_stem"] = verb.get("presentStem", "")
            result["past_stem"]    = verb.get("pastStem", "")

    return result


