"""
Fetch a large Persian corpus from HuggingFace (CC-100 streaming).
Normalizes with Hazm and saves word frequencies for Morfessor training.

Target: 500k–1M unique words (vs current 1,400).
"""

from __future__ import annotations

import sys
import json
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

try:
    from hazm import Normalizer, word_tokenize
    _normalizer = Normalizer()
except ImportError:
    def word_tokenize(t): return t.split()
    class _N:
        def normalize(self, t): return t
    _normalizer = _N()


def _normalize(text: str) -> list[str]:
    text = _normalizer.normalize(text)
    tokens = word_tokenize(text)
    # keep purely Persian/Arabic-script tokens, length 2–20
    result = []
    for t in tokens:
        t = t.strip("،؛:.!؟»«()[]")
        if 2 <= len(t) <= 20 and all(
            "\u0600" <= c <= "\u06FF" or c == "\u200c" for c in t
        ):
            result.append(t)
    return result


def fetch_wikipedia_fa(n_articles: int = 50_000, output_dir: Path = ROOT / "data" / "corpus") -> Counter:
    """
    Stream n_articles from Persian Wikipedia (HuggingFace) and return word counter.
    Falls back to Leipzig direct download if HuggingFace unavailable.
    """
    from datasets import load_dataset

    print(f"[fetch] Streaming Persian Wikipedia (target: {n_articles:,} articles)...")
    try:
        ds = load_dataset("wikimedia/wikipedia", "20231101.fa", split="train", streaming=True)
        text_key = "text"
    except Exception as e:
        print(f"[fetch] wikimedia/wikipedia failed ({e}), trying legacy wikipedia...")
        try:
            ds = load_dataset("wikipedia", "20220301.fa", split="train", streaming=True)
            text_key = "text"
        except Exception as e2:
            print(f"[fetch] Wikipedia also failed ({e2})")
            raise

    freq: Counter = Counter()
    seen = 0
    for item in ds:
        text = item.get(text_key, "")
        words = _normalize(text)
        freq.update(words)
        seen += 1
        if seen % 5_000 == 0:
            print(f"  articles={seen:,}  unique_words={len(freq):,}", flush=True)
        if seen >= n_articles:
            break

    print(f"[fetch] Done. {seen:,} articles, {len(freq):,} unique words, {sum(freq.values()):,} total tokens")
    return freq


def fetch_cc100(n_sentences: int = 300_000, output_dir: Path = ROOT / "data" / "corpus") -> Counter:
    """Alias kept for backwards compat — delegates to Wikipedia."""
    return fetch_wikipedia_fa(n_articles=n_sentences // 6, output_dir=output_dir)


def save_corpus(freq: Counter, output_dir: Path):
    """Merge fetched frequencies with existing manual corpus and save."""
    output_dir.mkdir(parents=True, exist_ok=True)
    proc = ROOT / "data" / "processed"
    proc.mkdir(parents=True, exist_ok=True)

    # Load existing freq (from manual corpus) if present
    existing_path = proc / "word_freq.json"
    if existing_path.exists():
        with open(existing_path, encoding="utf-8") as f:
            existing = json.load(f)
        for w, c in existing.items():
            freq[w] = freq.get(w, 0) + c
        print(f"[fetch] Merged with existing freq ({len(existing):,} words)")

    # Save merged word list (for Morfessor) — top 200k words
    top_words = [w for w, _ in freq.most_common(200_000)]
    word_list_path = output_dir / "fa_large_word_list.txt"
    with open(word_list_path, "w", encoding="utf-8") as f:
        f.write("\n".join(top_words))
    print(f"[fetch] Word list saved → {word_list_path}  ({len(top_words):,} words)")

    # Save full freq JSON
    freq_path = proc / "word_freq.json"
    with open(freq_path, "w", encoding="utf-8") as f:
        json.dump(dict(freq.most_common(200_000)), f, ensure_ascii=False)
    print(f"[fetch] Frequency JSON saved → {freq_path}")

    return word_list_path


# ── Passage-level extraction (for the ES KWIC index) ─────────────────────────
#
# `stream_wikipedia_passages` yields one `Passage` per paragraph (200–400 chars).
# Each passage carries the previous and next paragraph as inline context so the
# KWIC display needs no extra lookups. This coexists with the word-frequency
# pipeline above — they read the same upstream stream but produce different
# outputs.

PASSAGE_MIN_CHARS = 200
PASSAGE_MAX_CHARS = 400


def _split_paragraphs(text: str) -> list[str]:
    """Split on blank lines, then merge/split to land in the [MIN, MAX] window."""
    raw = [p.strip() for p in text.split("\n") if p.strip()]
    out: list[str] = []
    buf = ""
    for para in raw:
        if not buf:
            buf = para
        elif len(buf) + 1 + len(para) <= PASSAGE_MAX_CHARS:
            buf = f"{buf} {para}"
        else:
            if len(buf) >= PASSAGE_MIN_CHARS:
                out.append(buf)
            buf = para
        # If buf is already long enough, flush — keeps long paragraphs as their own unit.
        while len(buf) >= PASSAGE_MAX_CHARS:
            cut = buf.rfind(" ", PASSAGE_MIN_CHARS, PASSAGE_MAX_CHARS)
            if cut == -1:
                cut = PASSAGE_MAX_CHARS
            out.append(buf[:cut].strip())
            buf = buf[cut:].strip()
    if buf and len(buf) >= PASSAGE_MIN_CHARS:
        out.append(buf)
    return out


def stream_wikipedia_passages(
    limit: int | None = None,
    layer: str = "modern_standard",
    n_articles: int = 50_000,
):
    """
    Yield `Passage` objects from Persian Wikipedia. Each passage carries
    `context_before` / `context_after` from neighbouring paragraphs in the
    same article.
    """
    from datasets import load_dataset
    from pipeline.passages import Passage, collect_affixes

    try:
        ds = load_dataset("wikimedia/wikipedia", "20231101.fa", split="train", streaming=True)
    except Exception:
        ds = load_dataset("wikipedia", "20220301.fa", split="train", streaming=True)

    yielded = 0
    for article_idx, item in enumerate(ds):
        if article_idx >= n_articles:
            break
        text = item.get("text", "")
        title = item.get("title", "") or f"wiki_{article_idx}"
        url = item.get("url")

        paragraphs = _split_paragraphs(text)
        if not paragraphs:
            continue

        for i, para in enumerate(paragraphs):
            normalized_tokens = _normalize(para)
            if not normalized_tokens:
                continue
            normalized_text = _normalizer.normalize(para)
            suffixes, prefixes = collect_affixes(normalized_tokens)

            yield Passage(
                passage_id=f"wiki_{article_idx}_{i}",
                text=para,
                text_normalized=normalized_text,
                words=normalized_tokens,
                suffixes=suffixes,
                prefixes=prefixes,
                context_before=paragraphs[i - 1] if i > 0 else "",
                context_after=paragraphs[i + 1] if i + 1 < len(paragraphs) else "",
                corpus_layer=layer,
                book=title,
                url=url,
            )
            yielded += 1
            if limit is not None and yielded >= limit:
                return


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300_000
    freq = fetch_cc100(n_sentences=n)
    save_corpus(freq, ROOT / "data" / "corpus")
