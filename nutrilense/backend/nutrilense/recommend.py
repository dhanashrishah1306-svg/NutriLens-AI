"""Stage 6: healthier-alternative retrieval and re-ranking.

Two sources:
 1. Static, qualitative swap ideas per category (knowledge/alternatives.json). No nutrition numbers.
 2. An optional local index of Open Food Facts India products (built with scripts/build_off_index.py).
    Retrieval = TF-IDF cosine (or BGE-M3 embeddings if NUTRILENSE_EMBEDDINGS=bge-m3 and
    sentence-transformers is installed). Candidates are filtered by the user's profile, then
    re-ranked deterministically by per-100 g INR score. A VLM list-wise re-ranker (Qwen2-VL) is
    NOT included; plug one in through the ``Reranker`` protocol.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from . import knowledge as kb
from .config import settings
from .ingredients import analyse_ingredients
from .profiles import evaluate_profiles
from .scoring import score_basis, gather

CATEGORY_KEYWORDS = {
    "biscuits": ["biscuit", "cookie", "cracker", "rusk", "wafer"],
    "snacks": ["chips", "namkeen", "bhujia", "mixture", "kurkure", "puffs", "snack", "popcorn", "murukku", "extruded"],
    "beverages": ["cola", "soda", "juice", "drink", "beverage", "squash", "energy drink", "iced tea", "lemonade"],
    "dairy": ["milk", "lassi", "curd", "yogurt", "yoghurt", "paneer", "cheese", "flavoured milk", "dairy"],
    "noodles": ["noodle", "pasta", "macaroni", "vermicelli", "instant noodles"],
    "cereals": ["cereal", "oats", "muesli", "cornflakes", "granola", "porridge"],
    "condiments": ["sauce", "ketchup", "pickle", "chutney", "mayonnaise", "spread", "jam", "masala"],
}


def infer_category(*texts: str) -> str | None:
    blob = " ".join(t.lower() for t in texts if t)
    scores = {c: sum(blob.count(k) for k in kws) for c, kws in CATEGORY_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


def static_swaps(category: str | None) -> list[dict]:
    return kb.static_alternatives().get(category or "", [])


class Reranker(Protocol):
    def rerank(self, query: dict, candidates: list[dict]) -> list[dict]: ...


class InrReranker:
    """Deterministic list-wise ranking: higher INR first, then retrieval similarity."""
    def rerank(self, query: dict, candidates: list[dict]) -> list[dict]:
        return sorted(candidates, key=lambda c: (-(c.get("inr") or 0), -c.get("similarity", 0)))


class OffIndex:
    def __init__(self, path: Path):
        self.products: list[dict] = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    self.products.append(json.loads(line))
        docs = [self._doc(p) for p in self.products]
        self._emb = None
        if os.environ.get("NUTRILENSE_EMBEDDINGS", "").lower() == "bge-m3":
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer("BAAI/bge-m3")
                self._emb = self._model.encode(docs, normalize_embeddings=True)
            except Exception:
                self._emb = None
        if self._emb is None:
            from sklearn.feature_extraction.text import TfidfVectorizer
            self._vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)
            self._mat = self._vec.fit_transform(docs)

    @staticmethod
    def _doc(p: dict) -> str:
        return " ".join([p.get("name", ""), p.get("brand", ""), " ".join(p.get("categories", [])), p.get("ingredients_text", "")])

    def search(self, query: str, k: int = 60) -> list[tuple[dict, float]]:
        import numpy as np
        if self._emb is not None:
            q = self._model.encode([query], normalize_embeddings=True)[0]
            sims = self._emb @ q
        else:
            sims = (self._mat @ self._vec.transform([query]).T).toarray().ravel()
        idx = np.argsort(-sims)[:k]
        return [(self.products[i], float(sims[i])) for i in idx if sims[i] > 0]


@lru_cache(maxsize=1)
def _index() -> OffIndex | None:
    p = settings.off_index_path
    return OffIndex(p) if Path(p).is_file() else None


def reset_index_cache() -> None:
    _index.cache_clear()


def _per100(p: dict) -> dict:
    n = p.get("per_100g", {})
    added = n.get("added_sugar")
    return {"added_sugar": added if added is not None else n.get("sugar"), "saturated_fat": n.get("saturated_fat"),
            "sodium": n.get("sodium_mg"), "protein": n.get("protein"), "fibre": n.get("fibre")}


def recommend(analysis: dict, profile_ids: list[str], category: str | None = None, k: int = 5,
              index: OffIndex | None = None, reranker: Reranker | None = None) -> dict:
    ing = analysis["ingredients"]
    category = category or infer_category(ing["raw"], analysis.get("product_name", ""))
    out = {"category": category, "static": static_swaps(category), "products": [], "source": "static"}
    index = index or _index()
    if index is None:
        out["note"] = "No Open Food Facts India index found; showing generic swap ideas only. See docs/DATASET_GUIDE.md to build one."
        return out
    query = " ".join([analysis.get("product_name", ""), category or "", ing["raw"][:300]])
    rows = (analysis.get("nutrition") or {}).get("rows", {})
    cur_vals, _ = gather(rows, "per_100g")
    cur = score_basis(cur_vals, settings, []) if any(v is not None for v in cur_vals.values()) else None
    cur_inr = cur["inr"]["score"] if cur else None
    cands = []
    for prod, sim in index.search(query):
        if category and category not in prod.get("categories_inferred", [category]):
            continue
        vals = _per100(prod)
        sc = score_basis(vals, settings, [])
        if not sc or not sc["inr"]["complete"]:
            continue
        pa = {"ingredients": analyse_ingredients(prod.get("ingredients_text", "")), "scoring": {"primary": sc}, "logo": {}}
        verdicts = evaluate_profiles(profile_ids, pa)
        if any(v["verdict"] == "avoid" for v in verdicts):
            continue
        if cur_inr is not None and sc["inr"]["score"] <= cur_inr:
            continue
        cands.append({"name": prod.get("name"), "brand": prod.get("brand"), "code": prod.get("code"),
                      "inr": sc["inr"]["score"], "basis": "per_100g", "similarity": round(sim, 3),
                      "hfss": sc["hfss"], "per_100g": {k: v for k, v in vals.items() if v is not None}})
    ranked = (reranker or InrReranker()).rerank({"analysis": analysis}, cands)[:k]
    out.update({"products": ranked, "source": "open_food_facts_index",
                "note": "Ranked by per-100 g INR-style score among products that pass your profile filters. Data is crowd-sourced; verify on the pack."})
    return out
