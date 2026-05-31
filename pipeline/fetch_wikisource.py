"""
Stream Persian Wikisource (classical prose) into Passage objects.

Source: HuggingFace dataset `wikimedia/wikisource`, config `20231201.fa`.
Yields one Passage per paragraph (200–400 chars), with neighbouring paragraphs
from the same article as inline context.

Same paragraph-window logic as fetch_corpus.stream_wikipedia_passages — the
two could share helpers, but they're kept separate so each layer's ingest
behaviour can diverge later (e.g. Wikisource needs more aggressive header
stripping).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterator, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.passages import Passage, collect_affixes
from pipeline.fetch_corpus import _normalize as _normalize_tokens, _normalizer, _split_paragraphs


def stream_passages(
    limit: Optional[int] = None,
    layer: str = "classical_prose",
    n_articles: int = 20_000,
) -> Iterator[Passage]:
    from datasets import load_dataset

    ds = load_dataset("wikimedia/wikisource", "20231201.fa", split="train", streaming=True)

    yielded = 0
    for article_idx, item in enumerate(ds):
        if article_idx >= n_articles:
            break
        text = item.get("text", "") or ""
        title = item.get("title", "") or f"wikisource_{article_idx}"
        url = item.get("url")

        paragraphs = _split_paragraphs(text)
        if not paragraphs:
            continue

        for i, para in enumerate(paragraphs):
            normalized_tokens = _normalize_tokens(para)
            if not normalized_tokens:
                continue
            normalized_text = _normalizer.normalize(para)
            suffixes, prefixes = collect_affixes(normalized_tokens)

            yield Passage(
                passage_id=f"wikisource_{article_idx}_{i}",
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
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    for i, p in enumerate(stream_passages(limit=args.limit)):
        print(f"#{i} {p.book[:30]} | {p.text[:80]}")
