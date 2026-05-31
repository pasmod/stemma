"""Enrich an existing passages index with token/POS and compound candidates.

This is the migration path for an already-built Elasticsearch index:

    python -m pipeline.enrich_index --limit 1000

For a clean rebuild, prefer:

    python -m pipeline.build_index --source ganjoor --recreate --annotate
"""

from __future__ import annotations

import argparse
import os
from itertools import islice

from elasticsearch import Elasticsearch
from elasticsearch.helpers import scan, bulk

from pipeline.annotate import CorpusAnnotator, extract_compound_candidates, load_noun_lexicon


INDEX_NAME = os.environ.get("ES_INDEX", "passages")


def get_es() -> Elasticsearch:
    return Elasticsearch(os.environ.get("ES_URL", "http://localhost:9200"), request_timeout=30)


def ensure_enriched_mapping(es: Elasticsearch) -> None:
    """Add annotation fields to an existing index when they are not present."""
    mapping = es.indices.get_mapping(index=INDEX_NAME)
    props = mapping[INDEX_NAME]["mappings"].get("properties", {})
    updates = {"properties": {}}
    if "tokens" not in props:
        updates["properties"]["tokens"] = {
            "type": "nested",
            "properties": {
                "surface": {"type": "keyword"},
                "lemma": {"type": "keyword"},
                "pos": {"type": "keyword"},
                "confidence": {"type": "keyword"},
                "provider": {"type": "keyword"},
            },
        }
    if "compound_candidates" not in props:
        updates["properties"]["compound_candidates"] = {
            "type": "nested",
            "properties": {
                "surface": {"type": "keyword"},
                "left": {"type": "keyword"},
                "right": {"type": "keyword"},
                "left_lemma": {"type": "keyword"},
                "right_lemma": {"type": "keyword"},
                "left_pos": {"type": "keyword"},
                "right_pos": {"type": "keyword"},
                "rule_id": {"type": "keyword"},
                "rule_label": {"type": "keyword"},
                "construction": {"type": "keyword"},
                "confidence": {"type": "keyword"},
            },
        }
    else:
        cc_props = props["compound_candidates"].get("properties", {})
        if "construction" not in cc_props:
            updates["properties"]["compound_candidates"] = {
                "type": "nested",
                "properties": {"construction": {"type": "keyword"}},
            }
    if updates["properties"]:
        es.indices.put_mapping(index=INDEX_NAME, **updates)
        print(f"[enrich] added mapping fields: {', '.join(updates['properties'])}")


def _scan_query(word: str | None = None, word_prefix: str | None = None, word_suffix: str | None = None) -> dict:
    if word:
        return {"query": {"term": {"words": word}}, "_source": ["words"]}
    if word_prefix:
        return {"query": {"wildcard": {"words": f"{word_prefix}*"}}, "_source": ["words"]}
    if word_suffix:
        return {"query": {"wildcard": {"words": f"*{word_suffix}"}}, "_source": ["words"]}
    return {"query": {"match_all": {}}, "_source": ["words"]}


def _actions(
    es: Elasticsearch,
    provider: str,
    pos_model_path: str | None = None,
    limit: int | None = None,
    word: str | None = None,
    word_prefix: str | None = None,
    word_suffix: str | None = None,
):
    annotator = CorpusAnnotator(provider=provider, pos_model_path=pos_model_path)
    print(f"[enrich] annotation active — {annotator.capabilities}")
    nouns = load_noun_lexicon()
    docs = scan(
        es,
        index=INDEX_NAME,
        query=_scan_query(word=word, word_prefix=word_prefix, word_suffix=word_suffix),
        size=500,
        preserve_order=False,
    )
    if limit is not None:
        docs = islice(docs, limit)

    for doc in docs:
        words = doc.get("_source", {}).get("words") or []
        yield {
            "_op_type": "update",
            "_index": INDEX_NAME,
            "_id": doc["_id"],
            "doc": {
                "tokens": annotator.annotate_words(words),
                "compound_candidates": extract_compound_candidates(words, nouns),
            },
        }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="lexicon", choices=["lexicon", "hazm"])
    ap.add_argument(
        "--pos-model",
        default=os.environ.get("HAZM_POS_MODEL"),
        help="optional Hazm POS tagger model path; can also be set with $HAZM_POS_MODEL",
    )
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--word", default=None, help="only enrich passages containing this exact word")
    ap.add_argument("--word-prefix", default=None, help="only enrich passages containing a word with this prefix")
    ap.add_argument("--word-suffix", default=None, help="only enrich passages containing a word with this suffix")
    args = ap.parse_args()

    es = get_es()
    ensure_enriched_mapping(es)
    success, errors = bulk(
        es,
        _actions(
            es,
            args.provider,
            pos_model_path=args.pos_model,
            limit=args.limit,
            word=args.word,
            word_prefix=args.word_prefix,
            word_suffix=args.word_suffix,
        ),
        chunk_size=300,
        raise_on_error=False,
        request_timeout=60,
    )
    if errors:
        print(f"[enrich] {len(errors)} errors; first: {errors[0]}")
    print(f"[enrich] updated {success:,} passages in index {INDEX_NAME!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
