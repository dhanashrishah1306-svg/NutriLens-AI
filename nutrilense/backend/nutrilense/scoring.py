"""RDA %, HFSS flag, traffic lights and the NutriLense INR-style star score.

IMPORTANT: this is the scoring scheme from the NutriLense methodology document (Formulas 1-3),
implemented with configurable weights. It is NOT the official FSSAI Indian Nutrition Rating.
The weights are heuristic placeholders and have not been clinically validated.
"""
from __future__ import annotations

from .config import Settings, settings as default_settings

LABELS = {"added_sugar": "Added sugar", "saturated_fat": "Saturated fat", "sodium": "Sodium"}
UNITS = {"added_sugar": "g", "saturated_fat": "g", "sodium": "mg", "protein": "g", "fibre": "g"}


def rda_pct(value: float, limit: float) -> float:
    """Formula 1: RDA_pct = N / T_RDA * 100."""
    return value / limit * 100.0


def light(pct: float, cfg: Settings) -> str:
    if pct > cfg.red_from_pct:
        return "red"
    if pct >= cfg.amber_from_pct:
        return "amber"
    return "green"


def _pick(rows: dict, key: str, col: str):
    r = rows.get(key)
    return None if not r else r.get(col)


def gather(rows: dict, col: str) -> tuple[dict, list[str]]:
    """Collect the five scoring inputs for a column (per_serve | per_100g)."""
    notes: list[str] = []
    v: dict = {}
    added = _pick(rows, "added_sugar", col)
    if added is None:
        total = _pick(rows, "total_sugar", col)
        if total is not None:
            added = total
            notes.append("Added sugar is not declared; total sugars were used instead, which can over-state added sugar.")
    v["added_sugar"] = added
    v["saturated_fat"] = _pick(rows, "saturated_fat", col)
    v["sodium"] = _pick(rows, "sodium", col)
    v["protein"] = _pick(rows, "protein", col)
    v["fibre"] = _pick(rows, "fibre", col)
    return v, notes


def score_basis(values: dict, cfg: Settings, notes: list[str]) -> dict | None:
    neg = ("added_sugar", "saturated_fat", "sodium")
    have_neg = [k for k in neg if values.get(k) is not None]
    if not have_neg:
        return None
    rows, hfss_reasons = [], []
    for k in neg:
        val = values.get(k)
        if val is None:
            rows.append({"key": k, "label": LABELS[k], "value": None, "unit": UNITS[k], "rda_pct": None, "light": None})
            continue
        pct = rda_pct(val, cfg.daily_limit[k])
        lt = light(pct, cfg)
        rows.append({"key": k, "label": LABELS[k], "value": round(val, 2), "unit": UNITS[k],
                     "rda_pct": round(pct, 1), "light": lt})
        if pct > cfg.hfss_pct:   # Formula 2
            hfss_reasons.append(f"{LABELS[k]} is {pct:.0f}% of the daily limit")

    def penalty(k):
        val = values.get(k)
        if val is None:
            return 0.0
        return min(rda_pct(val, cfg.daily_limit[k]) / cfg.penalty_saturation_pct, 1.0)

    def reward(k):
        val = values.get(k)
        if val is None:
            return 0.0
        return min(rda_pct(val, cfg.daily_reference_positive[k]) / cfg.reward_saturation_pct, 1.0)

    p_sugar, p_sat, p_na = penalty("added_sugar"), penalty("saturated_fat"), penalty("sodium")
    p_pro, p_fib = reward("protein"), reward("fibre")
    raw = 5.0 - (cfg.w_sugar * p_sugar + cfg.w_satfat * p_sat + cfg.w_sodium * p_na) \
        + (cfg.w_protein * p_pro + cfg.w_fibre * p_fib)          # Formula 3
    score = max(1.0, min(5.0, raw))
    missing = [k for k in neg if values.get(k) is None]
    if missing:
        notes = notes + ["Score is based on incomplete data; missing: " + ", ".join(LABELS[m].lower() for m in missing) + "."]
    return {
        "rows": rows,
        "hfss": bool(hfss_reasons),
        "hfss_reasons": hfss_reasons,
        "inr": {
            "score": round(score * 2) / 2,
            "raw": round(raw, 2),
            "components": {"p_sugar": round(p_sugar, 2), "p_satfat": round(p_sat, 2), "p_sodium": round(p_na, 2),
                           "p_protein": round(p_pro, 2), "p_fibre": round(p_fib, 2)},
            "complete": not missing,
        },
        "notes": notes,
    }


def score_nutrition(nutrition: dict, cfg: Settings | None = None) -> dict:
    """nutrition = output of nip_parser.finalize_nutrition."""
    cfg = cfg or default_settings
    rows = nutrition["rows"]
    out: dict = {"per_serve": None, "per_100g": None, "primary": None, "primary_basis": None, "caveats": [
        "Scores follow the NutriLense methodology document, not the official FSSAI INR.",
        "Weights are heuristic and not clinically validated.",
    ]}
    for col in ("per_serve", "per_100g"):
        vals, notes = gather(rows, col)
        out[col] = score_basis(vals, cfg, notes)
    if out["per_serve"]:
        out["primary"], out["primary_basis"] = out["per_serve"], "per_serve"
    elif out["per_100g"]:
        out["primary"], out["primary_basis"] = out["per_100g"], "per_100g"
        out["caveats"].append("No per-serve values were available, so figures are per 100 g (not what a person eats in one go).")
    return out
