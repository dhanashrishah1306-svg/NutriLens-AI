"""Helpers for building a real evaluation set from Open Food Facts (OFF) India records.

Ground truth comes from contributor-entered OFF fields, so it is noisy: report that when you publish numbers.
"""
from __future__ import annotations

import re

_ROMAN = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"}


def ins_from_tag(tag: str) -> str | None:
    """'en:e102' -> '102', 'en:e150d' -> '150d', 'en:e500ii' -> '500(ii)'."""
    m = re.fullmatch(r"(?:[a-z]{2}:)?e(\d{3,4})([a-z]*)", (tag or "").lower())
    if not m:
        return None
    num, suf = m.groups()
    if not suf:
        return num
    return f"{num}({suf})" if suf in _ROMAN else f"{num}{suf}"


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def nutrients_from_off(n: dict) -> dict:
    """Per-100 g values in NutriLense units (sodium in mg). Missing values are omitted, never guessed."""
    sodium_g = _num(n.get("sodium_100g"))
    salt_g = _num(n.get("salt_100g"))
    out = {
        "energy": _num(n.get("energy-kcal_100g")), "protein": _num(n.get("proteins_100g")),
        "total_sugar": _num(n.get("sugars_100g")), "added_sugar": _num(n.get("added-sugars_100g")),
        "total_fat": _num(n.get("fat_100g")), "saturated_fat": _num(n.get("saturated-fat_100g")),
        "sodium": sodium_g * 1000 if sodium_g is not None else (salt_g * 400 if salt_g is not None else None),
    }
    return {k: round(v, 3) for k, v in out.items() if v is not None}


def truth_records(p: dict, img_nutrition: str | None, img_ingredients: str | None) -> dict:
    """Build ground-truth entries (keyed by image file name) for one OFF product."""
    out: dict = {}
    code = p.get("code")
    if img_nutrition and p.get("nutrition_data_per") == "100g":
        nut = nutrients_from_off(p.get("nutriments") or {})
        if len(nut) >= 3:
            rec = {"source": "open_food_facts", "code": code, "nutrients_per_100g": nut}
            sq = _num(p.get("serving_quantity"))
            if sq and sq > 0:
                rec["serving_size_g"] = sq
            out[img_nutrition] = rec
    ing = (p.get("ingredients_text_en") or (p.get("ingredients_text") if p.get("lang") in (None, "en") else None) or "").strip()
    if img_ingredients and ing:
        ins = sorted({c for c in (ins_from_tag(t) for t in (p.get("additives_tags") or [])) if c})
        out[img_ingredients] = {"source": "open_food_facts", "code": code, "ingredients_text": ing, "ins": ins}
    return out
