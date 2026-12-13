"""Personalised health-risk profiles. Output is label-based guidance, not medical advice.

Verdicts: "avoid" | "caution" | "no_flags". "no_flags" only means nothing was found in the text
that was read; it is never a safety guarantee (OCR can miss text; labels can be incomplete).
"""
from __future__ import annotations

PROFILE_LABELS = {
    "type2_diabetes": "Type 2 diabetes",
    "hypertension": "Hypertension (high blood pressure)",
    "obesity_pcos": "Obesity / PCOS",
    "celiac": "Celiac disease (gluten)",
    "lactose_intolerance": "Lactose intolerance",
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
}
ALLERGY_LABELS = {
    "peanut": "Peanut", "tree_nut": "Tree nuts", "soy": "Soy", "egg": "Egg", "fish": "Fish",
    "crustacean": "Shellfish", "sesame": "Sesame", "milk": "Milk", "gluten": "Gluten-containing cereals",
    "sulphite": "Sulphites", "mustard": "Mustard",
}
_LOW_LACTOSE = {"ghee", "butter", "milk fat", "cream"}
_SODIUM_ADDITIVES = {"621", "211", "500(ii)", "500", "250", "223", "224", "339"}
_REFINED_FLOUR = ("maida", "refined wheat flour", "refined flour")


def _pct(scoring: dict, key: str):
    prim = (scoring or {}).get("primary")
    if not prim:
        return None
    for r in prim["rows"]:
        if r["key"] == key:
            return r["rda_pct"]
    return None


def _res(pid: str, label: str, verdict: str, reasons: list[str]) -> dict:
    return {"id": pid, "label": label, "verdict": verdict, "reasons": reasons}


def evaluate_profile(pid: str, a: dict) -> dict:
    ing, sc = a["ingredients"], a.get("scoring")
    label = PROFILE_LABELS.get(pid) or ALLERGY_LABELS.get(pid.replace("allergy:", ""), pid)
    reasons: list[str] = []
    verdict = "no_flags"

    def bump(v):
        nonlocal verdict
        order = {"no_flags": 0, "caution": 1, "avoid": 2}
        if order[v] > order[verdict]:
            verdict = v

    if pid == "type2_diabetes":
        p = _pct(sc, "added_sugar")
        if p is not None:
            if p > 25: bump("avoid"); reasons.append(f"Added sugar is {p:.0f}% of the daily limit in one serving.")
            elif p >= 10: bump("caution"); reasons.append(f"Added sugar is {p:.0f}% of the daily limit in one serving.")
        s = ing["sugars"]
        if s["in_first_three"]:
            bump("caution"); reasons.append("A sugar ingredient is among the first three ingredients.")
        if s["distinct_count"] >= 3:
            bump("caution"); reasons.append("Several different sugar names are listed: " + ", ".join(s["distinct_terms"]) + ".")
        first = ing["items"][0]["text"].lower() if ing["items"] else ""
        if any(t in first for t in _REFINED_FLOUR):
            bump("caution"); reasons.append("Refined wheat flour (maida) is the main ingredient, which tends to raise blood sugar quickly.")
    elif pid == "hypertension":
        p = _pct(sc, "sodium")
        if p is not None:
            if p > 25: bump("avoid"); reasons.append(f"Sodium is {p:.0f}% of the daily limit in one serving.")
            elif p >= 10: bump("caution"); reasons.append(f"Sodium is {p:.0f}% of the daily limit in one serving.")
        sod = [x["code"] for x in ing["additives"] if x["code"] in _SODIUM_ADDITIVES]
        if sod:
            bump("caution"); reasons.append("Sodium-containing additives listed: INS " + ", INS ".join(sod) + ".")
    elif pid == "obesity_pcos":
        if ing["nova"]["likely_nova4"]:
            bump("caution"); reasons.append("Contains industrial-use ingredients, so it is likely an ultra-processed (NOVA 4) food.")
        if sc and sc.get("primary") and sc["primary"]["hfss"]:
            bump("caution"); reasons.append("Flagged high in fat, sugar or salt: " + "; ".join(sc["primary"]["hfss_reasons"]) + ".")
        for f in ing["fats"]:
            if f["level"] == "watch":
                bump("caution"); reasons.append(f["label"] + " is listed.")
    elif pid == "celiac":
        g = a["ingredients"]["allergens"]["contains"].get("gluten", [])
        gm = a["ingredients"]["allergens"]["may_contain"].get("gluten", [])
        if g and set(g) != {"oats"}:
            bump("avoid"); reasons.append("Gluten-containing ingredient listed: " + ", ".join(g) + ".")
        elif g:
            bump("caution"); reasons.append("Oats are listed; they are often contaminated with wheat unless labelled gluten-free.")
        if gm:
            bump("caution"); reasons.append("'May contain' statement mentions gluten-containing cereals.")
        if verdict == "no_flags":
            reasons.append("No gluten source found in the text read. This cannot rule out cross-contamination.")
    elif pid == "lactose_intolerance":
        m = a["ingredients"]["allergens"]["contains"].get("milk", [])
        mm = a["ingredients"]["allergens"]["may_contain"].get("milk", [])
        if m:
            if set(m) <= _LOW_LACTOSE:
                bump("caution"); reasons.append("Contains " + ", ".join(m) + ", which are low in lactose but not lactose-free.")
            else:
                bump("avoid"); reasons.append("Milk-derived ingredient listed: " + ", ".join(m) + ".")
        if mm:
            bump("caution"); reasons.append("'May contain' statement mentions milk.")
    elif pid in ("vegetarian", "vegan"):
        v = ing["veg"]
        animal = v["non_veg_terms"] + v["egg_terms"]
        if animal:
            bump("avoid"); reasons.append("Non-vegetarian ingredient listed: " + ", ".join(sorted(set(animal))) + ".")
        logo = a.get("logo", {}).get("detected")
        if logo == "non_veg":
            bump("avoid"); reasons.append("A brown (non-vegetarian) logo was detected.")
        if v["uncertain_source_ins"]:
            bump("caution"); reasons.append("INS " + ", INS ".join(v["uncertain_source_ins"]) + " can be plant- or animal-derived; the label does not say which.")
        if pid == "vegan" and v["non_vegan_terms"]:
            bump("avoid"); reasons.append("Animal-derived ingredient listed: " + ", ".join(v["non_vegan_terms"]) + ".")
        if a.get("logo_check", {}).get("status") == "mismatch":
            bump("caution"); reasons.append(a["logo_check"]["message"])
    elif pid.startswith("allergy:"):
        key = pid.split(":", 1)[1]
        c = a["ingredients"]["allergens"]["contains"].get(key)
        m = a["ingredients"]["allergens"]["may_contain"].get(key)
        if c:
            bump("avoid"); reasons.append("Listed in the ingredients: " + ", ".join(c) + ".")
        if m:
            bump("avoid" if not c else verdict); reasons.append("'May contain' statement mentions it: " + ", ".join(m) + ".")
        if key == "soy" and any(x["code"] == "322" for x in ing["additives"]):
            bump("caution"); reasons.append("INS 322 (lecithin) is often soy-derived.")
        if verdict == "no_flags":
            reasons.append("Not found in the text that was read. This is not an allergy-safety guarantee; check the pack.")
    else:
        reasons.append("Unknown profile.")
    if not reasons:
        reasons.append("Nothing in the text that was read conflicts with this profile.")
    return _res(pid, label if not pid.startswith("allergy:") else label + " allergy", verdict, reasons)


def evaluate_profiles(profile_ids: list[str], analysis: dict) -> list[dict]:
    return [evaluate_profile(p, analysis) for p in profile_ids]


def all_profile_options() -> dict:
    return {
        "conditions": [{"id": k, "label": v} for k, v in PROFILE_LABELS.items()],
        "allergies": [{"id": f"allergy:{k}", "label": v} for k, v in ALLERGY_LABELS.items()],
    }
