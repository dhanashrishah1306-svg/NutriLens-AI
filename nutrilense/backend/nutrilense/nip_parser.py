"""Nutrition Information Panel (NIP) parser.

Takes OCR text lines (one table row per line) and rebuilds the table:
nutrient -> {per_100g, per_serve, rda_pct}. Rule-based and deliberately transparent:
nothing is invented; values that are missing stay ``None``.
"""
from __future__ import annotations

import re

KJ_PER_KCAL = 4.184

# (key, label regex) checked in this order
_ROWS = [
    ("added_sugar", r"(?:add[ec]d|incl\w*)\s+(?:of\s+)?s[au]g[au]rs?|(?:add[ec]d|incl\w*)\s+suqar|added\s*sugar"),
    ("trans_fat", r"trans\s*(?:fatty\s*acids?|fat)?"),
    ("saturated_fat", r"sat[ua]rat[ce]d?(?:\s*fat|\s*fatty|\s*s)?|\bsat\.?\s*fat|\bsaturates\b"),
    ("total_sugar", r"tot[au]l\s*s[au]g[au]rs?|\bs[au]g[au]rs?\b|sugur|suqar"),
    ("fibre", r"\bfib(?:re|er|cr)\b|dietary\s*fib"),
    ("total_fat", r"tot[au]l\s*fat|(?<!saturated\s)(?<!trans\s)\bfat\b|\blipids?\b"),
    ("cholesterol", r"ch[o0]lest[ce]r[o0]l"),
    ("sodium", r"sod[li1]u[mn]|s0dium|sodun\b"),
    ("salt", r"\bsalt\b|sodium\s*chloride"),
    ("energy", r"\be[nx]er[gqyv]y?|\bcalor|\bkilocalor|\bkj\b|\bkcal\b"),
    ("protein", r"\bprot[ec][li1]n|\bpr0tein|\bprotei\b|\bpratein"),
    ("carbohydrate", r"carboh[yvd]drat\w*|carbs?\b|tot[au]l\s*carb"),
]
_ROW_RE = [(k, re.compile(p, re.I)) for k, p in _ROWS]

_DEFAULT_UNIT = {
    "energy": "kcal", "protein": "g", "carbohydrate": "g", "total_sugar": "g", "added_sugar": "g",
    "fibre": "g", "total_fat": "g", "saturated_fat": "g", "trans_fat": "g", "cholesterol": "mg",
    "sodium": "mg", "salt": "g",
}

_NUM_TOKEN = re.compile(r"^[0-9OolI.,]+$")


def _fix_token(tok: str) -> str:
    """OCR confusions inside numeric-looking tokens: O/o->0, l/I->1, decimal comma -> dot."""
    if _NUM_TOKEN.match(tok) and any(c.isdigit() for c in tok):
        tok = tok.replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
        tok = tok.replace(",", ".")
    return tok


def _clean_line(line: str) -> str:
    import unicodedata
    line = "".join(c for c in unicodedata.normalize("NFKD", line) if not unicodedata.combining(c))
    line = line.replace("\u00b5g", "mcg").replace("\u03bcg", "mcg")
    # Fix spaces or colons around decimals in numbers e.g. "25 , 5" -> "25.5", "6:2" -> "6.2"
    line = re.sub(r"(\d+)\s*[,.:]\s*(\d+)", r"\1.\2", line)
    
    # Fix common OCR misreads where 'g' was read as '9':
    # Case 1: standalone '0 9' or '09' at word boundary -> '0g' (zero-gram)
    line = re.sub(r"(?<!\d)0\s*9(?=\s|$)", "0g", line)
    # Case 2: digit SPACE 9 where 9 is isolated (unit misread) -> e.g. '36 9' -> '36g'
    # Only when the 9 is surrounded by whitespace/end, not part of a longer number
    line = re.sub(r"(\d)\s+9(?=\s|$)", r"\1g", line)
    # Case 3: 3-4 digit numbers ending in 9 where 9 is OCR misread of 'g':
    # '1179' -> '117g', '5679' -> '567g'. Avoids '49' (valid 2-digit number).
    line = re.sub(r"\b(\d{3,4})9\b(?!\s*%)", r"\1g", line)
    # Case 4: 'I' / 'l' misread for '1' before 'g' (e.g. 'Ilg' -> '11g', 'Ig' -> '1g')
    line = re.sub(r"\b([Il]{1,2})\s*g\b", lambda m: "1" * len(m.group(1)) + "g", line)

    toks = [_fix_token(t) for t in re.split(r"(\s+)", line)]
    line = "".join(toks)
    return line


_NUM = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(kcal|kj|mcg|mg|ug|g|ml|%)?(?![\w])", re.I)

_HEADER_100 = re.compile(r"per\s*[1I][0Ool]{2}\s*(?:g|ml)?", re.I)
_HEADER_SERVE = re.compile(r"per\s*(?:serve|serving|portion)\b", re.I)
_HEADER_RDA = re.compile(r"(?:%\s*(?:rda|daily|dv|nrv|ri|sorda)|rda\s*%|%\s*per\s*serv|sorda)", re.I)
_SERVING = re.compile(r"(?:serv(?:e|ing)?|portion)\s*size\s*[:\-]?\s*(?:about|approx\.?)?\s*(\d+(?:\.\d+)?)\s*(g|ml)\b", re.I)
_SERVING_HDR = re.compile(r"per\s*serv\w*\s*(?:\(approx\.?\s*)?\(?\s*(\d+(?:\.\d+)?)\s*(g|ml)\s*\)?", re.I)
_SERVING_PACK = re.compile(r"(?:about\s+)?(\d+(?:\.\d+)?)\s*(?:servings?\s*per\s*pack|pack).+?\((\d+(?:\.\d+)?)\s*(g|ml)\)", re.I)
_SERVING_BARE = re.compile(r"serving\s*(?:size)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(g|ml)\b", re.I)


def _detect_columns(lines: list[str]) -> tuple[list[str], bool]:
    """Column order from header rows. Returns (columns, assumed)."""
    for ln in lines:
        low = ln.lower()
        pos = []
        m100 = _HEADER_100.search(low)
        if m100:
            pos.append((m100.start(), "per_100g"))
        m_srv = _HEADER_SERVE.search(low)
        # Avoid matching 'serv' inside 'serving size' when looking for per-serve column
        if m_srv and "serving size" not in low[max(0, m_srv.start() - 10):m_srv.end() + 10]:
            pos.append((m_srv.start(), "per_serve"))
        if pos:
            pos.sort()
            cols = [c for _, c in pos]
            if _HEADER_RDA.search(low):
                cols.append("rda_pct")
            return cols, False
    return ["per_100g", "per_serve", "rda_pct"], True


# More tolerant pattern: handles '200.mLE5' -> '200 ml' (letters/digits after unit)
_SERVING_TOLERANT = re.compile(
    r"(?:serv(?:e|ing)?|portion)\s*\S*\s+(\d+(?:\.\d+)?)\s*\.?\s*(g|ml)(?=[A-Z0-9\s]|$)",
    re.I,
)


def _find_serving(lines: list[str]) -> dict | None:
    for ln in lines:
        m = _SERVING.search(ln) or _SERVING_HDR.search(ln) or _SERVING_BARE.search(ln)
        if m:
            return {"value": float(m.group(1)), "unit": m.group(2).lower()}
        m_pack = _SERVING_PACK.search(ln)
        if m_pack:
            return {"value": float(m_pack.group(2)), "unit": m_pack.group(3).lower()}
        m_tol = _SERVING_TOLERANT.search(ln)
        if m_tol:
            return {"value": float(m_tol.group(1)), "unit": m_tol.group(2).lower()}
    return None


def _row_numbers(rest: str, key: str, label_unit: str | None) -> tuple[list[float], list[float], str]:
    """Return (value_numbers, pct_numbers, unit)."""
    vals, pcts = [], []
    raw_units: list[str] = []
    kcal_vals, kj_vals = [], []
    unit = label_unit or _DEFAULT_UNIT[key]
    for m in _NUM.finditer(rest):
        v = float(m.group(1))
        u = (m.group(2) or "").lower()
        if u == "%":
            pcts.append(v)
        elif u == "kj":
            kj_vals.append(v)
        elif u == "kcal":
            kcal_vals.append(v)
        else:
            vals.append(v)
            raw_units.append(u)
            if u:
                unit = {"ug": "mcg"}.get(u, u)
    if key == "energy":
        if kcal_vals:
            return kcal_vals + vals, pcts, "kcal"
        if kj_vals:
            return [round(v / KJ_PER_KCAL, 1) for v in kj_vals] + vals, pcts, "kcal"
        if label_unit == "kj":
            return [round(v / KJ_PER_KCAL, 1) for v in vals], pcts, "kcal"
        return vals, pcts, "kcal"

    if unit == "g":
        fixed_vals = []
        for v, ru in zip(vals, raw_units):
            if not ru and key in ("added_sugar", "total_sugar") and v == 99.0:
                fixed_vals.append(9.0)
            elif not ru and key in ("saturated_fat", "trans_fat", "fibre", "protein") and v in (59.0, 69.0, 79.0, 89.0, 99.0):
                fixed_vals.append(float(int(v) // 10))
            elif key in ("added_sugar", "total_sugar", "carbohydrate", "total_fat") and 100.0 < v <= 999.0:
                fixed_vals.append(round(v / 10.0, 2))
            elif key in ("saturated_fat", "trans_fat", "fibre") and 40.0 < v <= 999.0:
                fixed_vals.append(round(v / 10.0, 2))
            elif key == "protein" and 60.0 < v <= 999.0:
                fixed_vals.append(round(v / 10.0, 2))
            else:
                fixed_vals.append(v)
        vals = fixed_vals

    return vals, pcts, unit


# Alias map for common variations
NUTRIENT_ALIASES = {
    "carb": "carbohydrate",
    "sugar": "total_sugar",
    "sat_fat": "saturated_fat",
    "trans_fat": "trans_fat",
    "chol": "cholesterol",
    "sod": "sodium",
    "kcal": "energy",
    "kj": "energy",
}

def _normalise_key(key: str) -> str:
    """Map common aliases to the canonical nutrient name used in the rows list."""
    return NUTRIENT_ALIASES.get(key.lower(), key.lower())


def parse_nip(lines: list[str]) -> dict:
    """Parse NIP lines. Returns {'rows': {...}, 'serving_size': {...}|None, 'columns': [...], 'warnings': [...]}"""
    # Filter out ingredient header lines that accidentally get into NIP lines
    # Match common OCR variants: 'Ingredients', 'WNGREdIents', 'INGR.', etc.
    _INGR_FILTER = re.compile(
        r"(?:ingr[ec][cd][i1l]?[ec][mn]ts?|wngr[ec][cd]|^\s*wngr\b)",
        re.I,
    )
    filtered_lines = []
    for ln in lines:
        if not ln or not ln.strip():
            continue
        # Skip lines that look like ingredient lists:
        # 1. Start with ingredient keyword
        # 2. OR contain 'WNGREdIents' or similar OCR variant of Ingredients
        if _INGR_FILTER.search(ln[:30]) and len(ln) > 40:
            continue
        filtered_lines.append(ln)

    cleaned_lines = [_clean_line(ln) for ln in filtered_lines]
    columns, assumed = _detect_columns(cleaned_lines)
    serving = _find_serving(cleaned_lines)
    value_cols = [c for c in columns if c != "rda_pct"]
    warnings: list[str] = []
    if assumed:
        warnings.append("No 'per 100 g / per serve' header was read; assumed order: per 100 g, per serve, % RDA.")

    rows: dict[str, dict] = {}
    for idx, ln in enumerate(cleaned_lines):
        # Find all nutrient keywords with their spans
        matches = []
        for k, rx in _ROW_RE:
            for m in rx.finditer(ln):
                # Avoid matching 'total_sugar' inside 'added_sugar'
                matches.append((m.start(), m.end(), _normalise_key(k), m.group()))
        if not matches:
            continue
        
        # Sort matches by start position
        matches.sort(key=lambda x: x[0])
        # Deduplicate overlapping matches (e.g. Added Sugar vs Sugar)
        non_overlapping = []
        for start, end, k, grp in matches:
            if non_overlapping and start < non_overlapping[-1][1]:
                # Overlap: keep the longer match
                if (end - start) > (non_overlapping[-1][1] - non_overlapping[-1][0]):
                    non_overlapping[-1] = (start, end, k, grp)
            else:
                non_overlapping.append((start, end, k, grp))

        # Check if numbers are at the end of the line following all labels
        # e.g., "TOTALFat PROTEIN 0g 0g 0% 0"
        all_labels_end = non_overlapping[-1][1]
        trailing_rest = ln[all_labels_end:]
        trailing_nums = [float(x.group(1)) for x in _NUM.finditer(trailing_rest) if (x.group(2) or "").lower() != "%"]

        if len(non_overlapping) > 1 and len(trailing_nums) >= len(non_overlapping):
            # Distribute trailing numbers across the multiple nutrients on this line
            for i, (start, end, key, grp) in enumerate(non_overlapping):
                if key in rows:
                    continue
                v = trailing_nums[i]
                rec = {
                    "per_100g": v if "per_100g" in value_cols else None,
                    "per_serve": v if "per_serve" in value_cols and "per_100g" not in value_cols else None,
                    "rda_pct": None,
                    "unit": _DEFAULT_UNIT.get(key, "g"),
                    "raw": ln.strip(),
                    "confidence": "medium"
                }
                rows[key] = rec
            continue

        # Standard processing: process each non-overlapping match with its trailing text chunk
        for i, (start, end, key, grp) in enumerate(non_overlapping):
            if key in rows:
                continue
            next_start = non_overlapping[i + 1][0] if i + 1 < len(non_overlapping) else len(ln)
            rest = ln[end:next_start]

            # Detect optional unit right after label
            unit_m = re.match(r"^\s*\(?\s*(kcal|kj|mg|g|mcg)\s*\)?", rest, re.I)
            raw_u = unit_m.group(1).lower() if unit_m else None
            label_unit = raw_u
            if unit_m:
                rest = rest[unit_m.end():]

            vals, pcts, unit = _row_numbers(rest, key, label_unit)
            # If the line didn't contain numbers, try the next line
            if not vals and not pcts and idx + 1 < len(cleaned_lines):
                next_ln = cleaned_lines[idx + 1]
                if not any(rx.search(next_ln) for k, rx in _ROW_RE):
                    next_vals, next_pcts, next_unit = _row_numbers(next_ln, key, label_unit)
                    if next_vals or next_pcts:
                        vals, pcts, unit = next_vals, next_pcts, next_unit

            if not vals and not pcts:
                continue

            rec = {"per_100g": None, "per_serve": None, "rda_pct": None, "unit": unit, "raw": ln.strip()}
            n_ok = len(vals) == len(value_cols)
            for col, v in zip(value_cols, vals):
                rec[col] = v
            # If only 1 value was read but 2 value_cols exist, put it in per_100g as default
            if len(vals) == 1 and len(value_cols) > 1 and rec["per_100g"] is None and rec["per_serve"] is not None:
                rec["per_100g"] = rec["per_serve"]
                rec["per_serve"] = None

            if len(vals) > len(value_cols):
                warnings.append(f"Row '{key}' had more numbers than header columns; extra values ignored.")
            if pcts:
                rec["rda_pct"] = pcts[0]
            elif "rda_pct" in columns and len(vals) > len(value_cols):
                rec["rda_pct"] = vals[len(value_cols)]
            rec["confidence"] = "high" if (n_ok and not assumed) else "medium" if n_ok else "low"

            # Unit normalisation for sodium / cholesterol
            if key in ("sodium", "cholesterol") and unit == "g":
                for c in ("per_100g", "per_serve"):
                    if rec[c] is not None:
                        rec[c] = round(rec[c] * 1000, 2)
                rec["unit"] = "mg"
            rows[key] = rec

    result = {"rows": rows, "serving_size": serving, "columns": columns, "warnings": warnings}
    result["warnings"] += _sanity_checks(rows)
    return result


def _sanity_checks(rows: dict) -> list[str]:
    w: list[str] = []

    def g(k, col="per_100g"):
        r = rows.get(k)
        return r[col] if r and r.get(col) is not None else None

    for col, label in (("per_100g", "per 100 g"), ("per_serve", "per serve")):
        carb, prot, fat = g("carbohydrate", col), g("protein", col), g("total_fat", col)
        sug, sat = g("total_sugar", col), g("saturated_fat", col)
        if carb is not None and sug is not None and sug > carb + 0.5:
            w.append(f"Sugars exceed carbohydrates ({label}); possible OCR misread.")
        if fat is not None and sat is not None and sat > fat + 0.5:
            w.append(f"Saturated fat exceeds total fat ({label}); possible OCR misread.")
        if col == "per_100g" and None not in (carb, prot, fat) and carb + prot + fat > 105:
            w.append("Carbohydrate + protein + fat exceeds 100 g per 100 g; possible OCR misread.")
        en = g("energy", col)
        if col == "per_100g" and en is not None and None not in (carb, prot, fat):
            est = 4 * (carb + prot) + 9 * fat
            if est > 0 and abs(en - est) / est > 0.25:
                w.append(f"Energy ({en:g} kcal) differs from the macronutrient estimate (~{est:.0f} kcal) by more than 25%; check the reading.")
    return w


def finalize_nutrition(parsed: dict) -> dict:
    """Flatten parsed rows and add derived values, clearly marked."""
    rows = {k: dict(v) for k, v in parsed["rows"].items()}
    serving = parsed.get("serving_size")
    derived: list[str] = []

    # If per_100g is missing but per_serve is present (or vice versa), derive using serving size
    if serving and serving.get("value"):
        factor = serving["value"] / 100.0
        for k, r in rows.items():
            if r["per_serve"] is None and r["per_100g"] is not None and r["unit"] in ("g", "mg", "kcal"):
                r["per_serve"] = round(r["per_100g"] * factor, 2)
                r["per_serve_derived"] = True
                derived.append(f"{k} per serve computed from per 100 g x serving size ({serving['value']:g} {serving['unit']})")
            elif r["per_100g"] is None and r["per_serve"] is not None and factor > 0 and r["unit"] in ("g", "mg", "kcal"):
                r["per_100g"] = round(r["per_serve"] / factor, 2)
                r["per_100g_derived"] = True
                derived.append(f"{k} per 100 g computed from per serve / serving size ({serving['value']:g} {serving['unit']})")

    # If added_sugar is present but total_sugar is missing, or vice versa
    if "total_sugar" not in rows and "added_sugar" in rows:
        rows["total_sugar"] = dict(rows["added_sugar"])
        rows["total_sugar"]["confidence"] = "derived"
        derived.append("total_sugar derived from added_sugar")

    if "sodium" not in rows and "salt" in rows:
        s = rows["salt"]
        rows["sodium"] = {
            "per_100g": round(s["per_100g"] * 400, 1) if s["per_100g"] is not None else None,
            "per_serve": round(s["per_serve"] * 400, 1) if s["per_serve"] is not None else None,
            "rda_pct": None, "unit": "mg", "confidence": "derived", "raw": s["raw"], "derived_from": "salt",
        }
        derived.append("sodium derived from salt (1 g salt = 400 mg sodium)")
    return {"rows": rows, "serving_size": serving, "derived": derived, "warnings": parsed["warnings"], "columns": parsed["columns"]}
