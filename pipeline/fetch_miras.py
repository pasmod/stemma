"""
Stream MirasText (modern Persian news/web) into Passage objects.

MirasText is distributed as plain-text files that must be downloaded manually
from https://github.com/miras-tech/MirasText (the dataset asks you to fill a
form before access). Drop the files into `data/raw/miras/` — `.txt`, `.tsv`
or `.txt.gz` are all accepted.

This fetcher is intentionally tolerant of layout variation:
  • If a line contains tab characters, the LAST non-empty tab field is treated
    as the document text (MirasText typically uses TSV with metadata up front
    and the article body in the final column).
  • Otherwise the whole line is the document.
  • Lines under MIRAS_MIN_DOC_CHARS are skipped (likely metadata/empty).

One MirasText line == one Passage. Context is the first 200 characters of the
neighbouring documents in the same file (a weak proxy for thematic context;
files are typically grouped by source).
"""

from __future__ import annotations

import gzip
import sys
from pathlib import Path
from typing import Iterator, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.passages import Passage, collect_affixes
from pipeline.fetch_corpus import _normalize as _normalize_tokens, _normalizer


DEFAULT_DIR = ROOT / "data" / "raw" / "miras"
MIRAS_MIN_DOC_CHARS = 80
CONTEXT_CHARS = 200


def _open(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def _doc_text(line: str) -> str:
    line = line.strip()
    if not line:
        return ""
    if "\t" in line:
        # last non-empty tab field
        parts = [p.strip() for p in line.split("\t") if p.strip()]
        return parts[-1] if parts else ""
    return line


def _iter_docs_in_file(path: Path) -> Iterator[str]:
    with _open(path) as f:
        for line in f:
            doc = _doc_text(line)
            if len(doc) >= MIRAS_MIN_DOC_CHARS:
                yield doc


def stream_passages(
    src_dir: Optional[Path] = None,
    limit: Optional[int] = None,
    layer: str = "modern_news",
) -> Iterator[Passage]:
    src = Path(src_dir or DEFAULT_DIR)
    if not src.exists():
        raise FileNotFoundError(
            f"MirasText directory not found at {src}. "
            "Download from https://github.com/miras-tech/MirasText "
            "and unpack into data/raw/miras/."
        )

    files = sorted(
        [p for p in src.rglob("*") if p.is_file() and p.suffix in (".txt", ".tsv", ".gz")]
    )
    if not files:
        raise FileNotFoundError(f"no .txt/.tsv/.gz files found under {src}")

    yielded = 0
    for file_path in files:
        # Stream with a 3-doc rolling window so prev/next context is available
        # without holding the whole file in memory.
        prev: Optional[str] = None
        cur: Optional[str] = None
        cur_idx: int = -1

        def _emit(text: str, idx: int, before: str, after: str) -> Passage:
            normalized_tokens = _normalize_tokens(text)
            normalized_text = _normalizer.normalize(text)
            suffixes, prefixes = collect_affixes(normalized_tokens)
            return Passage(
                passage_id=f"miras_{file_path.stem}_{idx}",
                text=text,
                text_normalized=normalized_text,
                words=normalized_tokens,
                suffixes=suffixes,
                prefixes=prefixes,
                context_before=before,
                context_after=after,
                corpus_layer=layer,
                book=file_path.stem,
            )

        for i, doc in enumerate(_iter_docs_in_file(file_path)):
            if cur is not None:
                before = (prev[:CONTEXT_CHARS] if prev else "")
                after = doc[:CONTEXT_CHARS]
                p = _emit(cur, cur_idx, before, after)
                if p.words:
                    yield p
                    yielded += 1
                    if limit is not None and yielded >= limit:
                        return
            prev, cur, cur_idx = cur, doc, i

        if cur is not None:
            before = (prev[:CONTEXT_CHARS] if prev else "")
            p = _emit(cur, cur_idx, before, "")
            if p.words:
                yield p
                yielded += 1
                if limit is not None and yielded >= limit:
                    return


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", help="path to MirasText directory")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    src = Path(args.dir) if args.dir else None
    for i, p in enumerate(stream_passages(src_dir=src, limit=args.limit)):
        print(f"#{i} {p.book} | {p.text[:80]}")
