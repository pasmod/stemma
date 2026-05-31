"""
Verb index derived from Elasticsearch corpus + Kazem's stem rules.

Replaces the legacy verbs.json lookup with a runtime index built by:
  1. Querying ES for all unique tokens tagged tokens.pos == "INF".
  2. Applying api.stem_derive.derive_stems() (Kazem's 9 rules + ~46
     manually-verified exceptions) to each candidate.
  3. Caching the resulting record set in memory.

The index exposes the same shapes the legacy code expected:
  - load_stems()         → {"present": {…}, "past": {…}, "infinitive": {…}}
  - load_verb_index()    → (by_present_stem, by_past_stem)
  - get_verb(infinitive) → record dict or None

A "verb record" here is the strict triple Kazem can express:
  {"infinitive": str, "presentStem": str|None, "pastStem": str}

Records with stem2=None (Kazem flagged "?") still appear so callers can
report the gap honestly rather than silently dropping the verb.
"""

from __future__ import annotations

import os
import threading
from functools import lru_cache
from typing import Optional


_INDEX_NAME = os.environ.get("ES_INDEX", "passages")
_BUILD_LOCK = threading.Lock()
_CACHE: dict = {}


def _fetch_infinitive_surfaces(limit: int = 5000) -> list[str]:
    """Return every distinct surface tagged tokens.pos == 'INF' in the corpus."""
    from api.db import get_es

    es = get_es()
    body = {
        "size": 0,
        "query": {
            "nested": {
                "path": "tokens",
                "query": {"term": {"tokens.pos": "INF"}},
            }
        },
        "aggs": {
            "infs": {
                "nested": {"path": "tokens"},
                "aggs": {
                    "only_inf": {
                        "filter": {"term": {"tokens.pos": "INF"}},
                        "aggs": {
                            "top": {
                                "terms": {
                                    "field": "tokens.surface",
                                    "size": limit,
                                }
                            }
                        },
                    }
                },
            }
        },
    }
    resp = es.search(index=_INDEX_NAME, **body)
    return [
        b["key"]
        for b in resp["aggregations"]["infs"]["only_inf"]["top"]["buckets"]
        if b["key"]
    ]


def _build_records() -> list[dict]:
    """Build verb records from ES infinitives + Kazem's derivation engine."""
    from api.stem_derive import derive_stems, _EXCEPTIONS

    try:
        surfaces = set(_fetch_infinitive_surfaces())
    except Exception:
        surfaces = set()

    # Union the corpus-observed infinitives with Kazem's exception table so
    # irregular compounds (برخاستن, …) are present even if absent from corpus.
    surfaces |= set(_EXCEPTIONS.keys())

    records: list[dict] = []
    for inf in sorted(surfaces):
        try:
            d = derive_stems(inf)
        except ValueError:
            continue
        if d["rule"] == "unknown":
            continue
        records.append({
            "infinitive":  inf,
            "presentStem": d["stem2"],
            "pastStem":    d["stem1"],
            "rule":        d["rule"],
        })
    return records


def _ensure_built() -> None:
    if _CACHE:
        return
    with _BUILD_LOCK:
        if _CACHE:
            return
        records = _build_records()
        present: set[str] = set()
        past: set[str] = set()
        infinitive: set[str] = set()
        by_present: dict[str, dict] = {}
        by_past: dict[str, dict] = {}
        by_infinitive: dict[str, dict] = {}
        for r in records:
            infinitive.add(r["infinitive"])
            by_infinitive[r["infinitive"]] = r
            if r["presentStem"]:
                present.add(r["presentStem"])
                by_present.setdefault(r["presentStem"], r)
            if r["pastStem"]:
                past.add(r["pastStem"])
                by_past.setdefault(r["pastStem"], r)
        _CACHE.update({
            "records":       records,
            "present":       present,
            "past":          past,
            "infinitive":    infinitive,
            "by_present":    by_present,
            "by_past":       by_past,
            "by_infinitive": by_infinitive,
        })


def load_stems() -> dict[str, set[str]]:
    _ensure_built()
    return {
        "present":    _CACHE.get("present", set()),
        "past":       _CACHE.get("past", set()),
        "infinitive": _CACHE.get("infinitive", set()),
    }


def load_verb_index() -> tuple[dict, dict]:
    _ensure_built()
    return _CACHE.get("by_present", {}), _CACHE.get("by_past", {})


def get_verb(infinitive: str) -> Optional[dict]:
    _ensure_built()
    return _CACHE.get("by_infinitive", {}).get(infinitive)


def all_records() -> list[dict]:
    _ensure_built()
    return list(_CACHE.get("records", []))


def reset_cache() -> None:
    """For tests / after a reindex — drop the cached index."""
    _CACHE.clear()
