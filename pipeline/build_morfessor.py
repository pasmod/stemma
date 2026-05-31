"""Train a Morfessor segmentation model on the Persian corpus."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEFAULT_MODEL_PATH = ROOT / "data" / "processed" / "morfessor_persian.model"


def _tokenize(text: str) -> list[str]:
    """Split normalized text into words, dropping empties."""
    return [w for w in text.split() if w]


def _stream_words(source: str, limit: int | None):
    """Yield word strings from a corpus source."""
    if source == "wiki":
        from pipeline.fetch_corpus import stream_wikipedia_passages as streamer
    elif source == "ganjoor":
        from pipeline.fetch_ganjoor import stream_passages as streamer
    elif source == "wikisource":
        from pipeline.fetch_wikisource import stream_passages as streamer
    elif source == "miras":
        from pipeline.fetch_miras import stream_passages as streamer
    else:
        raise ValueError(f"Unknown source: {source!r}")

    kwargs = {}
    if limit is not None:
        kwargs["limit"] = limit

    for passage in streamer(**kwargs):
        yield from passage.words


def build_word_freq(
    sources: list[str],
    limits: dict[str, int | None],
) -> Counter:
    """Stream passages from all sources and count word frequencies."""
    freq: Counter = Counter()
    for source in sources:
        limit = limits.get(source)
        desc  = f"{source}" + (f" (limit={limit:,})" if limit else "")
        print(f"[morfessor-train] collecting words from {desc} …")
        n = 0
        for word in _stream_words(source, limit):
            freq[word] += 1
            n += 1
            if n % 500_000 == 0:
                print(f"  … {n:,} tokens, {len(freq):,} types so far")
        print(f"  done: {n:,} tokens, {len(freq):,} types")
    return freq


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Train a Morfessor model on the Persian corpus."
    )
    ap.add_argument(
        "--source",
        action="append",
        dest="sources",
        metavar="SOURCE",
        help="Corpus source (wiki | ganjoor | wikisource | miras). Repeat for multiple.",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Cap number of passages per source (default: no limit).",
    )
    ap.add_argument(
        "--output",
        default=str(DEFAULT_MODEL_PATH),
        help=f"Where to save the trained model (default: {DEFAULT_MODEL_PATH})",
    )
    ap.add_argument(
        "--min-count",
        type=int,
        default=2,
        help="Discard words seen fewer than this many times before training (default: 2).",
    )
    ap.add_argument(
        "--demo",
        action="store_true",
        help="After training, print segmentations for a set of Persian test words.",
    )
    args = ap.parse_args()

    if not args.sources:
        ap.error("At least one --source is required (e.g. --source ganjoor)")

    limits = {s: args.limit for s in args.sources}

    freq = build_word_freq(args.sources, limits)
    total_types = len(freq)
    filtered    = {w: c for w, c in freq.items() if c >= args.min_count}
    print(
        f"[morfessor-train] vocabulary: {total_types:,} types total, "
        f"{len(filtered):,} retained (min_count={args.min_count})"
    )

    from pipeline.morfessor_segmenter import PersianMorfessorSegmenter
    seg = PersianMorfessorSegmenter.train(filtered, min_count=args.min_count)
    seg.save(Path(args.output))

    if args.demo:
        demo_words = [
            "نویسنده", "خریدار", "آموزگار", "ماندگار",
            "ناخوشایند", "بی‌خردی", "بازار", "دیوار", "کنار",
        ]
        seg.demo(demo_words)

    print(f"\n[morfessor-train] Done. Model: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
