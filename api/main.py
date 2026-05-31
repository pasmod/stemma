"""
FastAPI Backend — Persian Morphological Derivation Engine (Kazem-only).

Endpoints:
  GET  /api/verbs              → list all verbs (Kazem-derived from ES corpus)
  GET  /api/verbs/{infinitive} → verb metadata
  GET  /api/stems/{infinitive} → derive بن اول / بن دوم via Kazem rules
  GET  /api/morphemes          → morpheme DB summary
  POST /api/segment            → Morfessor segment a word
  GET  /health                 → service health
"""

import sys
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI(
    title="stemma — Persian Morphological Analysis (Kazem rules)",
    description="Verb stem extraction strictly via Kazem's 9 rules + manual exception table.",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Phase 1 routers. Mounted lazily so the legacy API still boots when the
# Postgres/ES drivers aren't installed (dev convenience).
try:
    from api.search import router as _search_router
    app.include_router(_search_router)
except Exception as e:  # pragma: no cover
    print(f"[api] search router not mounted: {type(e).__name__}: {e}")

try:
    from api.rules import router as _rules_router
    app.include_router(_rules_router)
except Exception as e:  # pragma: no cover
    print(f"[api] rules router not mounted: {type(e).__name__}: {e}")

try:
    from api.compounds import router as _compounds_router
    app.include_router(_compounds_router)
except Exception as e:  # pragma: no cover
    print(f"[api] compounds router not mounted: {type(e).__name__}: {e}")

# ── Runtime data ──────────────────────────────────────────────────────────────

DATA = {"morpheme_db": {"morphemes": {}, "affixes": {}, "words": {}},
        "morfessor_model": None}


def _load_morpheme_db():
    """Load Morfessor-built morpheme DB (best-effort)."""
    import json as _json
    path = ROOT / "data" / "processed" / "morpheme_db.json"
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                DATA["morpheme_db"] = _json.load(f)
        except Exception:
            pass


_load_morpheme_db()


def _get_morfessor():
    if DATA["morfessor_model"] is None:
        model_path = ROOT / "data" / "processed" / "morfessor.model"
        try:
            from morfessor_train import load_morfessor
            DATA["morfessor_model"] = load_morfessor(model_path)
        except Exception:
            pass
    return DATA["morfessor_model"]


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    try:
        from api.db import healthcheck as _infra_health
        infra = _infra_health()
    except Exception as e:
        infra = {"error": f"{type(e).__name__}: {e}"}
    try:
        from api.verb_index import all_records
        verbs_loaded = len(all_records())
    except Exception:
        verbs_loaded = 0
    return {
        "status":        "ok",
        "verbs_loaded":  verbs_loaded,
        "morphemes":     len(DATA["morpheme_db"].get("morphemes", {})),
        "infra":         infra,
    }


@app.get("/api/verbs")
def list_verbs():
    """All verbs derived from the corpus + Kazem's rules."""
    from api.verb_index import all_records
    records = all_records()
    return {"verbs": records, "total": len(records)}


@app.get("/api/verbs/{infinitive}")
def get_verb(infinitive: str):
    from api.verb_index import get_verb as _get
    verb = _get(infinitive)
    if not verb:
        raise HTTPException(404, f"Verb not found: {infinitive}")
    return verb


@app.get("/api/stems/{infinitive}")
def get_stems(infinitive: str):
    """
    Derive بن اول and بن دوم strictly from Kazem's 9 rules and his
    manually-verified exception table.  No fallback to verbs.json.

    Returns 422 with an explicit message when Kazem's framework cannot
    handle the input.  This is intentional — the system refuses to guess.
    """
    from api.stem_derive import derive_stems
    try:
        result = derive_stems(infinitive)
    except ValueError as e:
        raise HTTPException(400, str(e))

    if result["rule"] == "unknown":
        raise HTTPException(
            status_code=422,
            detail={
                "infinitive": infinitive,
                "error": "kazem_rules_inapplicable",
                "message": "بر اساس ۹ قاعده و جدول استثناهای کاظم، بن این فعل قابل استخراج نیست.",
            },
        )

    return {
        "infinitive":   infinitive,
        "stem1":        result["stem1"],
        "stem2":        result["stem2"],
        "stem1_latin":  result.get("stem1_latin"),
        "stem2_latin":  result.get("stem2_latin"),
        "rule":         result["rule"],
        "source":       "kazem",
    }


@app.get("/api/corpus/stats")
def corpus_stats():
    """Corpus overview — backs the corpus inspection dashboard.

    Aggregates live numbers from Elasticsearch (passages + tokens.pos:INF),
    the Kazem-derived verb index, and the rules table.
    """
    import os as _os
    out: dict = {
        "sources":      [],
        "passages":     {"total": 0, "by_layer": [], "by_century": []},
        "infinitives":  {"total_tokens": 0, "unique": 0, "top": []},
        "verbs":        {"total": 0, "by_rule": []},
        "rules":        {"total": 0, "by_category": []},
    }

    index_name = _os.environ.get("ES_INDEX", "passages")

    # ── ES: passages + INF tokens ────────────────────────────────────────────
    try:
        from api.db import get_es
        es = get_es()
        resp = es.search(index=index_name, size=0, track_total_hits=True, query={"match_all": {}}, aggs={
            "by_layer":     {"terms": {"field": "corpus_layer", "size": 10}},
            "by_century":   {"terms": {"field": "century", "size": 30, "missing": -1}},
            "unique_poems": {"cardinality": {"field": "poem_id"}},
            "unique_poets": {"cardinality": {"field": "poet"}},
            "unique_books": {"cardinality": {"field": "book"}},
        })
        out["passages"]["total"] = resp["hits"]["total"]["value"]
        out["passages"]["by_layer"] = [
            {"key": b["key"], "count": b["doc_count"]}
            for b in resp["aggregations"]["by_layer"]["buckets"]
        ]
        out["passages"]["by_century"] = sorted(
            [{"key": b["key"], "count": b["doc_count"]}
             for b in resp["aggregations"]["by_century"]["buckets"]
             if b["key"] != -1],
            key=lambda x: x["key"],
        )

        # Source-level breakdown (currently only Ganjoor / classical_poetry).
        layer_keys = {b["key"] for b in resp["aggregations"]["by_layer"]["buckets"]}
        if "classical_poetry" in layer_keys:
            out["sources"].append({
                "id":      "ganjoor",
                "name":    "گنجور",
                "label":   "شعر کلاسیک فارسی",
                "url":     "https://ganjoor.net",
                "verses":  resp["hits"]["total"]["value"],
                "poems":   resp["aggregations"]["unique_poems"]["value"],
                "poets":   resp["aggregations"]["unique_poets"]["value"],
                "books":   resp["aggregations"]["unique_books"]["value"],
            })

        inf_resp = es.search(index=index_name, size=0, track_total_hits=True, query={"match_all": {}}, aggs={
            "infs": {
                "nested": {"path": "tokens"},
                "aggs": {
                    "only_inf": {
                        "filter": {"term": {"tokens.pos": "INF"}},
                        "aggs": {
                            "unique": {"cardinality": {"field": "tokens.surface"}},
                            "top": {"terms": {"field": "tokens.surface", "size": 15}},
                        },
                    }
                },
            }
        })
        inf_agg = inf_resp["aggregations"]["infs"]["only_inf"]
        out["infinitives"]["total_tokens"] = inf_agg["doc_count"]
        out["infinitives"]["unique"] = inf_agg["unique"]["value"]
        out["infinitives"]["top"] = [
            {"value": b["key"], "count": b["doc_count"]}
            for b in inf_agg["top"]["buckets"]
        ]
    except Exception as e:
        out["es_error"] = f"{type(e).__name__}: {e}"

    # ── Verb index (Kazem-derived) ───────────────────────────────────────────
    try:
        from api.verb_index import all_records
        recs = all_records()
        out["verbs"]["total"] = len(recs)
        by_rule: dict = {}
        for r in recs:
            k = r.get("rule") or "?"
            by_rule[k] = by_rule.get(k, 0) + 1
        out["verbs"]["by_rule"] = sorted(
            [{"rule": k, "count": v} for k, v in by_rule.items()],
            key=lambda x: -x["count"],
        )
    except Exception as e:
        out["verb_index_error"] = f"{type(e).__name__}: {e}"

    # ── Rules table ──────────────────────────────────────────────────────────
    try:
        from api.db import get_pg
        from sqlalchemy import text as _sql
        with next(get_pg()) as s:
            rows = s.execute(_sql(
                "SELECT category, COUNT(*) AS n FROM rules GROUP BY category ORDER BY n DESC"
            )).all()
            out["rules"]["by_category"] = [{"category": r[0], "count": r[1]} for r in rows]
            out["rules"]["total"] = sum(r[1] for r in rows)
    except Exception as e:
        out["rules_error"] = f"{type(e).__name__}: {e}"

    return out


@app.get("/api/morphemes")
def morphemes(q: Optional[str] = None):
    """Search or list morphemes from Morfessor DB."""
    db = DATA["morpheme_db"]
    morphemes = db.get("morphemes", {})
    affixes   = db.get("affixes",   {})

    if q:
        morphemes = {k: v for k, v in morphemes.items() if q in k}

    return {
        "morphemes": list(morphemes.items())[:50],
        "affixes":   sorted(affixes.items(), key=lambda x: x[1].get("productivity", 0), reverse=True),
        "total_morphemes": len(db.get("morphemes", {})),
    }


class SegmentRequest(BaseModel):
    word: str

@app.post("/api/segment")
def segment(req: SegmentRequest):
    """Morfessor-segment a Persian word."""
    model = _get_morfessor()
    try:
        from morfessor_train import segment_word
        segs, score = segment_word(req.word, model)
    except Exception:
        segs = [req.word]
        score = 0.0

    # Also find if word is in our DB
    word_info = DATA["morpheme_db"].get("words", {}).get(req.word)
    return {
        "word":      req.word,
        "segments":  segs,
        "score":     round(score, 3),
        "in_db":     word_info is not None,
        "db_info":   word_info,
    }


# ── Serve static frontend ─────────────────────────────────────────────────────

FRONTEND_DIST = ROOT / "frontend" / "dist"

# Serve React build (production)
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

# Data files served for API consumers
app.mount("/data", StaticFiles(directory=str(ROOT / "data")), name="data")

@app.get("/")
def serve_index():
    if not FRONTEND_DIST.exists():
        raise HTTPException(status_code=503, detail="Frontend not built. Run: make build")
    return FileResponse(str(FRONTEND_DIST / "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True,
                app_dir=str(Path(__file__).parent))
