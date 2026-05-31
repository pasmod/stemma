"""Corpus-backed Persian noun compound discovery endpoints."""

from __future__ import annotations

import os
import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from api.db import get_es
from api.search import (
    _aggs,
    _century_filter,
    _format_aggs,
    _layer_filter,
    _poet_filter,
    _regex_escape,
)


INDEX_NAME = os.environ.get("ES_INDEX", "passages")
ROOT = Path(__file__).parent.parent
ZWNJ = "\u200c"

router = APIRouter()

MIN_UNKNOWN_NOUN_LEN = 2
BOUND_CLITICS = {
    "م", "ت", "ش", "مان", "تان", "شان",
    "ی", "یی", "یم", "ید", "ند",
    "ها", "های", "ه", "ست", "است",
    "ان", "تی", "یست", "ه‌ی", "ه‌ای",
}
BOUND_PREFIXES = {"ب", "به", "و", "در", "از", "بر", "ال", "بی", "می", "هر", "اندر", "ام‌ال"}


@lru_cache(maxsize=1)
def _noun_lexicon() -> set[str]:
    path = ROOT / "data" / "compound_nouns.json"
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return {n.strip() for n in data.get("nouns", []) if n.strip()}
    except Exception:
        return set()


@lru_cache(maxsize=1)
def _construction_lexicon() -> dict[str, set[str]]:
    path = ROOT / "data" / "construction_lexicon.json"
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    stems = _verb_stem_lexicon()
    return {
        "NOUN": {x.strip() for x in data.get("nouns", []) if x.strip()} or _noun_lexicon(),
        "ADJ": {x.strip() for x in data.get("adjectives", []) if x.strip()},
        "PREFIX": {x.strip() for x in data.get("prefixes", []) if x.strip()},
        **stems,
    }


def _verb_stem_lexicon() -> dict[str, set[str]]:
    """Verb stems sourced from the runtime ES + Kazem-derived index.

    Not cached here — api.verb_index already memoises the underlying build.
    """
    try:
        from api.verb_index import load_stems
        s = load_stems()
        return {
            "PRESENT_STEM": {v for v in s.get("present", set()) if v},
            "PAST_STEM": {v for v in s.get("past", set()) if v},
        }
    except Exception:
        return {"PRESENT_STEM": set(), "PAST_STEM": set()}


COMPOUND_RULES = [
    {
        "id": "fused",
        "label": "پیوسته",
        "description": "دو جزء بدون فاصله به صورت یک واژه نوشته می‌شوند.",
        "template": "{left}{right}",
    },
    {
        "id": "zwnj",
        "label": "نیم‌فاصله",
        "description": "دو جزء با نیم‌فاصله به صورت ترکیب نوشتاری ساخته می‌شوند.",
        "template": "{left}" + ZWNJ + "{right}",
    },
    {
        "id": "hyphen",
        "label": "خط تیره",
        "description": "صورت املایی با خط تیره برای ترکیب‌های شفاف یا نوپدید.",
        "template": "{left}-{right}",
    },
]

CONSTRUCTIONS = {
    "nn": {"label": "اسم + اسم", "left_pos": "NOUN", "right_pos": "NOUN"},
    "prefix_n": {"label": "پیشوند + اسم", "left_pos": "PREFIX", "right_pos": "NOUN"},
    "prefix_adj": {"label": "پیشوند + صفت", "left_pos": "PREFIX", "right_pos": "ADJ"},
    "adj_n": {"label": "صفت + اسم", "left_pos": "ADJ", "right_pos": "NOUN"},
    "n_adj": {"label": "اسم + صفت", "left_pos": "NOUN", "right_pos": "ADJ"},
    "n_present": {"label": "اسم + بن مضارع", "left_pos": "NOUN", "right_pos": "PRESENT_STEM"},
    "present_n": {"label": "بن مضارع + اسم", "left_pos": "PRESENT_STEM", "right_pos": "NOUN"},
}


class CompoundGenerateRequest(BaseModel):
    left: str
    right: str
    construction: str = "nn"
    rules: Optional[list[str]] = None
    layer: Optional[str] = None
    century_min: Optional[int] = None
    century_max: Optional[int] = None
    poet: Optional[str] = None


def _compound_variants(left: str, right: str) -> list[tuple[str, str]]:
    """Return conservative orthographic variants for two noun bases."""
    variants = [(_apply_compound_rule(r, left, right), r["label"]) for r in COMPOUND_RULES]
    seen: dict[str, str] = {}
    for form, label in variants:
        if form:
            seen.setdefault(form, label)
    return list(seen.items())


def _selected_rules(rule_ids: Optional[list[str]] = None) -> list[dict]:
    if not rule_ids:
        return COMPOUND_RULES
    allowed = set(rule_ids)
    return [rule for rule in COMPOUND_RULES if rule["id"] in allowed]


def _rule_id(construction: str, orthography: str) -> str:
    return f"{construction}-{orthography}"


def _apply_compound_rule(rule: dict, left: str, right: str) -> str:
    return rule["template"].format(left=left, right=right)


def _compound_filters(
    layer: Optional[str],
    century_min: Optional[int],
    century_max: Optional[int],
    poet: Optional[str],
) -> list:
    return _layer_filter(layer) + _century_filter(century_min, century_max) + _poet_filter(poet)


def _form_counts(forms: list[str], filters: list) -> tuple[dict[str, int], dict]:
    if not forms:
        return {}, {}
    body = {
        "query": {"bool": {"filter": [{"terms": {"words": forms}}] + filters}},
        "size": 0,
        "aggs": {
            "forms": {
                "terms": {
                    "field": "words",
                    "include": forms,
                    "size": len(forms),
                }
            },
            **_aggs(),
        },
        "track_total_hits": True,
    }
    resp = get_es().search(index=INDEX_NAME, **body)
    buckets = resp.get("aggregations", {}).get("forms", {}).get("buckets", [])
    return {b["key"]: b["doc_count"] for b in buckets}, resp.get("aggregations", {})


def _unknown_component_ok(part: str) -> bool:
    part = part.strip(ZWNJ + "- ")
    return (
        len(part) >= MIN_UNKNOWN_NOUN_LEN
        and part not in BOUND_CLITICS
        and part not in BOUND_PREFIXES
    )


def _noun_confidence(part: str) -> str:
    part = part.strip(ZWNJ + "- ")
    if part in _noun_lexicon():
        return "confirmed"
    if _unknown_component_ok(part):
        return "needs_review"
    return "reject"


def _pos_confidence(part: str, pos: str) -> str:
    part = part.strip(ZWNJ + "- ")
    if pos == "NOUN":
        return _noun_confidence(part)
    if part in _construction_lexicon().get(pos, set()):
        return "confirmed"
    if pos in {"PRESENT_STEM", "PAST_STEM"}:
        return "reject"
    if len(part) >= MIN_UNKNOWN_NOUN_LEN and part not in BOUND_CLITICS and part not in BOUND_PREFIXES:
        return "needs_review"
    return "reject"


def _anchored_patterns(anchor: str, position: str) -> list[dict]:
    escaped = _regex_escape(anchor)
    if position == "left":
        return [{
            "rule": COMPOUND_RULES[0],
            "position": "left",
            "regex": f"{escaped}.+",
            "label": "جزء داده‌شده + جزء دیگر",
        },
        {
            "rule": COMPOUND_RULES[1],
            "position": "left",
            "regex": f"{escaped}{ZWNJ}.+",
            "label": "جزء داده‌شده + نیم‌فاصله + جزء دیگر",
        },
        {
            "rule": COMPOUND_RULES[2],
            "position": "left",
            "regex": f"{escaped}-.+",
            "label": "جزء داده‌شده + خط تیره + جزء دیگر",
        }]
    return [{
            "rule": COMPOUND_RULES[0],
            "position": "right",
            "regex": f".+{escaped}",
            "label": "جزء دیگر + جزء داده‌شده",
        },
        {
            "rule": COMPOUND_RULES[1],
            "position": "right",
            "regex": f".+{ZWNJ}{escaped}",
            "label": "جزء دیگر + نیم‌فاصله + جزء داده‌شده",
        },
        {
            "rule": COMPOUND_RULES[2],
            "position": "right",
            "regex": f".+-{escaped}",
            "label": "جزء دیگر + خط تیره + جزء داده‌شده",
        }]


def _anchored_match(
    form: str,
    anchor: str,
    position: str,
    construction: str = "nn",
    rule_ids: Optional[set[str]] = None,
) -> Optional[dict]:
    if form == anchor:
        return None
    spec = CONSTRUCTIONS.get(construction, CONSTRUCTIONS["nn"])
    construction_label = spec["label"]
    other_pos = spec["right_pos"] if position == "left" else spec["left_pos"]

    checks = [
        (ZWNJ, COMPOUND_RULES[1], "اسم + اسم، نیم‌فاصله"),
        ("-", COMPOUND_RULES[2], "اسم + اسم، خط تیره"),
    ]
    for sep, rule, label in checks:
        if rule_ids and rule["id"] not in rule_ids:
            continue
        left_prefix = anchor + sep
        right_suffix = sep + anchor
        if position == "left" and form.startswith(left_prefix):
            other = form[len(left_prefix):]
            confidence = _pos_confidence(other, other_pos)
            if confidence != "reject":
                return {"parts": [anchor, other], "rule": rule, "pattern": f"{construction_label}، {rule['label']}", "confidence": confidence}
        if position == "right" and form.endswith(right_suffix):
            other = form[: -len(right_suffix)]
            confidence = _pos_confidence(other, other_pos)
            if confidence != "reject":
                return {"parts": [other, anchor], "rule": rule, "pattern": f"{construction_label}، {rule['label']}", "confidence": confidence}

    if (not rule_ids or "fused" in rule_ids) and position == "left" and form.startswith(anchor):
        other = form[len(anchor):]
        confidence = _pos_confidence(other, other_pos)
        if confidence != "reject":
            return {"parts": [anchor, other], "rule": COMPOUND_RULES[0], "pattern": f"{construction_label}، {COMPOUND_RULES[0]['label']}", "confidence": confidence}
    if (not rule_ids or "fused" in rule_ids) and position == "right" and form.endswith(anchor):
        other = form[: -len(anchor)]
        confidence = _pos_confidence(other, other_pos)
        if confidence != "reject":
            return {"parts": [other, anchor], "rule": COMPOUND_RULES[0], "pattern": f"{construction_label}، {COMPOUND_RULES[0]['label']}", "confidence": confidence}
    return None


def _search_anchor(
    anchor: str,
    position: str,
    filters: list,
    limit: int,
    include_review: bool = False,
    construction: str = "nn",
    rule_ids: Optional[list[str]] = None,
) -> tuple[list[dict], dict]:
    patterns = _anchored_patterns(anchor, position)
    allowed = set(rule_ids or [])
    if allowed:
        patterns = [p for p in patterns if p["rule"]["id"] in allowed]
    if not patterns:
        return [], {}
    include = "(" + "|".join(p["regex"] for p in patterns) + ")"
    body = {
        "query": {"bool": {"filter": filters}} if filters else {"match_all": {}},
        "size": 0,
        "aggs": {
            "forms": {
                "terms": {
                    "field": "words",
                    "include": include,
                    "size": limit * 8,
                }
            },
            **_aggs(),
        },
        "track_total_hits": False,
    }
    resp = get_es().search(index=INDEX_NAME, **body)
    items = []
    for bucket in resp.get("aggregations", {}).get("forms", {}).get("buckets", []):
        match = _anchored_match(bucket["key"], anchor, position, construction=construction, rule_ids=allowed or None)
        if not match:
            continue
        if match["confidence"] != "confirmed" and not include_review:
            continue
        rule = match["rule"]
        items.append({
            "form": bucket["key"],
            "parts": match["parts"],
            "pattern": match["pattern"],
            "description": rule["description"],
            "attested": True,
            "count": bucket["doc_count"],
            "source": "rule_corpus",
            "confidence": match["confidence"],
            "rule": {
                "id": _rule_id(construction, rule["id"]),
                "label": match["pattern"],
                "description": rule["description"],
            },
        })
    items.sort(key=lambda item: (item["confidence"] != "confirmed", -item["count"], item["form"]))
    return items[:limit], resp.get("aggregations", {})


def _bucket_key(bucket: dict, name: str) -> str:
    buckets = bucket.get(name, {}).get("buckets", [])
    return buckets[0]["key"] if buckets else ""


def _structured_candidate_items(nested_aggs: dict, limit: int) -> list[dict]:
    buckets = (
        nested_aggs.get("candidates", {})
        .get("filtered", {})
        .get("by_surface", {})
        .get("buckets", [])
    )
    items = []
    for b in buckets[:limit]:
        rule_id = _bucket_key(b, "rule_id")
        construction_id = rule_id.rsplit("-", 1)[0] if "-" in rule_id else "nn"
        orthography = rule_id.rsplit("-", 1)[-1] if "-" in rule_id else rule_id
        rule = next((r for r in COMPOUND_RULES if r["id"] == orthography), None)
        construction_label = CONSTRUCTIONS.get(construction_id, CONSTRUCTIONS["nn"])["label"]
        rule_label = f"{construction_label}، {(rule or {}).get('label', '')}"
        items.append({
            "form": b["key"],
            "parts": [_bucket_key(b, "left"), _bucket_key(b, "right")],
            "pattern": rule_label,
            "description": (rule or {}).get("description", ""),
            "attested": True,
            "count": b["doc_count"],
            "source": "rule_corpus",
            "confidence": "confirmed" if _bucket_key(b, "confidence") == "pos_validated" else "needs_review",
            "rule": {
                "id": rule_id,
                "label": rule_label,
                "description": (rule or {}).get("description", ""),
            },
        })
    return items


def _search_structured_candidates(
    nested_filters: list,
    passage_filters: list,
    limit: int,
) -> tuple[list[dict], dict]:
    body = {
        "query": {
            "bool": {
                "filter": passage_filters + [{
                    "nested": {
                        "path": "compound_candidates",
                        "query": {"bool": {"filter": nested_filters}},
                    }
                }]
            }
        },
        "size": 0,
        "aggs": {
            "candidates": {
                "nested": {"path": "compound_candidates"},
                "aggs": {
                    "filtered": {
                        "filter": {"bool": {"filter": nested_filters}},
                        "aggs": {
                            "by_surface": {
                                "terms": {
                                    "field": "compound_candidates.surface",
                                    "size": limit,
                                    "order": {"_count": "desc"},
                                },
                                "aggs": {
                                    "left": {"terms": {"field": "compound_candidates.left", "size": 1}},
                                    "right": {"terms": {"field": "compound_candidates.right", "size": 1}},
                                    "rule_id": {"terms": {"field": "compound_candidates.rule_id", "size": 1}},
                                    "rule_label": {"terms": {"field": "compound_candidates.rule_label", "size": 1}},
                                    "confidence": {"terms": {"field": "compound_candidates.confidence", "size": 1}},
                                },
                            }
                        },
                    }
                },
            },
            **_aggs(),
        },
        "track_total_hits": False,
    }
    resp = get_es().search(index=INDEX_NAME, **body)
    items = _structured_candidate_items(resp.get("aggregations", {}), limit)
    if items:
        counts, count_aggs = _form_counts([item["form"] for item in items], passage_filters)
        for item in items:
            item["count"] = counts.get(item["form"], item["count"])
        return items, count_aggs
    return items, resp.get("aggregations", {})


def _try_structured_anchor(
    anchor: str,
    position: str,
    passage_filters: list,
    include_review: bool,
    limit: int,
    construction: str = "nn",
    rule_ids: Optional[list[str]] = None,
) -> Optional[tuple[list[dict], dict]]:
    spec = CONSTRUCTIONS.get(construction, CONSTRUCTIONS["nn"])
    nested_filters = [
        {"term": {f"compound_candidates.{position}": anchor}},
        {"term": {f"compound_candidates.{position}_pos": spec[f"{position}_pos"]}},
        {"term": {"compound_candidates.construction": construction}},
        {"term": {"compound_candidates.confidence": "pos_validated"}},
    ]
    if include_review:
        nested_filters.pop()
    if rule_ids:
        nested_filters.append({"terms": {"compound_candidates.rule_id": [_rule_id(construction, r) for r in rule_ids]}})
    try:
        items, aggs = _search_structured_candidates(nested_filters, passage_filters, limit)
    except Exception:
        return None
    return (items, aggs) if items else None


def _try_structured_pair(
    left: str,
    right: str,
    passage_filters: list,
    limit: int,
    construction: str = "nn",
    rule_ids: Optional[list[str]] = None,
) -> Optional[tuple[list[dict], dict]]:
    spec = CONSTRUCTIONS.get(construction, CONSTRUCTIONS["nn"])
    nested_filters = [
        {"term": {"compound_candidates.left": left}},
        {"term": {"compound_candidates.right": right}},
        {"term": {"compound_candidates.left_pos": spec["left_pos"]}},
        {"term": {"compound_candidates.right_pos": spec["right_pos"]}},
        {"term": {"compound_candidates.construction": construction}},
        {"term": {"compound_candidates.confidence": "pos_validated"}},
    ]
    if rule_ids:
        nested_filters.append({"terms": {"compound_candidates.rule_id": [_rule_id(construction, r) for r in rule_ids]}})
    try:
        items, aggs = _search_structured_candidates(nested_filters, passage_filters, limit)
    except Exception:
        return None
    return (items, aggs) if items else None


def _segment_containing(form: str, noun: str) -> list[str]:
    if not noun or noun not in form:
        return [form]
    before, after = form.split(noun, 1)
    parts = []
    if before:
        parts.append(before)
    parts.append(noun)
    if after:
        parts.append(after)
    return parts


def _pattern_for(parts: list[str], noun: str) -> str:
    if len(parts) < 2:
        return "اسم مرکب"
    if parts[0] == noun:
        return "اسم + اسم"
    if parts[-1] == noun:
        return "اسم + اسم، هسته پایانی"
    return "اسم + اسم، میان‌وند/جزء میانی"


@router.get("/api/compounds/search")
def search_compounds(
    noun: str = Query(..., min_length=1),
    right: Optional[str] = None,
    position: str = Query("left", pattern="^(left|right)$"),
    construction: str = Query("nn", pattern="^(nn|prefix_n|prefix_adj|adj_n|n_adj|n_present|present_n)$"),
    layer: Optional[str] = None,
    century_min: Optional[int] = None,
    century_max: Optional[int] = None,
    poet: Optional[str] = None,
    include_review: bool = False,
    rules: Optional[str] = None,
    limit: int = Query(24, ge=1, le=80),
):
    """
    Find corpus-attested construction-like words.

    With one filled slot, applies the selected construction and orthography rules
    against the indexed corpus annotations. With both slots filled, checks the
    conservative exact variants and reports corpus evidence for each form.
    """
    noun = noun.strip()
    right = (right or "").strip()
    if not noun:
        raise HTTPException(status_code=422, detail="noun is required")

    es = get_es()
    filters = _compound_filters(layer, century_min, century_max, poet)
    rule_ids = [r for r in (rules or "").split(",") if r]

    if not right:
        structured = _try_structured_anchor(noun, position, filters, include_review, limit, construction=construction, rule_ids=rule_ids)
        if structured:
            items, aggs = structured
            return {
                "query": {
                    "anchor": noun,
                    "right": None,
                    "position": position,
                    "construction": construction,
                    "layer": layer,
                    "century_min": century_min,
                    "century_max": century_max,
                    "poet": poet,
                    "include_review": include_review,
                    "rules": rule_ids,
                    "mode": "structured_compound_candidates",
                },
                "total": len(items),
                "items": items,
                **_format_aggs(aggs),
            }
        try:
            items, aggs = _search_anchor(
                noun,
                position,
                filters,
                limit,
                include_review=include_review,
                construction=construction,
                rule_ids=rule_ids,
            )
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")
        return {
            "query": {
                "anchor": noun,
                "right": None,
                "position": position,
                "construction": construction,
                "layer": layer,
                "century_min": century_min,
                "century_max": century_max,
                "poet": poet,
                "include_review": include_review,
                "rules": rule_ids,
                "mode": "anchored_rule_search",
            },
            "total": len(items),
            "items": items,
            **_format_aggs(aggs),
        }

    variants = [(_apply_compound_rule(r, noun, right), r["label"]) for r in _selected_rules(rule_ids)]
    structured = _try_structured_pair(noun, right, filters, limit, construction=construction, rule_ids=rule_ids)
    if structured:
        items, aggs = structured
        return {
            "query": {
                "noun": noun,
                "right": right,
                "construction": construction,
                "layer": layer,
                "century_min": century_min,
                "century_max": century_max,
                "poet": poet,
                "rules": rule_ids,
                "mode": "structured_compound_candidates",
            },
            "total": len(items),
            "items": items,
            **_format_aggs(aggs),
        }

    body = {
        "query": {"bool": {"filter": [{"terms": {"words": [v[0] for v in variants]}}] + filters}},
        "size": 0,
        "aggs": {
            "forms": {
                "terms": {
                    "field": "words",
                    "include": [v[0] for v in variants],
                    "size": len(variants),
                }
            },
            **_aggs(),
        },
        "track_total_hits": True,
    }

    try:
        resp = es.search(index=INDEX_NAME, **body)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    variant_labels = dict(_compound_variants(noun, right))
    items = []
    for bucket in resp.get("aggregations", {}).get("forms", {}).get("buckets", []):
        form = bucket["key"]
        if not right and form == noun:
            continue
        parts = [noun, right] if right and (noun in form and right in form) else _segment_containing(form, noun)
        items.append({
            "form": form,
            "parts": parts,
            "pattern": variant_labels.get(form) or _pattern_for(parts, noun),
            "attested": True,
            "count": bucket["doc_count"],
            "source": "corpus",
        })
        if len(items) >= limit:
            break

    return {
        "query": {
            "noun": noun,
            "right": right or None,
            "layer": layer,
            "century_min": century_min,
            "century_max": century_max,
            "poet": poet,
        },
        "total": len(items),
        "items": items,
        **_format_aggs(resp.get("aggregations", {})),
    }


@router.post("/api/compounds/generate")
def generate_compounds(req: CompoundGenerateRequest):
    """Generate construction forms from manual rules and annotate corpus evidence."""
    left = req.left.strip()
    right = req.right.strip()
    construction = req.construction if req.construction in CONSTRUCTIONS else "nn"
    if not left or not right:
        raise HTTPException(status_code=422, detail="left and right nouns are required")

    filters = _compound_filters(req.layer, req.century_min, req.century_max, req.poet)
    generated = []
    seen: set[str] = set()
    for rule in _selected_rules(req.rules):
        form = _apply_compound_rule(rule, left, right)
        if form in seen:
            continue
        seen.add(form)
        generated.append((rule, form))

    try:
        counts, aggs = _form_counts([form for _, form in generated], filters)
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"elasticsearch error: {e}")

    items = []
    for rule, form in generated:
        count = counts.get(form, 0)
        items.append({
            "form": form,
            "parts": [left, right],
            "pattern": f"{CONSTRUCTIONS[construction]['label']}، {rule['label']}",
            "description": rule["description"],
            "attested": count > 0,
            "count": count,
            "source": "rule_corpus" if count > 0 else "rule",
            "confidence": (
                "confirmed"
                if _pos_confidence(left, CONSTRUCTIONS[construction]["left_pos"]) == "confirmed"
                and _pos_confidence(right, CONSTRUCTIONS[construction]["right_pos"]) == "confirmed"
                else "needs_review"
            ),
            "rule": {
                "id": _rule_id(construction, rule["id"]),
                "label": f"{CONSTRUCTIONS[construction]['label']}، {rule['label']}",
                "description": rule["description"],
            },
        })

    return {
        "query": {
            "left": left,
            "right": right,
            "construction": construction,
            "layer": req.layer,
            "century_min": req.century_min,
            "century_max": req.century_max,
            "poet": req.poet,
        },
        "total": len(items),
        "attested": sum(1 for i in items if i["attested"]),
        "items": items,
        **_format_aggs(aggs),
    }
