"""
Build / extend the Elasticsearch passage index.

CLI:
  python -m pipeline.build_index --layer modern_standard --source wiki --limit 10000
  python -m pipeline.build_index --create-only            # just create the index
  python -m pipeline.build_index --recreate               # drop + create

Sources are pluggable: each source module exposes `stream_passages(**kwargs)`
yielding `Passage` objects. The bulk loop is source-agnostic.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Iterable, Iterator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

from pipeline.passages import Passage, passage_to_es_doc, set_segmenter


INDEX_NAME = os.environ.get("ES_INDEX", "passages")

# Uses ES's built-in `persian` analyzer. ParsiAnalyzer (a third-party plugin) is
# a drop-in superset and can be swapped in once installed in the ES container —
# change "persian" to the plugin's analyzer name.
INDEX_MAPPING = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "analyzer": {
                "persian_default": {
                    "type": "persian",
                }
            }
        },
    },
    "mappings": {
        "properties": {
            "passage_id":      {"type": "keyword"},
            "text":            {"type": "text", "analyzer": "persian_default"},
            "text_normalized": {"type": "text", "analyzer": "persian_default"},
            "words":           {"type": "keyword"},
            "suffixes":        {"type": "keyword"},
            "prefixes":        {"type": "keyword"},
            "tokens": {
                "type": "nested",
                "properties": {
                    "surface":    {"type": "keyword"},
                    "lemma":      {"type": "keyword"},
                    "pos":        {"type": "keyword"},
                    "confidence": {"type": "keyword"},
                    "provider":   {"type": "keyword"},
                },
            },
            "compound_candidates": {
                "type": "nested",
                "properties": {
                    "surface":      {"type": "keyword"},
                    "left":         {"type": "keyword"},
                    "right":        {"type": "keyword"},
                    "left_lemma":   {"type": "keyword"},
                    "right_lemma":  {"type": "keyword"},
                    "left_pos":     {"type": "keyword"},
                    "right_pos":    {"type": "keyword"},
                    "rule_id":      {"type": "keyword"},
                    "rule_label":   {"type": "keyword"},
                    "construction":  {"type": "keyword"},
                    "confidence":   {"type": "keyword"},
                },
            },
            "context_before":  {"type": "text", "index": False},
            "context_after":   {"type": "text", "index": False},
            "corpus_layer":    {"type": "keyword"},
            "century":         {"type": "integer"},
            "poet":            {"type": "keyword"},
            "book":            {"type": "keyword"},
            "poem_id":         {"type": "integer"},
            "verse_index":     {"type": "integer"},
            "url":             {"type": "keyword"},
        }
    },
}


def get_es() -> Elasticsearch:
    return Elasticsearch(os.environ.get("ES_URL", "http://localhost:9200"), request_timeout=30)


def ensure_index(es: Elasticsearch, recreate: bool = False) -> None:
    exists = es.indices.exists(index=INDEX_NAME)
    if exists and recreate:
        print(f"[index] dropping existing index {INDEX_NAME!r}")
        es.indices.delete(index=INDEX_NAME)
        exists = False
    if not exists:
        print(f"[index] creating index {INDEX_NAME!r}")
        es.indices.create(index=INDEX_NAME, **INDEX_MAPPING)
    else:
        print(f"[index] index {INDEX_NAME!r} already exists")


def _actions(passages: Iterable[Passage], annotator=None, extract_compounds: bool = False) -> Iterator[dict]:
    nouns = None
    if extract_compounds:
        from pipeline.annotate import extract_compound_candidates, load_noun_lexicon
        nouns = load_noun_lexicon()
    for p in passages:
        if annotator is not None:
            p.extra["tokens"] = annotator.annotate_words(p.words)
        if extract_compounds:
            p.extra["compound_candidates"] = extract_compound_candidates(p.words, nouns)
        yield {
            "_index": INDEX_NAME,
            "_id": p.passage_id,
            "_source": passage_to_es_doc(p),
        }


def index_passages(
    es: Elasticsearch,
    passages: Iterable[Passage],
    chunk_size: int = 500,
    annotator=None,
    extract_compounds: bool = False,
) -> int:
    """Bulk-index a stream. Returns the number of successfully indexed docs."""
    success, errors = bulk(
        es,
        _actions(passages, annotator=annotator, extract_compounds=extract_compounds),
        chunk_size=chunk_size,
        raise_on_error=False,
        request_timeout=60,
    )
    if errors:
        print(f"[index] {len(errors)} errors; first: {errors[0]}", file=sys.stderr)
    return success


def _load_source(name: str):
    """Return the stream_passages callable for a given source name."""
    if name == "wiki":
        from pipeline.fetch_corpus import stream_wikipedia_passages
        return stream_wikipedia_passages
    if name == "ganjoor":
        from pipeline.fetch_ganjoor import stream_passages
        return stream_passages
    if name == "wikisource":
        from pipeline.fetch_wikisource import stream_passages
        return stream_passages
    if name == "miras":
        from pipeline.fetch_miras import stream_passages
        return stream_passages
    raise ValueError(f"unknown source: {name!r} (known: wiki, ganjoor, wikisource, miras)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="passage source: wiki | ganjoor | wikisource | miras")
    ap.add_argument("--layer", help="corpus layer label override (default: source-defined)")
    ap.add_argument("--limit", type=int, default=None, help="cap number of passages")
    ap.add_argument("--create-only", action="store_true", help="only create the index, do not ingest")
    ap.add_argument("--recreate", action="store_true", help="drop and recreate the index")
    ap.add_argument(
        "--annotate",
        action="store_true",
        help="store token lemma/POS metadata and compound candidates in the index",
    )
    ap.add_argument(
        "--annotator-provider",
        default="lexicon",
        choices=["lexicon", "hazm"],
        help="annotation provider; hazm falls back to lexicon if local assets are unavailable",
    )
    ap.add_argument(
        "--pos-model",
        default=os.environ.get("HAZM_POS_MODEL"),
        help="optional Hazm POS tagger model path; can also be set with $HAZM_POS_MODEL",
    )
    ap.add_argument(
        "--morfessor-model",
        metavar="PATH",
        default=None,
        help=(
            "Path to a pre-trained Morfessor model file "
            "(see pipeline/build_morfessor.py).  When provided, affix extraction "
            "uses morpheme-boundary segmentation instead of raw substrings, "
            "eliminating string-matching noise in the corpus validation results."
        ),
    )
    args = ap.parse_args()

    # ── Load Morfessor segmenter (optional) ──────────────────────────────────
    if args.morfessor_model:
        from pipeline.morfessor_segmenter import PersianMorfessorSegmenter
        seg = PersianMorfessorSegmenter.load(args.morfessor_model)
        if seg is not None:
            set_segmenter(seg)
            print("[index] Morfessor segmenter active — indexing morpheme boundaries only")
        else:
            print("[index] WARNING: Morfessor model could not be loaded — falling back to substring mode")
    else:
        print("[index] No Morfessor model specified — using substring mode (run build_morfessor.py first)")

    es = get_es()
    ensure_index(es, recreate=args.recreate)
    if args.create_only:
        return 0

    if not args.source:
        ap.error("--source is required unless --create-only is set")

    stream = _load_source(args.source)
    kwargs = {}
    if args.limit is not None:
        kwargs["limit"] = args.limit
    if args.layer:
        kwargs["layer"] = args.layer

    annotator = None
    if args.annotate:
        from pipeline.annotate import CorpusAnnotator
        annotator = CorpusAnnotator(provider=args.annotator_provider, pos_model_path=args.pos_model)
        print(f"[index] annotation active — {annotator.capabilities}")

    n = index_passages(es, stream(**kwargs), annotator=annotator, extract_compounds=args.annotate)
    print(f"[index] indexed {n:,} passages from source={args.source!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
