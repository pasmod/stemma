"""Corpus annotation and compound-candidate extraction.

The production path is intentionally pluggable:

* ``provider=hazm`` uses Hazm tokenization/lemmatization when the dependency
  and any configured model assets are available.
* ``provider=lexicon`` is deterministic and dependency-free. It validates nouns
  against ``data/compound_nouns.json`` and keeps uncertain tokens marked as
  ``X`` instead of pretending we know their POS.

This module is used at index time so Elasticsearch can store structured token
and compound-candidate metadata rather than relying on raw substring searches.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional


ROOT = Path(__file__).resolve().parent.parent
ZWNJ = "\u200c"

COMPOUND_RULES = [
    {"id": "fused", "label": "پیوسته", "separator": ""},
    {"id": "zwnj", "label": "نیم‌فاصله", "separator": ZWNJ},
    {"id": "hyphen", "label": "خط تیره", "separator": "-"},
]

_INF_SUFFIXES = ("یدن", "دن", "تن")


def _is_infinitive(word: str) -> bool:
    return any(len(word) > len(s) + 1 and word.endswith(s) for s in _INF_SUFFIXES)


BOUND_CLITICS = {
    "م", "ت", "ش", "مان", "تان", "شان",
    "ی", "یی", "یم", "ید", "ند",
    "ها", "های", "ه", "ست", "است",
    "ان", "تی", "یست", "ه‌ی", "ه‌ای",
}
BOUND_PREFIXES = {"ب", "به", "و", "در", "از", "بر", "ال", "بی", "می", "هر", "اندر", "ام‌ال"}


@lru_cache(maxsize=1)
def load_noun_lexicon(path: str | Path | None = None) -> set[str]:
    p = Path(path) if path else ROOT / "data" / "compound_nouns.json"
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        return {n.strip() for n in data.get("nouns", []) if n.strip()}
    except Exception:
        return set()


@lru_cache(maxsize=1)
def load_construction_lexicon(path: str | Path | None = None) -> dict[str, set[str]]:
    p = Path(path) if path else ROOT / "data" / "construction_lexicon.json"
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    nouns = set(data.get("nouns") or load_noun_lexicon())
    return {
        "NOUN": {x.strip() for x in nouns if x.strip()},
        "ADJ": {x.strip() for x in data.get("adjectives", []) if x.strip()},
        "PREFIX": {x.strip() for x in data.get("prefixes", []) if x.strip()},
        **load_verb_stem_lexicon(),
    }


@lru_cache(maxsize=1)
def load_verb_stem_lexicon(path: str | Path | None = None) -> dict[str, set[str]]:
    """Derive verb stems from Kazem's exception table.

    During indexing we don't have ES access (the index is being built), so we
    seed the lexicon with the manually-verified exceptions only.  The runtime
    api.verb_index expands this set with corpus-observed infinitives after
    indexing completes.
    """
    try:
        from api.stem_derive import _EXCEPTIONS
    except Exception:
        return {"PRESENT_STEM": set(), "PAST_STEM": set()}
    present: set[str] = set()
    past: set[str] = set()
    for s1, s2 in _EXCEPTIONS.values():
        if s1:
            past.add(s1)
        if s2:
            present.add(s2)
    return {
        "PRESENT_STEM": present,
        "PAST_STEM": past,
    }


def normalize_surface(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("ك", "ک").replace("ي", "ی")).strip()


def strip_nominal_suffixes(word: str) -> str:
    for suffix in ("های", "ها", "ان", "یان", "ی"):
        if len(word) > len(suffix) + 1 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


@dataclass(frozen=True)
class TokenAnnotation:
    surface: str
    lemma: str
    pos: str
    confidence: str
    provider: str

    def to_dict(self) -> dict:
        return {
            "surface": self.surface,
            "lemma": self.lemma,
            "pos": self.pos,
            "confidence": self.confidence,
            "provider": self.provider,
        }


HAZM_POS_MAP = {
    "N": "NOUN",
    "Ne": "NOUN",
    "NOUN": "NOUN",
    "AJ": "ADJ",
    "ADJ": "ADJ",
    "A": "ADJ",
    "V": "VERB",
    "VERB": "VERB",
    "NUM": "NUM",
    "ADV": "ADV",
    "PRO": "PRON",
    "PR": "PRON",
    "DET": "DET",
    "P": "ADP",
    "POSTP": "ADP",
    "CONJ": "CONJ",
}


def normalize_pos_tag(tag: str | None) -> str:
    """Normalize analyzer-specific POS labels to the app's compact tagset."""
    if not tag:
        return "X"
    primary = str(tag).split(",", 1)[0].split("_", 1)[0].strip()
    return HAZM_POS_MAP.get(primary, HAZM_POS_MAP.get(str(tag).strip(), "X"))


class CorpusAnnotator:
    """Annotate passage words with lemma/POS metadata."""

    def __init__(
        self,
        provider: str = "lexicon",
        noun_lexicon: Optional[set[str]] = None,
        pos_model_path: str | Path | None = None,
    ):
        self.provider = provider
        self.requested_provider = provider
        lex = load_construction_lexicon()
        self.nouns = noun_lexicon or lex["NOUN"]
        self.adjectives = lex["ADJ"]
        self.prefixes = lex["PREFIX"]
        self.present_stems = lex["PRESENT_STEM"]
        self.past_stems = lex["PAST_STEM"]
        self._hazm_lemmatizer = None
        self._hazm_tagger = None
        if provider == "hazm":
            try:
                from hazm import Lemmatizer, POSTagger
                self._hazm_lemmatizer = Lemmatizer()
                model_path = Path(pos_model_path) if pos_model_path else None
                if model_path and model_path.exists():
                    self._hazm_tagger = POSTagger(model=str(model_path))
            except Exception:
                self.provider = "lexicon"

        try:
            from api.stem_derive import _EXCEPTIONS as _kazem_exc
            self._kazem_infinitives: frozenset[str] = frozenset(_kazem_exc.keys())
        except Exception:
            self._kazem_infinitives = frozenset()

    @property
    def capabilities(self) -> dict:
        return {
            "provider": self.provider,
            "requested_provider": self.requested_provider,
            "lemmatizer": self._hazm_lemmatizer is not None,
            "pos_tagger": self._hazm_tagger is not None,
        }

    def _lemma(self, surface: str) -> str:
        lemma = strip_nominal_suffixes(surface)
        if self._hazm_lemmatizer is not None:
            try:
                lemma = normalize_surface(self._hazm_lemmatizer.lemmatize(surface).split("#", 1)[0])
            except Exception:
                lemma = strip_nominal_suffixes(surface)
        return lemma

    def _lexicon_annotation(self, surface: str, lemma: str, provider: Optional[str] = None) -> TokenAnnotation:
        provider = provider or self.provider
        if surface in self.nouns or lemma in self.nouns:
            return TokenAnnotation(surface, lemma if lemma in self.nouns else surface, "NOUN", "confirmed", provider)
        if surface in self.adjectives or lemma in self.adjectives:
            return TokenAnnotation(surface, lemma if lemma in self.adjectives else surface, "ADJ", "confirmed", provider)
        if surface in self.prefixes:
            return TokenAnnotation(surface, surface, "PREFIX", "confirmed", provider)
        if surface in self.present_stems or lemma in self.present_stems:
            return TokenAnnotation(surface, lemma if lemma in self.present_stems else surface, "PRESENT_STEM", "confirmed", provider)
        if surface in self.past_stems or lemma in self.past_stems:
            return TokenAnnotation(surface, lemma if lemma in self.past_stems else surface, "PAST_STEM", "confirmed", provider)
        return TokenAnnotation(surface, lemma, "X", "needs_review", provider)

    def _is_real_infinitive(self, surface: str) -> bool:
        """Return True if the surface is a real infinitive, not a false positive like گردن."""
        if surface in self._kazem_infinitives:
            return True
        if self._hazm_lemmatizer is None:
            return True
        try:
            return "#" in self._hazm_lemmatizer.lemmatize(surface, "V")
        except Exception:
            return True

    def annotate_word(self, word: str, pos_tag: str | None = None) -> TokenAnnotation:
        surface = normalize_surface(word)
        lemma = self._lemma(surface)

        if _is_infinitive(surface) and self._is_real_infinitive(surface):
            return TokenAnnotation(surface, surface, "INF", "pattern", self.provider)

        lexical = self._lexicon_annotation(surface, lemma)
        if lexical.confidence == "confirmed":
            return lexical

        pos = normalize_pos_tag(pos_tag)
        if pos != "X":
            return TokenAnnotation(surface, lemma, pos, "tagged", self.provider)
        return lexical

    def annotate_words(self, words: Iterable[str]) -> list[dict]:
        normalized = [normalize_surface(w) for w in words if normalize_surface(w)]
        tags: dict[int, str] = {}
        if self._hazm_tagger is not None and normalized:
            try:
                tagged = self._hazm_tagger.tag(normalized)
                for i, item in enumerate(tagged):
                    if isinstance(item, (list, tuple)) and len(item) >= 2:
                        tags[i] = str(item[1])
            except Exception:
                tags = {}
        return [self.annotate_word(w, tags.get(i)).to_dict() for i, w in enumerate(normalized)]


def _part_pos(part: str, lexicon: dict[str, set[str]]) -> tuple[str, str]:
    p = part.strip(ZWNJ + "- ")
    lemma = strip_nominal_suffixes(p)
    for pos in ("PREFIX", "NOUN", "ADJ", "PRESENT_STEM", "PAST_STEM"):
        if p in lexicon[pos] or lemma in lexicon[pos]:
            return pos, "confirmed"
    if len(p) >= 2 and p not in BOUND_CLITICS and p not in BOUND_PREFIXES:
        return "X", "needs_review"
    return "X", "reject"


def _part_lemma(part: str, lexicon: dict[str, set[str]]) -> str:
    p = part.strip(ZWNJ + "- ")
    for pos in ("PREFIX", "NOUN", "ADJ", "PRESENT_STEM", "PAST_STEM"):
        if p in lexicon[pos]:
            return p
    return strip_nominal_suffixes(p)


CONSTRUCTION_PATTERNS = {
    "nn": ("NOUN", "NOUN", "اسم + اسم"),
    "prefix_n": ("PREFIX", "NOUN", "پیشوند + اسم"),
    "prefix_adj": ("PREFIX", "ADJ", "پیشوند + صفت"),
    "adj_n": ("ADJ", "NOUN", "صفت + اسم"),
    "n_adj": ("NOUN", "ADJ", "اسم + صفت"),
    "n_present": ("NOUN", "PRESENT_STEM", "اسم + بن مضارع"),
    "present_n": ("PRESENT_STEM", "NOUN", "بن مضارع + اسم"),
}


def _candidate(surface: str, left: str, right: str, rule: dict, lexicon: dict[str, set[str]]) -> Optional[dict]:
    left_pos, left_conf = _part_pos(left, lexicon)
    right_pos, right_conf = _part_pos(right, lexicon)
    if "reject" in (left_conf, right_conf):
        return None
    construction = None
    for cid, (lpos, rpos, _label) in CONSTRUCTION_PATTERNS.items():
        if left_pos == lpos and right_pos == rpos:
            construction = cid
            break
    if construction is None:
        return None
    confidence = "pos_validated" if left_conf == "confirmed" and right_conf == "confirmed" else "needs_review"
    label = CONSTRUCTION_PATTERNS[construction][2]
    return {
        "surface": surface,
        "left": left,
        "right": right,
        "left_lemma": _part_lemma(left, lexicon),
        "right_lemma": _part_lemma(right, lexicon),
        "left_pos": left_pos,
        "right_pos": right_pos,
        "rule_id": f"{construction}-{rule['id']}",
        "rule_label": f"{label}، {rule['label']}",
        "construction": construction,
        "confidence": confidence,
    }


def extract_compound_candidates(words: Iterable[str], noun_lexicon: Optional[set[str]] = None) -> list[dict]:
    """Extract candidate N+N compounds from token surfaces.

    ZWNJ and hyphen compounds can be segmented directly. Fused compounds are
    split only when both sides are known nouns in the lexicon, keeping that
    high-noise rule conservative.
    """
    nouns = noun_lexicon or load_noun_lexicon()
    lexicon = load_construction_lexicon()
    lexicon["NOUN"] = nouns
    out: list[dict] = []
    seen: set[tuple[str, str, str, str]] = set()

    for raw in words:
        word = normalize_surface(raw)
        if len(word) < 3:
            continue

        for rule in COMPOUND_RULES:
            sep = rule["separator"]
            if sep:
                if sep not in word:
                    continue
                left, right = word.split(sep, 1)
                cand = _candidate(word, left, right, rule, lexicon)
                if cand:
                    key = (cand["surface"], cand["left"], cand["right"], cand["rule_id"])
                    if key not in seen:
                        seen.add(key)
                        out.append(cand)
                continue

            # Fused constructions: try known left boundaries only.
            possible_lefts = lexicon["PREFIX"] | lexicon["NOUN"] | lexicon["ADJ"] | lexicon["PRESENT_STEM"]
            for left in possible_lefts:
                if not word.startswith(left) or len(word) <= len(left) + 1:
                    continue
                other = word[len(left):]
                if not any(other in lexicon[pos] for pos in ("NOUN", "ADJ", "PRESENT_STEM")):
                    continue
                cand = _candidate(word, left, other, rule, lexicon)
                if cand:
                    key = (cand["surface"], cand["left"], cand["right"], cand["rule_id"])
                    if key not in seen:
                        seen.add(key)
                        out.append(cand)
    return out
