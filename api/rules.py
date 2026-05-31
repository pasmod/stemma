"""
Rules CRUD + corpus-based auto-validation.

  GET    /api/rules               list rules
  POST   /api/rules                insert rule, auto-validate
  GET    /api/rules/{rule_id}     single rule
  POST   /api/rules/validate-all   re-run corpus validation for every rule

Auto-validation: every insert immediately queries Elasticsearch on the rule's
morpheme (suffixes/prefixes keyword field), populates corpus_count + century
range, stamps validated_at.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.db import get_es, get_pg
from api.stems import _derived_words


INDEX_NAME = os.environ.get("ES_INDEX", "passages")

router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────

class RuleIn(BaseModel):
    rule_id: str = Field(..., min_length=1, max_length=128)
    pattern: str
    morpheme: str = Field(..., min_length=1)
    morpheme_type: str = Field(..., pattern="^(suffix|prefix|infix)$")
    meaning: str
    confidence: str = Field(..., pattern="^(confirmed|needs_evidence|hypothesis)$")
    active_layers: Optional[list[str]] = None
    examples: Optional[list[Any]] = None
    source_ref: Optional[str] = None
    created_by: Optional[str] = "Kazem"


class RuleOut(BaseModel):
    id: int
    rule_id: str
    pattern: str
    morpheme: str
    morpheme_type: str
    meaning: str
    confidence: str
    active_layers: Optional[list[str]]
    examples: Optional[list[Any]]
    corpus_count: int
    century_min: Optional[int]
    century_max: Optional[int]
    source_ref: Optional[str]
    created_by: Optional[str]
    validated_at: Optional[datetime]


# ── Validation against ES ─────────────────────────────────────────────────────

def _es_field_for(morpheme_type: str) -> Optional[str]:
    return {"suffix": "suffixes", "prefix": "prefixes"}.get(morpheme_type)


def _validate_against_corpus(
    morpheme: str,
    morpheme_type: str,
    stem_type: str | None = None,
) -> dict:
    """
    Return {corpus_count, century_min, century_max} for a morpheme.

    When stem_type is "present" or "past", the query targets only passages
    that actually contain a known derived word form (stem+morpheme or
    prefix+stem), eliminating spurious matches like ما, تا, را for suffix ا.
    """
    es = get_es()

    # ── Build ES query ────────────────────────────────────────────────────
    derived = _derived_words(morpheme, morpheme_type, stem_type or "")
    if derived:
        es_query = {"terms": {"words": derived}}
    else:
        field = _es_field_for(morpheme_type)
        if not field:
            return {"corpus_count": 0, "century_min": None, "century_max": None}
        es_query = {"term": {field: morpheme}}

    body = {
        "query": es_query,
        "aggs": {
            "min_c": {"min": {"field": "century"}},
            "max_c": {"max": {"field": "century"}},
        },
        "size": 0,
        "track_total_hits": True,
    }
    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception:
        return {"corpus_count": 0, "century_min": None, "century_max": None}
    total = resp["hits"]["total"]["value"]
    aggs  = resp.get("aggregations", {})
    return {
        "corpus_count": total,
        "century_min":  int(aggs["min_c"]["value"]) if aggs.get("min_c", {}).get("value") is not None else None,
        "century_max":  int(aggs["max_c"]["value"]) if aggs.get("max_c", {}).get("value") is not None else None,
    }




# ── DB helpers ────────────────────────────────────────────────────────────────

def _row_to_dict(row) -> dict:
    return dict(row._mapping)


SELECT_COLS = (
    "id, rule_id, pattern, latin_pattern, morpheme, morpheme_type, meaning, "
    "latin_meaning, confidence, "
    "active_layers, examples, corpus_count, century_min, century_max, "
    "source_ref, created_by, validated_at, category"
)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/api/rules")
def list_rules(
    morpheme: Optional[str] = None,
    morpheme_type: Optional[str] = None,
    confidence: Optional[str] = None,
    pg: Session = Depends(get_pg),
):
    where, params = [], {}
    if morpheme:
        where.append("morpheme = :m")
        params["m"] = morpheme
    if morpheme_type:
        where.append("morpheme_type = :mt")
        params["mt"] = morpheme_type
    if confidence:
        where.append("confidence = :c")
        params["c"] = confidence
    sql = f"SELECT {SELECT_COLS} FROM rules"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY category, rule_id"
    rows = pg.execute(text(sql), params).fetchall()
    return {"total": len(rows), "rules": [_row_to_dict(r) for r in rows]}


@router.get("/api/rules/{rule_id}")
def get_rule(rule_id: str, pg: Session = Depends(get_pg)):
    row = pg.execute(
        text(f"SELECT {SELECT_COLS} FROM rules WHERE rule_id = :rid"),
        {"rid": rule_id},
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail=f"rule_id={rule_id} not found")
    return _row_to_dict(row)


@router.post("/api/rules")
def create_rule(rule: RuleIn, pg: Session = Depends(get_pg)):
    stats = _validate_against_corpus(rule.morpheme, rule.morpheme_type)
    insert_sql = text("""
        INSERT INTO rules (
            rule_id, pattern, morpheme, morpheme_type, meaning, confidence,
            active_layers, examples,
            corpus_count, century_min, century_max,
            source_ref, created_by, validated_at
        ) VALUES (
            :rule_id, :pattern, :morpheme, :morpheme_type, :meaning, :confidence,
            :active_layers, CAST(:examples AS jsonb),
            :corpus_count, :century_min, :century_max,
            :source_ref, :created_by, NOW()
        )
        RETURNING id
    """)
    import json as _json
    try:
        result = pg.execute(insert_sql, {
            "rule_id": rule.rule_id,
            "pattern": rule.pattern,
            "morpheme": rule.morpheme,
            "morpheme_type": rule.morpheme_type,
            "meaning": rule.meaning,
            "confidence": rule.confidence,
            "active_layers": rule.active_layers,
            "examples": _json.dumps(rule.examples) if rule.examples is not None else None,
            "corpus_count": stats["corpus_count"],
            "century_min": stats["century_min"],
            "century_max": stats["century_max"],
            "source_ref": rule.source_ref,
            "created_by": rule.created_by or "Kazem",
        })
        new_id = result.scalar_one()
        pg.commit()
    except Exception as e:
        pg.rollback()
        raise HTTPException(status_code=400, detail=f"insert failed: {e}")

    return {"id": new_id, "rule_id": rule.rule_id, **stats,
            "validated_at": datetime.utcnow().isoformat()}


def _stem_type_from_row(row) -> str | None:
    """Extract stem type from a rule's examples JSONB.

    Supports two storage formats:
      - {"_meta": {"stem": "past"}, ...}  (word-formation rules)
      - {"stem": "past", ...}             (Kazem stem rules)
    """
    ex = row.examples
    if isinstance(ex, dict):
        return ex.get("_meta", {}).get("stem") or ex.get("stem")
    return None


@router.post("/api/rules/validate-all")
def validate_all_rules(pg: Session = Depends(get_pg)):
    """
    Re-validate every rule in the table against the current ES index.
    Useful after ingesting more corpus, or after seeding fresh rules whose
    corpus_count starts at 0. Returns summary stats.
    """
    rows = pg.execute(
        text("SELECT id, rule_id, morpheme, morpheme_type, examples FROM rules")
    ).fetchall()
    updated = 0
    skipped = 0
    for row in rows:
        stem_type = _stem_type_from_row(row)
        stats = _validate_against_corpus(row.morpheme, row.morpheme_type, stem_type)
        if stats["corpus_count"] == 0 and row.morpheme_type == "infix":
            skipped += 1
            continue
        pg.execute(text("""
            UPDATE rules
               SET corpus_count = :cc,
                   century_min  = :cmin,
                   century_max  = :cmax,
                   validated_at = NOW()
             WHERE id = :id
        """), {"cc": stats["corpus_count"], "cmin": stats["century_min"],
               "cmax": stats["century_max"], "id": row.id})
        updated += 1
    pg.commit()
    return {"updated": updated, "skipped": skipped, "total": len(rows)}


