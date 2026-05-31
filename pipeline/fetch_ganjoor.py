"""
Stream Ganjoor classical poetry into Passage objects.

Source: SQLite dump from https://github.com/ganjoor/desktop/releases
Default location: data/raw/ganjoor.db (downloaded manually; see README).

Schema (Ganjoor desktop dump):
    poet   (id, name, cat_id, description)
    cat    (id, poet_id, text, url, parent_id)
    poem   (id, cat_id, title, url)
    verse  (poem_id, vorder, position, text)
        position: 0 = right hemistich, 1 = left hemistich,
                  2 = single line,     3 = paragraph (prose)

A "passage" here is a couplet — a pair (position=0, position=1) at the same
poem with consecutive vorder values. Single-line and prose verses are skipped
in Phase 1 (they belong to a future classical_prose ingest pass).
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Iterator, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.passages import Passage, collect_affixes

try:
    from hazm import Normalizer, word_tokenize
    _normalizer = Normalizer()
except ImportError:  # pragma: no cover
    def word_tokenize(t): return t.split()
    class _N:
        def normalize(self, t): return t
    _normalizer = _N()


DEFAULT_DB_PATH = ROOT / "data" / "raw" / "ganjoor.db"
POET_CENTURIES_PATH = ROOT / "data" / "poet_centuries.json"

GANJOOR_BASE_URL = "https://ganjoor.net"


def _load_poet_centuries() -> dict[str, int]:
    if not POET_CENTURIES_PATH.exists():
        return {}
    with open(POET_CENTURIES_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    return {k: v for k, v in raw.items() if not k.startswith("_") and isinstance(v, int)}


def _slug_from_url(url: Optional[str]) -> Optional[str]:
    """Extract the leading poet slug from a Ganjoor URL (e.g. /hafez/ghazal/...)."""
    if not url:
        return None
    parts = [p for p in url.strip("/").split("/") if p]
    return parts[0] if parts else None


def _normalize_tokens(text: str) -> list[str]:
    text = _normalizer.normalize(text)
    tokens = word_tokenize(text)
    out: list[str] = []
    for t in tokens:
        t = t.strip("،؛:.!؟»«()[]")
        if 2 <= len(t) <= 30 and any("؀" <= c <= "ۿ" for c in t):
            out.append(t)
    return out


_POEM_POET_SQL = """
WITH RECURSIVE poet_of(cat_id, poet_id) AS (
    SELECT id, poet_id FROM cat WHERE poet_id IS NOT NULL AND poet_id <> 0
    UNION ALL
    SELECT c.id, p.poet_id
      FROM cat c
      JOIN poet_of p ON c.parent_id = p.cat_id
)
SELECT poem.id, poet.id, poet.name, poet.cat_id
  FROM poem
  JOIN poet_of      ON poem.cat_id = poet_of.cat_id
  JOIN poet         ON poet.id    = poet_of.poet_id
"""


def _build_poem_to_poet(conn: sqlite3.Connection) -> dict[int, dict]:
    """Map poem_id -> {poet_id, poet_name, root_cat_id} via recursive cat walk."""
    out: dict[int, dict] = {}
    for poem_id, poet_id, poet_name, root_cat_id in conn.execute(_POEM_POET_SQL):
        out[poem_id] = {"poet_id": poet_id, "poet_name": poet_name, "root_cat_id": root_cat_id}
    return out


def _build_poet_url_slugs(conn: sqlite3.Connection) -> dict[int, str]:
    """Map poet_id -> URL slug (first path segment of the root cat's URL)."""
    out: dict[int, str] = {}
    for poet_id, cat_url in conn.execute(
        "SELECT poet.id, cat.url FROM poet JOIN cat ON cat.id = poet.cat_id"
    ):
        slug = _slug_from_url(cat_url)
        if slug:
            out[poet_id] = slug
    return out


_VERSE_PAIRS_SQL = """
SELECT
    v1.poem_id        AS poem_id,
    v1.vorder         AS vorder,
    v1.text           AS text_right,
    v2.text           AS text_left,
    poem.title        AS poem_title,
    poem.url          AS poem_url
FROM verse v1
JOIN verse v2
  ON v2.poem_id = v1.poem_id
 AND v2.vorder  = v1.vorder + 1
 AND v1.position = 0
 AND v2.position = 1
JOIN poem ON poem.id = v1.poem_id
ORDER BY v1.poem_id, v1.vorder
"""


def _emit_poem(
    poem_id: int,
    poem_title: Optional[str],
    poem_url: Optional[str],
    couplets: list[tuple[int, str]],   # (vorder_anchor, "right / left")
    poet_info: dict,
    poet_slug: Optional[str],
    century: Optional[int],
    layer: str,
) -> Iterator[Passage]:
    """Turn a poem's pre-buffered couplets into Passage objects with neighbor context."""
    url = None
    if poem_url:
        url = f"{GANJOOR_BASE_URL}{poem_url}" if poem_url.startswith("/") else f"{GANJOOR_BASE_URL}/{poem_url}"

    for i, (vorder, passage_text) in enumerate(couplets):
        normalized_tokens = _normalize_tokens(passage_text)
        if not normalized_tokens:
            continue
        normalized_text = _normalizer.normalize(passage_text)
        suffixes, prefixes = collect_affixes(normalized_tokens)
        ctx_before = couplets[i - 1][1] if i > 0 else ""
        ctx_after = couplets[i + 1][1] if i + 1 < len(couplets) else ""

        yield Passage(
            passage_id=f"ganjoor_{poem_id}_{vorder}",
            text=passage_text,
            text_normalized=normalized_text,
            words=normalized_tokens,
            suffixes=suffixes,
            prefixes=prefixes,
            context_before=ctx_before,
            context_after=ctx_after,
            corpus_layer=layer,
            poet=poet_info.get("poet_name"),
            book=poem_title,
            century=century,
            poem_id=poem_id,
            verse_index=vorder,
            url=url,
        )


def stream_passages(
    db_path: Optional[Path] = None,
    limit: Optional[int] = None,
    layer: str = "classical_poetry",
) -> Iterator[Passage]:
    """Yield one Passage per couplet in the Ganjoor SQLite dump."""
    path = Path(db_path or os.environ.get("GANJOOR_DB", DEFAULT_DB_PATH))
    if not path.exists():
        raise FileNotFoundError(
            f"Ganjoor SQLite not found at {path}. "
            "Download from https://github.com/ganjoor/desktop/releases "
            "and place at data/raw/ganjoor.db (or set $GANJOOR_DB)."
        )

    centuries = _load_poet_centuries()
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        conn.execute("PRAGMA query_only = ON")
        poem_to_poet = _build_poem_to_poet(conn)
        poet_slugs = _build_poet_url_slugs(conn)

        cursor = conn.cursor()
        cursor.execute(_VERSE_PAIRS_SQL)

        # Buffer one poem's couplets at a time so neighbor context is in-memory only.
        current_poem: Optional[int] = None
        current_title: Optional[str] = None
        current_url: Optional[str] = None
        buffer: list[tuple[int, str]] = []
        yielded = 0

        def flush() -> Iterator[Passage]:
            nonlocal yielded
            if current_poem is None or not buffer:
                return
            poet_info = poem_to_poet.get(current_poem, {})
            poet_slug = poet_slugs.get(poet_info.get("poet_id"))
            century = centuries.get(poet_slug) if poet_slug else None
            for p in _emit_poem(current_poem, current_title, current_url, buffer,
                                poet_info, poet_slug, century, layer):
                yield p
                yielded += 1
                if limit is not None and yielded >= limit:
                    return

        for poem_id, vorder, text_right, text_left, poem_title, poem_url in cursor:
            if poem_id != current_poem:
                yield from flush()
                if limit is not None and yielded >= limit:
                    return
                current_poem = poem_id
                current_title = poem_title
                current_url = poem_url
                buffer = []
            buffer.append((vorder, f"{text_right} / {text_left}"))

        yield from flush()
    finally:
        conn.close()


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--db", help="path to ganjoor.db")
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--print", action="store_true", help="print sample passages")
    args = ap.parse_args()

    db = Path(args.db) if args.db else None
    for i, p in enumerate(stream_passages(db_path=db, limit=args.limit)):
        if args.print:
            print(f"#{i} {p.poet} | c.{p.century} | {p.text[:80]}")
    print(f"streamed {i + 1 if args.limit else 0} couplets")
