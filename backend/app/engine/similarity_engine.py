from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from rapidfuzz.distance import JaroWinkler
from rapidfuzz import fuzz


_SEMANTIC_MODEL = None
_SEMANTIC_LOAD_ATTEMPTED = False


def _get_semantic_model():
    global _SEMANTIC_MODEL, _SEMANTIC_LOAD_ATTEMPTED
    if _SEMANTIC_LOAD_ATTEMPTED:
        return _SEMANTIC_MODEL
    _SEMANTIC_LOAD_ATTEMPTED = True
    try:
        from sentence_transformers import SentenceTransformer

        _SEMANTIC_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
    except Exception:
        _SEMANTIC_MODEL = None
    return _SEMANTIC_MODEL


def _jaro_winkler(a: Optional[str], b: Optional[str]) -> float:
    sa = (a or "").strip().lower()
    sb = (b or "").strip().lower()
    if not sa and not sb:
        return 1.0
    if not sa or not sb:
        return 0.0
    return float(JaroWinkler.normalized_similarity(sa, sb))


def _jaccard(list_a: List[str], list_b: List[str]) -> float:
    set_a = {c.strip().lower() for c in (list_a or []) if c and c.strip()}
    set_b = {c.strip().lower() for c in (list_b or []) if c and c.strip()}
    if not set_a and not set_b:
        return 1.0
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


def _attribute_similarity(base_fp: Dict[str, Any], cand: Dict[str, Any]) -> float:
    base_attrs = {
        k: str(v).strip().lower()
        for k, v in (base_fp.get("attributes") or {}).items()
        if not k.startswith("_") and v is not None
    }
    cand_attrs = {
        k: str(v).strip().lower()
        for k, v in (cand.get("attributes") or {}).items()
        if not k.startswith("_") and v is not None
    }

    # Include tag_name as core structural attribute
    base_tag = (base_fp.get("tag_name") or "").lower()
    cand_tag = (cand.get("tag_name") or "").lower()
    tag_score = 1.0 if base_tag and base_tag == cand_tag else 0.0

    keys = set(base_attrs.keys()) | set(cand_attrs.keys())
    if not keys:
        return tag_score

    scores: List[float] = [tag_score]
    for k in keys:
        va = base_attrs.get(k)
        vb = cand_attrs.get(k)
        if va and vb:
            if k in {"type", "name", "data-testid"}:
                scores.append(1.0 if va == vb else _jaro_winkler(va, vb) * 0.5)
            else:
                scores.append(_jaro_winkler(va, vb))
        else:
            scores.append(0.0)

    return sum(scores) / len(scores)


def _position_similarity(base_fp: Dict[str, Any], cand: Dict[str, Any]) -> float:
    bx = float(base_fp.get("bbox_x", 0.0)) + float(base_fp.get("bbox_width", 0.0)) / 2.0
    by = float(base_fp.get("bbox_y", 0.0)) + float(base_fp.get("bbox_height", 0.0)) / 2.0
    cx = float(cand.get("bbox_x", 0.0)) + float(cand.get("bbox_width", 0.0)) / 2.0
    cy = float(cand.get("bbox_y", 0.0)) + float(cand.get("bbox_height", 0.0)) / 2.0

    vw = max(float(cand.get("viewport_width") or base_fp.get("viewport_width") or 1280.0), 1.0)
    vh = max(float(cand.get("viewport_height") or base_fp.get("viewport_height") or 720.0), 1.0)
    max_diag = math.hypot(vw, vh)

    dist = math.hypot(bx - cx, by - cy)
    return max(0.0, min(1.0, 1.0 - (dist / max_diag)))


def _parent_similarity(base_fp: Dict[str, Any], cand: Dict[str, Any]) -> float:
    tag_sim = 1.0 if (base_fp.get("parent_tag") or "").lower() == (cand.get("parent_tag") or "").lower() else 0.0
    base_pid = base_fp.get("parent_id") or ""
    cand_pid = cand.get("parent_id") or ""
    if not base_pid and not cand_pid:
        id_sim = 1.0
    elif not base_pid or not cand_pid:
        id_sim = 0.0
    else:
        id_sim = _jaro_winkler(base_pid, cand_pid)
    return 0.5 * tag_sim + 0.5 * id_sim


def _role_similarity(base_fp: Dict[str, Any], cand: Dict[str, Any]) -> float:
    r_a = (base_fp.get("aria_role") or "").strip().lower()
    r_b = (cand.get("aria_role") or "").strip().lower()
    if r_a and r_b:
        return 1.0 if r_a == r_b else _jaro_winkler(r_a, r_b) * 0.4
    if not r_a and not r_b:
        return 1.0 if (base_fp.get("tag_name") == cand.get("tag_name")) else 0.5
    return 0.0


def _semantic_similarity(text_a: str, text_b: str) -> float:
    ta = (text_a or "").strip()
    tb = (text_b or "").strip()
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0

    model = _get_semantic_model()
    if model is not None:
        try:
            emb = model.encode([ta, tb], normalize_embeddings=True)
            dot = float((emb[0] * emb[1]).sum())
            return max(0.0, min(1.0, (dot + 1.0) / 2.0 if dot < 0 else dot))
        except Exception:
            pass

    # Deterministic lexical/token fallback when sentence-transformers is not installed
    return float(fuzz.token_sort_ratio(ta.lower(), tb.lower())) / 100.0


class SimilarityEngine:
    """Weighted multi-dimensional element similarity scorer producing normalized scores in [0, 1]."""

    @staticmethod
    def normalize_weights(weights: Dict[str, float], enable_semantic: bool) -> Dict[str, float]:
        w = {
            "text": max(0.0, float(weights.get("weight_text", 0.30))),
            "class": max(0.0, float(weights.get("weight_class", 0.20))),
            "attribute": max(0.0, float(weights.get("weight_attribute", 0.15))),
            "position": max(0.0, float(weights.get("weight_position", 0.15))),
            "parent": max(0.0, float(weights.get("weight_parent", 0.10))),
            "role": max(0.0, float(weights.get("weight_role", 0.10))),
            "semantic": max(0.0, float(weights.get("weight_semantic", 0.00))) if enable_semantic else 0.0,
        }
        total = sum(w.values())
        if total <= 0:
            return {
                "text": 0.30,
                "class": 0.20,
                "attribute": 0.15,
                "position": 0.15,
                "parent": 0.10,
                "role": 0.10,
                "semantic": 0.0,
            }
        return {k: v / total for k, v in w.items()}

    @classmethod
    def score_candidate(
        cls,
        baseline: Dict[str, Any],
        candidate: Dict[str, Any],
        weights: Dict[str, float],
        enable_semantic: bool = False,
    ) -> Tuple[float, Dict[str, Any]]:
        norm_w = cls.normalize_weights(weights, enable_semantic)

        base_text = (
            baseline.get("inner_text")
            or (baseline.get("attributes") or {}).get("aria-label")
            or (baseline.get("attributes") or {}).get("placeholder")
            or (baseline.get("attributes") or {}).get("value")
            or ""
        )
        cand_text = (
            candidate.get("inner_text")
            or (candidate.get("attributes") or {}).get("aria-label")
            or (candidate.get("attributes") or {}).get("placeholder")
            or (candidate.get("attributes") or {}).get("value")
            or ""
        )

        text_score = _jaro_winkler(base_text, cand_text)
        class_score = _jaccard(baseline.get("css_classes", []), candidate.get("css_classes", []))
        attr_score = _attribute_similarity(baseline, candidate)
        pos_score = _position_similarity(baseline, candidate)
        parent_score = _parent_similarity(baseline, candidate)
        role_score = _role_similarity(baseline, candidate)
        sem_score = _semantic_similarity(base_text, cand_text) if (enable_semantic and norm_w["semantic"] > 0) else 0.0

        total = (
            norm_w["text"] * text_score
            + norm_w["class"] * class_score
            + norm_w["attribute"] * attr_score
            + norm_w["position"] * pos_score
            + norm_w["parent"] * parent_score
            + norm_w["role"] * role_score
            + norm_w["semantic"] * sem_score
        )

        # Penalize candidates with incompatible tag+role or hidden/disabled state
        if not candidate.get("is_visible", True) or not candidate.get("is_enabled", True):
            total *= 0.65

        total = round(max(0.0, min(1.0, total)), 4)

        breakdown = {
            "text_similarity": round(text_score, 4),
            "class_similarity": round(class_score, 4),
            "attribute_similarity": round(attr_score, 4),
            "position_similarity": round(pos_score, 4),
            "parent_similarity": round(parent_score, 4),
            "role_similarity": round(role_score, 4),
            "semantic_similarity": round(sem_score, 4),
            "weights_applied": {k: round(v, 4) for k, v in norm_w.items()},
        }
        return total, breakdown

    @classmethod
    def rank_candidates(
        cls,
        baseline: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        weights: Dict[str, float],
        enable_semantic: bool = False,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        scored: List[Dict[str, Any]] = []
        base_tag = (baseline.get("tag_name") or "").lower()
        base_role = (baseline.get("aria_role") or "").lower()

        for cand in candidates:
            # Skip strictly invisible or disabled elements when searching for interactive replacement
            if not cand.get("is_visible", True) or not cand.get("is_enabled", True):
                continue

            # Soft structural filter: skip completely unrelated tags unless role matches
            cand_tag = (cand.get("tag_name") or "").lower()
            cand_role = (cand.get("aria_role") or "").lower()
            if base_tag and cand_tag != base_tag and (not base_role or base_role != cand_role):
                # Allow button <-> a[role=button] or input[type=submit], otherwise skip noise
                button_like = {"button", "a", "input"}
                if not (base_tag in button_like and cand_tag in button_like and base_role == "button" and cand_role == "button"):
                    continue

            score, breakdown = cls.score_candidate(baseline, cand, weights, enable_semantic)
            scored.append(
                {
                    "locator": cand.get("css_selector") or cand.get("xpath"),
                    "css_selector": cand.get("css_selector"),
                    "xpath": cand.get("xpath"),
                    "tag_name": cand_tag,
                    "element_id": cand.get("element_id"),
                    "inner_text": cand.get("inner_text"),
                    "css_classes": cand.get("css_classes", []),
                    "aria_role": cand.get("aria_role"),
                    "attributes": cand.get("attributes", {}),
                    "confidence_score": score,
                    "similarity_breakdown": breakdown,
                    "raw": cand,
                }
            )

        scored.sort(key=lambda item: item["confidence_score"], reverse=True)
        return scored[:top_k]
