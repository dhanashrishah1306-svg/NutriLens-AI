"""Turn raw Open Food Facts records into the compact index used by the recommender.

    python scripts/build_off_index.py --raw ../data/off_india_raw.jsonl --out ../data/off_india_index.jsonl

Open Food Facts stores sodium in GRAMS per 100 g; the index stores milligrams. Products missing the
nutrients the scoring needs are dropped (nothing is imputed).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nutrilense.recommend import CATEGORY_KEYWORDS  # noqa: E402


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def convert(p: dict) -> dict | None:
    n = p.get("nutriments") or {}
    sodium_g = num(n.get("sodium_100g"))
    salt_g = num(n.get("salt_100g"))
    sodium_mg = sodium_g * 1000 if sodium_g is not None else (salt_g * 400 if salt_g is not None else None)
    rec = {
        "code": p.get("code"), "name": (p.get("product_name") or "").strip(), "brand": (p.get("brands") or "").split(",")[0].strip(),
        "categories": [c.split(":")[-1] for c in (p.get("categories_tags") or [])],
        "ingredients_text": p.get("ingredients_text") or "",
        "nutriscore": p.get("nutriscore_grade"),
        "per_100g": {
            "added_sugar": num(n.get("added-sugars_100g")), "sugar": num(n.get("sugars_100g")),
            "saturated_fat": num(n.get("saturated-fat_100g")), "sodium_mg": sodium_mg,
            "protein": num(n.get("proteins_100g")), "fibre": num(n.get("fiber_100g")), "energy": num(n.get("energy-kcal_100g")),
        },
    }
    d = rec["per_100g"]
    if not rec["name"] or d["saturated_fat"] is None or d["sodium_mg"] is None or (d["added_sugar"] is None and d["sugar"] is None):
        return None
    blob = " ".join([rec["name"].lower()] + [c.lower() for c in rec["categories"]])
    rec["categories_inferred"] = [c for c, kws in CATEGORY_KEYWORDS.items() if any(k in blob for k in kws)]
    return rec


ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="../data/off_india_raw.jsonl")
ap.add_argument("--out", default="../data/off_india_index.jsonl")
a = ap.parse_args()
kept = total = 0
Path(a.out).parent.mkdir(parents=True, exist_ok=True)
with open(a.raw, encoding="utf-8") as f, open(a.out, "w", encoding="utf-8") as o:
    for line in f:
        total += 1
        rec = convert(json.loads(line))
        if rec:
            o.write(json.dumps(rec, ensure_ascii=False) + "\n")
            kept += 1
print(f"Kept {kept} of {total} products -> {a.out}")
