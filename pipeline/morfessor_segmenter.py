"""
Persian morpheme segmenter backed by Morfessor.

This module is the single integration point between Morfessor and the ingest
pipeline.  Everything else in the pipeline imports from here; no other module
imports morfessor directly.

Workflow
--------
1. Training (once, offline):
       python -m pipeline.build_morfessor --source ganjoor --limit 200000

   This writes  data/processed/morfessor_persian.model  to disk.

2. Indexing (every ingest run):
       python -m pipeline.build_index --source ganjoor \
              --morfessor-model data/processed/morfessor_persian.model

   build_index loads the model, calls  passages.set_segmenter(seg) , then
   streams passages.  Every word in every passage is segmented with Morfessor;
   only morpheme-boundary segments are written to the ES  suffixes / prefixes
   keyword fields.

Public API
----------
  PersianMorfessorSegmenter.train(word_freq)  → segmenter
  PersianMorfessorSegmenter.load(path)        → segmenter | None
  segmenter.save(path)
  segmenter.segment(word)                     → list[str]
  segmenter.get_affixes(word)                 → (suffixes, prefixes)
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

try:
    import morfessor
    _MORFESSOR_OK = True
except ImportError:                         # graceful degradation in dev
    morfessor = None
    _MORFESSOR_OK = False


# ── Rule-based fallback (used when Morfessor is unavailable) ──────────────────
# These are the derivational affixes that the rules table seeds.  The fallback
# is deliberately conservative: it only fires when the stem remainder is ≥ 3
# chars so we don't split words like "ار" (3 chars) into nonsense.

_FALLBACK_SUFFIXES = [
    "نده", "شگاه", "مند", "ناک", "وار", "گین", "سار", "گار",
    "گر", "ان", "ار", "ون", "دن", "تن", "ا", "ه", "ش", "ی",
]
_FALLBACK_PREFIXES = [
    "نا", "بی", "با", "هم", "فرا", "برون", "درون", "پیش", "پس",
]


def _fallback_segment(word: str) -> list[str]:
    """Conservative rule-based segmenter used when Morfessor is unavailable."""
    for suf in sorted(_FALLBACK_SUFFIXES, key=len, reverse=True):
        if word.endswith(suf) and len(word) > len(suf) + 2:
            stem = word[: -len(suf)]
            if len(stem) >= 3:
                return [stem, suf]
    for pre in sorted(_FALLBACK_PREFIXES, key=len, reverse=True):
        if word.startswith(pre) and len(word) > len(pre) + 2:
            rest = word[len(pre):]
            if len(rest) >= 3:
                return [pre, rest]
    return [word]


# ── Main class ────────────────────────────────────────────────────────────────

class PersianMorfessorSegmenter:
    """
    Wraps a Morfessor BaselineModel for use in the ingest pipeline.

    Key design choice: we never store ALL substrings of a word.  We only index
    the morpheme-boundary segments that Morfessor (or the fallback) assigns.
    This converts the field from "bag of all substrings" to "bag of confirmed
    morpheme boundaries", eliminating the string-matching noise.

    Precision / recall trade-off
    ----------------------------
    Morfessor is an unsupervised segmenter — it will make errors, especially on
    loanwords and proper nouns.  These produce false negatives (a real affix is
    missed because Morfessor treats the word as monomorphemic).  This is the
    correct side to err on for corpus validation: it's better to have 80 clean
    examples than 800 noisy ones.
    """

    # Maximum length for a segment to be stored as a morphological affix.
    # Persian derivational affixes are all ≤ 6 chars; we allow 8 to be safe.
    MAX_AFFIX_LEN = 8

    def __init__(self, model=None, *, fallback: bool = True):
        self._model   = model            # Morfessor BaselineModel or None
        self._fallback = fallback        # use rule-based fallback when model=None

    # ── Construction ─────────────────────────────────────────────────────────

    @classmethod
    def train(
        cls,
        word_freq: dict[str, int],
        *,
        min_count: int = 2,
    ) -> "PersianMorfessorSegmenter":
        """
        Train a new Morfessor model on a word-frequency dictionary.

        Parameters
        ----------
        word_freq   : {word: corpus_count}  — typically built from the same
                      corpus that will be indexed.
        min_count   : words seen fewer than this many times are discarded before
                      training (they add noise without statistical evidence).
        """
        if not _MORFESSOR_OK:
            print("[morfessor] package not installed — returning fallback segmenter")
            return cls(None)

        data = [
            (count, word)
            for word, count in word_freq.items()
            if count >= min_count and len(word) >= 3
        ]
        print(f"[morfessor] training on {len(data):,} word types …")
        model = morfessor.BaselineModel()
        model.load_data(data)
        model.train_batch()
        print("[morfessor] training complete")
        return cls(model)

    def save(self, path: Path | str) -> None:
        if self._model is None:
            print("[morfessor] no model to save (using fallback)")
            return
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        morfessor.MorfessorIO().write_binary_model_file(str(path), self._model)
        print(f"[morfessor] model saved → {path}")

    @classmethod
    def load(cls, path: Path | str) -> Optional["PersianMorfessorSegmenter"]:
        """
        Load a pre-trained model.  Returns None (not an exception) when the
        model file is missing so callers can fall through to string matching or
        the fallback segmenter without crashing.
        """
        path = Path(path)
        if not _MORFESSOR_OK:
            print("[morfessor] package not installed — cannot load model")
            return None
        if not path.exists():
            print(f"[morfessor] model file not found: {path}")
            return None
        model = morfessor.MorfessorIO().read_binary_model_file(str(path))
        print(f"[morfessor] model loaded ← {path}")
        return cls(model)

    # ── Core segmentation ─────────────────────────────────────────────────────

    def segment(self, word: str) -> list[str]:
        """
        Segment a word into morphemes.

        Returns a list of strings that concatenate to the original word.
        Returns  [word]  (no split) for monomorphemic words or when Morfessor
        fails.
        """
        if not word:
            return []
        if self._model is None:
            return _fallback_segment(word) if self._fallback else [word]
        try:
            segs, _ = self._model.viterbi_segment(word)   # returns (segments, cost)
            return list(segs)
        except Exception:
            return [word]

    # U+200C ZERO-WIDTH NON-JOINER — used between prefix and stem in Persian
    # orthography (e.g. بی‌خرد).  Morfessor keeps it attached to one segment;
    # we strip it so that the indexed morpheme "بی" matches rule table entries
    # that also store it without ZWNJ.
    _ZWNJ = "‌"

    @staticmethod
    def _clean(s: str) -> str:
        """Strip zero-width non-joiners from a morpheme segment."""
        return s.replace(PersianMorfessorSegmenter._ZWNJ, "")

    def get_affixes(self, word: str) -> tuple[list[str], list[str]]:
        """
        Return (suffixes, prefixes) for a word based on Morfessor segmentation.

        Only morpheme-boundary segments are returned — never all substrings.
        For a monomorphemic word (single segment) both lists are empty.

        ZWNJ (U+200C) is stripped from all returned morphemes so they match
        rule table entries (which store e.g. 'بی', not 'بی‌').

        Multi-segment combinations are also added so that rules stored as e.g.
        "نده" match even when Morfessor splits into ["نو", "یس", "نده"].

        Example
        -------
        segment("خریدار") → ["خرید", "ار"]
          → suffixes = ["ار"]       prefixes = ["خرید"]

        segment("ناخوشایند") → ["نا", "خوش", "ایند"]
          → suffixes = ["ایند", "خوشایند"]   prefixes = ["نا", "ناخوش"]
        """
        segs = self.segment(word)
        if len(segs) < 2:
            return [], []

        suffixes: list[str] = []
        prefixes: list[str] = []
        maxlen = self.MAX_AFFIX_LEN

        # Suffix = last segment; also progressively longer combos from the right
        for start in range(len(segs) - 1, 0, -1):
            combined = self._clean("".join(segs[start:]))
            if 1 <= len(combined) <= maxlen:
                suffixes.append(combined)
            else:
                break   # getting longer — stop

        # Prefix = first segment; also progressively longer combos from the left
        for end in range(1, len(segs)):
            combined = self._clean("".join(segs[:end]))
            if 1 <= len(combined) <= maxlen:
                prefixes.append(combined)
            else:
                break

        return suffixes, prefixes

    # ── Batch helper ──────────────────────────────────────────────────────────

    def collect_passage_affixes(
        self, words: list[str]
    ) -> tuple[list[str], list[str]]:
        """
        Union of Morfessor-confirmed affixes across all words in a passage.
        Deduped, insertion-order preserved.
        """
        suf_seen: dict[str, None] = {}
        pre_seen: dict[str, None] = {}
        for w in words:
            s, p = self.get_affixes(w)
            for x in s:
                suf_seen.setdefault(x, None)
            for x in p:
                pre_seen.setdefault(x, None)
        return list(suf_seen), list(pre_seen)

    # ── Diagnostics ───────────────────────────────────────────────────────────

    def demo(self, words: list[str]) -> None:
        """Print segmentation results for a list of test words."""
        print(f"\n{'word':25s}  {'segments':40s}  suffixes  prefixes")
        print("-" * 85)
        for w in words:
            segs = self.segment(w)
            s, p = self.get_affixes(w)
            seg_str = " + ".join(segs) if len(segs) > 1 else f"[{segs[0]}]"
            print(f"{w:25s}  {seg_str:40s}  {s}  {p}")
