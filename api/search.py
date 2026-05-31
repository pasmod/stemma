"""
KWIC search endpoints over the Elasticsearch passage index.

  GET /api/search/suffix/{suffix}                  KWIC hits for a suffix
  GET /api/search/suffix/{suffix}/stats            counts only (fast)
  GET /api/search/prefix/{prefix}                  KWIC hits for a prefix
  GET /api/search/prefix/{prefix}/stats            counts only
  GET /api/word/{word}/attestations                exact word matches
"""

from __future__ import annotations

import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.db import get_es, get_pg
from api.stems import _derived_words, _word_breakdown


INDEX_NAME = os.environ.get("ES_INDEX", "passages")

_INF_SUFFIXES = ("یدن", "دن", "تن")

router = APIRouter()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _layer_filter(layer: Optional[str]) -> list:
    if not layer:
        return []
    return [{"term": {"corpus_layer": layer}}]


def _century_filter(century_min: Optional[int], century_max: Optional[int]) -> list:
    if century_min is None and century_max is None:
        return []
    rng = {}
    if century_min is not None:
        rng["gte"] = century_min
    if century_max is not None:
        rng["lte"] = century_max
    return [{"range": {"century": rng}}]


def _poet_filter(poet: Optional[str]) -> list:
    return [{"term": {"poet": poet}}] if poet else []


def _aggs() -> dict:
    return {
        "by_layer": {"terms": {"field": "corpus_layer", "size": 20}},
        "by_century": {"terms": {"field": "century", "size": 30, "missing": -1}},
    }


def _resolve_match(words: list[str], affix: str, kind: str) -> str:
    """Server-side: pick the word that produced the hit for KWIC display."""
    if not words:
        return ""
    if kind == "suffix":
        for w in words:
            if w.endswith(affix):
                return w
    elif kind == "prefix":
        for w in words:
            if w.startswith(affix):
                return w
    elif kind == "exact":
        # Word endpoint: the affix is itself the queried word.
        return affix if affix in words else (words[0] if words else "")
    return words[0]


def _hit_to_kwic(
    hit: dict,
    affix: str,
    kind: str,
    valid_set: set[str] | None = None,
    stem_type: Optional[str] = None,
    rule_info: Optional[dict] = None,
) -> dict:
    src = hit["_source"]
    words = src.get("words", [])
    if valid_set:
        match_word = next((w for w in words if w in valid_set), "")
    elif stem_type == "infinitive":
        match_word = next(
            (w for w in words if any(len(w) > len(s) + 1 and w.endswith(s) for s in _INF_SUFFIXES)),
            "",
        )
    else:
        match_word = _resolve_match(words, affix, kind) if affix else ""
    morpheme = affix if kind in ("suffix", "prefix") else None
    result = {
        "passage_id":    src.get("passage_id") or hit["_id"],
        "match_word":    match_word,
        "match_morpheme": morpheme,
        "breakdown":     _word_breakdown(match_word, affix, kind, stem_type) if morpheme and match_word else None,
        "context_before": src.get("context_before", ""),
        "passage":       src.get("text", ""),
        "context_after": src.get("context_after", ""),
        "poet":          src.get("poet"),
        "book":          src.get("book"),
        "century":       src.get("century"),
        "corpus_layer":  src.get("corpus_layer"),
        "url":           src.get("url"),
    }
    if rule_info:
        result["rule_id"]      = rule_info.get("rule_id")
        result["rule_meaning"] = rule_info.get("rule_meaning")
    return result


def _format_aggs(aggs: dict) -> dict:
    out = {"layers": {}, "centuries": {}}
    for b in aggs.get("by_layer", {}).get("buckets", []):
        out["layers"][b["key"]] = b["doc_count"]
    for b in aggs.get("by_century", {}).get("buckets", []):
        key = b["key"]
        out["centuries"][str(key) if key != -1 else "unknown"] = b["doc_count"]
    return out


def _lookup_rule_info(affix: str, kind: str) -> Optional[dict]:
    """Look up stem_type, rule_id and meaning for a morpheme from the rules table."""
    try:
        pg = next(get_pg())
        row = pg.execute(
            text("""
                SELECT rule_id, meaning,
                       COALESCE(examples->'_meta'->>'stem', examples->>'stem') AS stem_type
                  FROM rules
                 WHERE morpheme_type = :mt AND morpheme = :m
                 LIMIT 1
            """),
            {"mt": kind, "m": affix},
        ).fetchone()
        if row:
            return {
                "stem_type":    row.stem_type if row.stem_type in ("present", "past", "infinitive") else None,

                "rule_id":      row.rule_id,
                "rule_meaning": row.meaning,
            }
    except Exception:
        pass
    return None


def _run_unique_search(
    affix: str,
    field: str,
    kind: str,
    layer: Optional[str],
    century_min: Optional[int],
    century_max: Optional[int],
    poet: Optional[str],
    stem_type: Optional[str] = None,
    limit: int = 500,
) -> dict:
    """
    Return one example passage per unique match-word for an affix rule.
    Uses an ES terms aggregation instead of paginated hits so each distinct
    word form (e.g. گرفتن, نوشتن, رفتن) appears exactly once.
    """
    es = get_es()

    rule_info: Optional[dict] = None
    if kind in ("suffix", "prefix"):
        ri = _lookup_rule_info(affix, kind)
        if ri:
            if stem_type is None:
                stem_type = ri["stem_type"]
            elif stem_type == "none":  # caller explicitly wants generic mode
                stem_type = None
            rule_info = {"rule_id": ri["rule_id"], "rule_meaning": ri["rule_meaning"]}

    derived = _derived_words(affix, kind, stem_type or "")
    valid_set: set[str] | None = None
    if derived:
        valid_set = set(derived)
        base_filter: list = [{"terms": {"words": derived}}]
        terms_include: str | list = derived  # restrict agg to known word forms
    else:
        base_filter = [{"term": {field: affix}}]
        terms_include = (".*" + affix) if kind == "suffix" else (affix + ".*")

    filters = (
        base_filter
        + _layer_filter(layer)
        + _century_filter(century_min, century_max)
        + _poet_filter(poet)
    )

    terms_params: dict = {"field": "words", "size": limit, "include": terms_include}

    body = {
        "query": {"bool": {"filter": filters}},
        "aggs": {
            "unique_words": {
                "terms": terms_params,
                "aggs": {
                    "example": {
                        "top_hits": {
                            "size": 1,
                            "_source": ["text", "context_before", "context_after",
                                        "poet", "book", "century", "corpus_layer",
                                        "url", "passage_id", "words"],
                        }
                    }
                },
            }
        },
        "size": 0,
    }
    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    buckets = resp.get("aggregations", {}).get("unique_words", {}).get("buckets", [])
    results = []
    for bucket in buckets:
        word = bucket["key"]
        hits = bucket["example"]["hits"]["hits"]
        if not hits:
            continue
        hit = hits[0]
        kwic = _hit_to_kwic(hit, affix, kind, valid_set, stem_type=stem_type,
                            rule_info=rule_info)
        kwic["match_word"] = word  # override with the aggregation key (exact word)
        results.append(kwic)

    return {
        "query": {kind: affix, "layer": layer, "century_min": century_min,
                  "century_max": century_max, "poet": poet, "stem_type": stem_type},
        "total": len(results),
        "unique": True,
        "results": results,
    }


def _run_affix_search(
    affix: str,
    field: str,                      # "suffixes" | "prefixes"
    kind: str,                       # "suffix"   | "prefix"
    layer: Optional[str],
    century_min: Optional[int],
    century_max: Optional[int],
    poet: Optional[str],
    page: int,
    page_size: int,
    stats_only: bool = False,
    stem_type: Optional[str] = None, # "present" | "past" | None
) -> dict:
    es = get_es()

    rule_info: Optional[dict] = None
    if kind in ("suffix", "prefix"):
        ri = _lookup_rule_info(affix, kind)
        if ri:
            if stem_type is None:
                stem_type = ri["stem_type"]
            elif stem_type == "none":
                stem_type = None
            rule_info = {"rule_id": ri["rule_id"], "rule_meaning": ri["rule_meaning"]}

    derived = _derived_words(affix, kind, stem_type or "")
    valid_set: set[str] | None = None
    if derived:
        valid_set = set(derived)
        base_filter: list = [{"terms": {"words": derived}}]
    else:
        base_filter = [{"term": {field: affix}}]

    filters = (
        base_filter
        + _layer_filter(layer)
        + _century_filter(century_min, century_max)
        + _poet_filter(poet)
    )
    body = {
        "query": {"bool": {"filter": filters}},
        "aggs": _aggs(),
        "size": 0 if stats_only else page_size,
        "from": 0 if stats_only else (page - 1) * page_size,
        "track_total_hits": True,
    }
    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    total = resp["hits"]["total"]["value"]
    out = {
        "query": {kind: affix, "layer": layer, "century_min": century_min,
                  "century_max": century_max, "poet": poet,
                  "stem_type": stem_type},
        "total": total,
        **_format_aggs(resp.get("aggregations", {})),
    }
    if not stats_only:
        out["page"] = page
        out["page_size"] = page_size
        out["results"] = [
            _hit_to_kwic(h, affix, kind, valid_set, stem_type=stem_type, rule_info=rule_info)
            for h in resp["hits"]["hits"]
        ]
    return out


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/api/search/suffix/{suffix}")
def search_suffix(
    suffix: str,
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    poet: Optional[str] = None,
    stem_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    unique: bool = False,
):
    if unique:
        return _run_unique_search(suffix, "suffixes", "suffix",
                                  layer, century_min, century_max, poet,
                                  stem_type=stem_type)
    return _run_affix_search(suffix, "suffixes", "suffix",
                             layer, century_min, century_max, poet,
                             page, page_size, stem_type=stem_type)


@router.get("/api/search/suffix/{suffix}/stats")
def search_suffix_stats(
    suffix: str,
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    poet: Optional[str] = None,
    stem_type: Optional[str] = None,
):
    return _run_affix_search(suffix, "suffixes", "suffix",
                             layer, century_min, century_max, poet,
                             1, 0, stats_only=True, stem_type=stem_type)


@router.get("/api/search/prefix/{prefix}")
def search_prefix(
    prefix: str,
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    poet: Optional[str] = None,
    stem_type: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    unique: bool = False,
):
    if unique:
        return _run_unique_search(prefix, "prefixes", "prefix",
                                  layer, century_min, century_max, poet,
                                  stem_type=stem_type)
    return _run_affix_search(prefix, "prefixes", "prefix",
                             layer, century_min, century_max, poet,
                             page, page_size, stem_type=stem_type)


@router.get("/api/search/prefix/{prefix}/stats")
def search_prefix_stats(
    prefix: str,
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    poet: Optional[str] = None,
    stem_type: Optional[str] = None,
):
    return _run_affix_search(prefix, "prefixes", "prefix",
                             layer, century_min, century_max, poet,
                             1, 0, stats_only=True, stem_type=stem_type)


@router.get("/api/search/suggest")
def suggest(
    kind: str = Query(..., pattern="^(suffix|prefix|word)$"),
    q: str = "",
    source: str = Query("rules", pattern="^(rules|all)$"),
    layer: Optional[str] = None,
    limit: int = Query(10, ge=1, le=50),
    pg: Session = Depends(get_pg),
):
    """Search-input autocomplete. source=rules returns registered morphemes; source=all adds corpus fallback."""
    suggestions: list[dict] = []

    if kind in ("suffix", "prefix"):
        rule_rows = pg.execute(
            text("""
                SELECT rule_id, morpheme, meaning, confidence, corpus_count,
                       COALESCE(examples->'_meta'->>'stem', examples->>'stem') AS stem_type
                  FROM rules
                 WHERE morpheme_type = :mt AND morpheme LIKE :pat
              ORDER BY corpus_count DESC, morpheme
                 LIMIT :lim
            """),
            {"mt": kind, "pat": f"{q}%" if q else "%", "lim": limit},
        ).fetchall()
        registered_morphemes = set()
        for r in rule_rows:
            registered_morphemes.add(r.morpheme)
            suggestions.append({
                "value":     r.morpheme,
                "count":     r.corpus_count,
                "source":    "rules",
                "rule_id":   r.rule_id,
                "meaning":   r.meaning,
                "confidence": r.confidence,
                "stem_type": r.stem_type,   # "present" | "past" | None
            })
    else:
        registered_morphemes = set()

    if source == "all" and len(suggestions) < limit:
        es = get_es()
        field = {"suffix": "suffixes", "prefix": "prefixes", "word": "words"}[kind]
        body = {
            "query": {"bool": {"filter": _layer_filter(layer)}} if layer else {"match_all": {}},
            "size": 0,
            "aggs": {
                "top": {
                    "terms": {
                        "field": field,
                        "size": limit * 2,  # over-fetch; we'll dedupe
                        **({"include": _regex_escape(q) + ".*"} if q else {}),
                    }
                }
            },
        }
        try:
            resp = es.search(index=INDEX_NAME, **body)
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")
        for b in resp["aggregations"]["top"]["buckets"]:
            if b["key"] in registered_morphemes:
                continue  # already in suggestions as a registered rule
            suggestions.append({
                "value": b["key"],
                "count": b["doc_count"],
                "source": "corpus",
            })
            if len(suggestions) >= limit:
                break

    return {"kind": kind, "q": q, "source": source, "suggestions": suggestions[:limit]}


@router.get("/api/search/infinitives")
def suggest_infinitives(
    q: str = "",
    limit: int = Query(20, ge=1, le=1000),
):
    """Autocomplete over Persian infinitives observed in the passage corpus.

    Backed by the annotated tokens nested field (tokens.pos == "INF").
    The corpus must be indexed with `--annotate` for this endpoint to
    return results.
    """
    es = get_es()
    inner_filter: list = [{"term": {"tokens.pos": "INF"}}]
    if q:
        inner_filter.append({"prefix": {"tokens.surface": q}})

    nested_query = {
        "nested": {
            "path": "tokens",
            "query": {"bool": {"filter": inner_filter}},
        }
    }
    body = {
        "size": 0,
        "query": nested_query,
        "aggs": {
            "infs": {
                "nested": {"path": "tokens"},
                "aggs": {
                    "only_inf": {
                        "filter": {"bool": {"filter": inner_filter}},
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
    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    buckets = (
        resp["aggregations"]["infs"]["only_inf"]["top"]["buckets"]
        if "aggregations" in resp
        else []
    )
    suggestions = [
        {"value": b["key"], "count": b["doc_count"]}
        for b in buckets
        if b["key"]
    ]
    return {"q": q, "suggestions": suggestions}


@router.get("/api/search/authors")
def suggest_authors(
    q: str = "",
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    limit: int = Query(20, ge=1, le=80),
):
    """Autocomplete over poet/author names in the passage index."""
    es = get_es()
    filters = _layer_filter(layer) + _century_filter(century_min, century_max)
    include = f".*{_regex_escape(q)}.*" if q else None
    body = {
        "query": {"bool": {"filter": filters}} if filters else {"match_all": {}},
        "size": 0,
        "aggs": {
            "authors": {
                "terms": {
                    "field": "poet",
                    "size": limit,
                    "missing": "",
                    **({"include": include} if include else {}),
                }
            }
        },
    }
    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    suggestions = [
        {"value": b["key"], "count": b["doc_count"]}
        for b in resp["aggregations"]["authors"]["buckets"]
        if b["key"]
    ]
    return {"q": q, "suggestions": suggestions}


def _regex_escape(s: str) -> str:
    """Escape Lucene regex metacharacters for use inside an `include` pattern."""
    return "".join("\\" + c if c in r".?+*|{}[]()\"\\#@&<>~" else c for c in s)


@router.get("/api/word/{word}/attestations")
def word_attestations(
    word: str,
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    poet: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
):
    es = get_es()
    filters = (
        [{"term": {"words": word}}]
        + _layer_filter(layer)
        + _century_filter(century_min, century_max)
        + _poet_filter(poet)
    )
    body = {
        "query": {"bool": {"filter": filters}},
        "aggs": _aggs(),
        "size": page_size,
        "from": (page - 1) * page_size,
        "track_total_hits": True,
    }
    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    total = resp["hits"]["total"]["value"]
    return {
        "query": {"word": word, "layer": layer, "century_min": century_min,
                  "century_max": century_max, "poet": poet},
        "total": total,
        **_format_aggs(resp.get("aggregations", {})),
        "page": page,
        "page_size": page_size,
        "results": [_hit_to_kwic(h, word, "exact") for h in resp["hits"]["hits"]],
    }


