"""
Module 1b: Text normalization using Hazm.
Converts raw Persian text (from OCR or files) into clean, tokenized word lists.
"""

import re
import json
from pathlib import Path
from collections import Counter

try:
    from hazm import Normalizer, word_tokenize
    HAZM_AVAILABLE = True
except ImportError:
    HAZM_AVAILABLE = False
    print("[warn] hazm not installed — using basic fallback normalizer")


def normalize_text(text: str) -> str:
    """Normalize Persian text: fix spacing, unify characters, remove noise."""
    if HAZM_AVAILABLE:
        normalizer = Normalizer()
        return normalizer.normalize(text)

    # Fallback: minimal regex-based normalization
    text = text.replace("ك", "ک").replace("ي", "ی")  # Arabic → Persian chars
    text = text.replace("\u200c", " ")                 # ZWNJ → space
    text = re.sub(r"[#\*\[\]<>«»/\\|]", " ", text)    # remove noise
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize(text: str) -> list[str]:
    """Tokenize Persian text into word tokens."""
    if HAZM_AVAILABLE:
        return word_tokenize(text)

    # Fallback: split on whitespace + punctuation
    tokens = re.findall(r"[\u0600-\u06FF\u200c]+", text)
    return [t for t in tokens if len(t) > 1]


def build_word_frequency(corpus_path: Path) -> Counter:
    """Read corpus file, normalize, tokenize, count word frequencies."""
    counter = Counter()
    with open(corpus_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            normalized = normalize_text(line)
            tokens = tokenize(normalized)
            counter.update(tokens)
    return counter


def save_word_list(counter: Counter, output_path: Path, min_freq: int = 1) -> None:
    """Save word list in Morfessor format: 'count word' per line."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for word, count in counter.most_common():
            if count >= min_freq and len(word) >= 2:
                f.write(f"{count} {word}\n")
    print(f"[normalize] Saved {len(counter)} unique words → {output_path}")


def save_frequency_json(counter: Counter, output_path: Path) -> None:
    """Save frequencies as JSON for API use."""
    data = dict(counter.most_common(10000))
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"[normalize] Saved frequency JSON → {output_path}")


if __name__ == "__main__":
    base = Path(__file__).parent.parent
    corpus = base / "data" / "corpus" / "fa_corpus.txt"
    processed = base / "data" / "processed"

    freq = build_word_frequency(corpus)
    save_word_list(freq, processed / "word_list.txt")
    save_frequency_json(freq, processed / "word_freq.json")
    print(f"[normalize] Total unique words: {len(freq)}")
    print(f"[normalize] Top 20: {freq.most_common(20)}")
