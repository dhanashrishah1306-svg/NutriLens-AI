"""Loaders for the JSON knowledge files (cached)."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from functools import lru_cache

from ..config import KNOWLEDGE_DIR, settings


def _load(name: str):
    with open(KNOWLEDGE_DIR / name, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=None)
def ins_db() -> dict:
    return _load("ins_additives.json")


@lru_cache(maxsize=None)
def sugar_terms() -> list:
    return sorted(_load("sugars.json"), key=len, reverse=True)


@lru_cache(maxsize=None)
def fat_groups() -> dict:
    return _load("fats.json")


@lru_cache(maxsize=None)
def allergen_terms() -> dict:
    return _load("allergens.json")


@lru_cache(maxsize=None)
def animal_terms() -> dict:
    return _load("animal_derived.json")


@lru_cache(maxsize=None)
def nova_markers() -> list:
    return _load("nova_markers.json")


@lru_cache(maxsize=None)
def static_alternatives() -> dict:
    return _load("alternatives.json")


@lru_cache(maxsize=None)
def ingredient_variants() -> tuple[dict[str, str], set[str]]:
    """Load reliable (non-ambiguous) variant -> canon mappings from ingredients.csv.

    Variants that map to multiple distinct canonical names are excluded from the
    reliable map and returned in ``ambiguous`` so callers do not guess.
    """
    path = settings.ingredients_variants_path
    if not path.exists():
        return {}, set()
    grouped: dict[str, set[str]] = defaultdict(set)
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            variant = (row.get("variant") or "").strip().lower()
            canon = (row.get("canon") or "").strip()
            if variant and canon:
                grouped[variant].add(canon)
    reliable = {v: next(iter(cs)) for v, cs in grouped.items() if len(cs) == 1}
    ambiguous = {v for v, cs in grouped.items() if len(cs) > 1}
    return reliable, ambiguous
