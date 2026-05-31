"""
Module 2: Unsupervised morpheme segmentation using Morfessor.
Trains on the Persian word list and builds a morpheme database.

Key idea: Morfessor learns morpheme boundaries from raw text statistics.
For نویسنده it discovers [نویس] + [نده] without any labeled data.
"""

import json
import pickle
from pathlib import Path
from collections import defaultdict

try:
    import morfessor
    MORFESSOR_AVAILABLE = True
except ImportError:
    MORFESSOR_AVAILABLE = False
    print("[warn] morfessor not installed — using rule-based fallback segmenter")


# ── Fallback: rule-based segmenter using known Persian affixes ────────────────

KNOWN_SUFFIXES_PRESENT = ["نده", "شگاه", "مان", "گار", "ش", "ان", "ا", "گر"]
KNOWN_SUFFIXES_PAST    = ["نی", "گار", "ار", "گی", "ه", "ن"]
ALL_SUFFIXES = KNOWN_SUFFIXES_PRESENT + KNOWN_SUFFIXES_PAST

def fallback_segment(word: str) -> list[str]:
    """Simple rule-based segmenter as fallback when Morfessor unavailable."""
    for suffix in sorted(ALL_SUFFIXES, key=len, reverse=True):
        if word.endswith(suffix) and len(word) > len(suffix) + 1:
            stem = word[: -len(suffix)]
            if len(stem) >= 2:
                return [stem, suffix]
    return [word]


# ── Morfessor training ────────────────────────────────────────────────────────

def train_morfessor(word_list_path: Path, model_path: Path) -> object:
    """Train Morfessor model on Persian word list."""
    if not MORFESSOR_AVAILABLE:
        print("[morfessor] Falling back to rule-based segmenter")
        return None

    io = morfessor.MorfessorIO()
    data = list(io.read_corpus_file(str(word_list_path)))
    model = morfessor.BaselineModel()
    model.load_data(data)
    model.train_batch()
    io.write_binary_model_file(str(model_path), model)
    print(f"[morfessor] Model trained and saved → {model_path}")
    return model


def load_morfessor(model_path: Path):
    """Load pre-trained Morfessor model."""
    if not MORFESSOR_AVAILABLE or not model_path.exists():
        return None
    io = morfessor.MorfessorIO()
    return io.read_binary_model_file(str(model_path))


def segment_word(word: str, model) -> tuple[list[str], float]:
    """
    Segment a word into morphemes.
    Returns (segments, log_probability).
    log_prob close to 0 = high confidence; very negative = uncertain.
    """
    if model is None:
        segs = fallback_segment(word)
        score = 0.7 if len(segs) > 1 else 0.3
        return segs, score

    try:
        segments, logp = model.viterbi_segment(word)   # returns (segments, cost)
        score = min(1.0, max(0.0, 1.0 + logp / 30.0))
        return segments, score
    except Exception:
        return [word], 0.2


# ── Build morpheme database ───────────────────────────────────────────────────

def build_morpheme_db(verbs: list[dict], freq_data: dict, model) -> dict:
    """
    For each verb, segment all its attested forms and candidate forms.
    Build a database of: morphemes, affix stats, word segments.
    """
    db = {
        "morphemes": {},   # stem → {frequency, words, parent_verbs}
        "affixes":   {},   # suffix → {frequency, attested_count, total_count}
        "words":     {},   # word → {segments, morfessor_score, corpus_freq}
    }

    # Process each verb
    for verb in verbs:
        present = verb["presentStem"]
        past    = verb["pastStem"]
        attested = verb.get("attestedForms", [])

        # Add stems to morpheme DB
        for stem in [present, past]:
            if stem not in db["morphemes"]:
                db["morphemes"][stem] = {
                    "frequency": freq_data.get(stem, 0),
                    "words": [],
                    "parent_verbs": []
                }
            if verb["infinitive"] not in db["morphemes"][stem]["parent_verbs"]:
                db["morphemes"][stem]["parent_verbs"].append(verb["infinitive"])

        # Segment attested forms
        for word in attested:
            segs, score = segment_word(word, model)
            db["words"][word] = {
                "segments":       segs,
                "morfessor_score": round(score, 3),
                "corpus_freq":    freq_data.get(word, 0),
                "parent_verb":    verb["infinitive"],
                "attested":       True
            }

            # Update affix stats
            if len(segs) >= 2:
                affix = segs[-1]
                if affix not in db["affixes"]:
                    db["affixes"][affix] = {
                        "frequency": 0,
                        "attested_count": 0,
                        "total_count": 0
                    }
                db["affixes"][affix]["frequency"]      += freq_data.get(word, 0)
                db["affixes"][affix]["attested_count"] += 1
                db["affixes"][affix]["total_count"]    += 1

    # Compute productivity score for each affix
    for affix, stats in db["affixes"].items():
        total = stats["total_count"]
        stats["productivity"] = round(
            stats["attested_count"] / total if total > 0 else 0, 3
        )

    print(f"[morfessor] DB built: {len(db['morphemes'])} morphemes, "
          f"{len(db['affixes'])} affixes, {len(db['words'])} words")
    return db


def discover_rules_from_morfessor(
    model,
    verb_stems: list[str],
    freq_data: dict,
    min_stems: int = 2,
    min_freq: int = 2,
) -> dict:
    """
    Data-driven rule discovery: scan the corpus vocabulary, segment each word
    with Morfessor, and extract suffixes that consistently follow known verb stems.

    Returns dict of {suffix: {stems, count, productivity, example_words}}.
    """
    from collections import defaultdict

    stem_set = set(verb_stems)
    suffix_stems: dict[str, set] = defaultdict(set)
    suffix_words: dict[str, list] = defaultdict(list)

    for word, freq in freq_data.items():
        if freq < min_freq:
            continue

        segs, score = segment_word(word, model)

        # --- Morfessor-confirmed segmentation ---
        if len(segs) >= 2 and segs[0] in stem_set:
            suffix = "".join(segs[1:])
            if 1 <= len(suffix) <= 8:
                suffix_stems[suffix].add(segs[0])
                suffix_words[suffix].append(word)
            continue  # don't double-count

        # --- String-match fallback (confirms Morfessor when it under-segments) ---
        for stem in stem_set:
            if len(word) > len(stem) + 1 and word.startswith(stem):
                suffix = word[len(stem):]
                if 1 <= len(suffix) <= 8:
                    suffix_stems[suffix].add(stem)
                    suffix_words[suffix].append(word)
                break

    # Build discovery report: only suffixes seen with ≥ min_stems distinct stems
    discovered: dict = {}
    for suffix, stems in suffix_stems.items():
        if len(stems) >= min_stems:
            n = len(stems)
            discovered[suffix] = {
                "stems":         sorted(stems),
                "count":         n,
                "example_words": suffix_words[suffix][:8],
                "productivity":  "high" if n >= 6 else "medium" if n >= 3 else "low",
            }

    # Sort by count descending
    discovered = dict(sorted(discovered.items(), key=lambda x: -x[1]["count"]))
    return discovered


def save_discovered_rules(rules: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rules, f, ensure_ascii=False, indent=2)
    print(f"[morfessor] Discovered rules saved → {path}  ({len(rules)} suffixes)")


def save_morpheme_db(db: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    print(f"[morfessor] Morpheme DB saved → {path}")


if __name__ == "__main__":
    import json
    base = Path(__file__).parent.parent

    word_list  = base / "data" / "processed" / "word_list.txt"
    freq_file  = base / "data" / "processed" / "word_freq.json"
    model_path = base / "data" / "processed" / "morfessor.model"
    db_path    = base / "data" / "processed" / "morpheme_db.json"
    verbs_file = base / "data" / "verbs.json"

    with open(freq_file, encoding="utf-8") as f:
        freq_data = json.load(f)

    with open(verbs_file, encoding="utf-8") as f:
        verbs = json.load(f)["verbs"]

    model = train_morfessor(word_list, model_path)
    db = build_morpheme_db(verbs, freq_data, model)
    save_morpheme_db(db, db_path)

    # Show sample segmentations
    test_words = ["نویسنده", "خواندنی", "آموزگار", "رفتار", "ماندگار", "بینا"]
    print("\n[morfessor] Sample segmentations:")
    for w in test_words:
        segs, score = segment_word(w, model)
        print(f"  {w:20s} → {' + '.join(segs):30s}  score={score:.2f}")
