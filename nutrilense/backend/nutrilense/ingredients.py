"""Ingredient-list analysis: INS additives, hidden sugars, fats, allergens, veg status, NOVA markers."""
from __future__ import annotations

import difflib
import re
from typing import Iterable

from . import knowledge as kb

# --------------------------------------------------------------------------- text helpers

_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = (text or "").replace("\u2019", "'").replace("\u2018", "'").replace("\u00a0", " ")
    return _WS.sub(" ", text).strip()


# Common PaddleOCR / Tesseract confusions on ingredient labels.
_GARBLE_FIXES = (
    (r"\bNGREOIENTS\b", "INGREDIENTS"),
    (r"\bNGREDIENTS\b", "INGREDIENTS"),
    (r"\bI0DISED\b", "IODISED"),
    (r"\bI0DISEO\b", "IODISED"),
    (r"\b1DISED\b", "IODISED"),
    (r"\bSALTRAI[SZ]ING\b", "SALT RAISING"),
    (r"\bRA[SZ]ING\b", "RAISING"),
    (r"\bS0O\b", "500"),
    (r"\bS03\b", "503"),
    (r"\b1SOd\b", "160d"),
    (r"\b72e\b", "472e"),
    (r"\bSTALNS\b", "SOLIDS"),
    (r"\bMARSOLIOS\b", "MARSHMALLOWS"),
    (r"\bFLAVOURING\b", "FLAVOURING"),
    (r"\bFLAVOUR\b", "FLAVOUR"),
    (r"\bUBSTANCES\b", "SUBSTANCES"),
    (r"\bSSIAN\b", "SIAN"),
    (r"\bNG\b", "ING"),
    (r"\bONTAINS\b", "CONTAINS"),
    (r"\bONTIN\b", "CONTIN"),
)


def repair_garble(text: str) -> str:
    """Fix common OCR garbles on ingredient labels before parsing."""
    for pat, repl in _GARBLE_FIXES:
        text = re.sub(pat, repl, text, flags=re.I)
    # Fix INS codes with dot/paren garble: "503().500" -> "503(ii), 500(ii)"
    text = re.sub(r"(\d{3})\s*\(\s*\)\s*[,.]?\s*(\d{3})", r"\1(ii), \2(ii)", text)
    # Fix "500(ii)" split as "500 (ii)" -> "500(ii)"
    text = re.sub(r"(\d{3})\s*\(\s*(ii|i)\s*\)", r"\1(\2)", text, flags=re.I)
    # Collapse duplicated adjacent words from OCR overlap: "SUGAR SUGAR" -> "SUGAR"
    text = re.sub(r"\b(\w+)\s+\1\b", r"\1", text, flags=re.I)
    return text


def _term_regex(term: str) -> re.Pattern:
    return re.compile(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])")


def find_terms(text: str, terms: Iterable[str]) -> list[str]:
    """Return terms found as whole words/phrases in ``text`` (case-insensitive)."""
    low = text.lower()
    found = []
    for t in terms:
        if _term_regex(t.lower()).search(low):
            found.append(t)
    return found


_TAIL = re.compile(
    r"(?:(?<=\.)|(?<=\))|(?<=\s))\s*(?:(?<=\.)\s*)?"
    r"(?=(?:allergen\s+information|allergy\s+advice|manufactured|marketed|packed|best\s+before|net\s+(?:wt|weight|quantity))\b)",
    re.I,
)


def split_ingredients(text: str) -> list[str]:
    """Split on top-level commas/semicolons (commas inside brackets stay together).

    Also handles OCR-dropped commas after closing brackets when followed by a
    capitalized ingredient word, and tolerates mismatched '{'/'}' brackets.
    """
    text = normalize(text)
    text = re.sub(r"^\s*(?:in|h|1|l)gr[ec][cd][i1l]?[ec][mn]ts?\s*[:\-]?\s*", "", text, flags=re.I)
    # cut trailing sentences that are not ingredients (allergen statements, manufacturer text, ...)
    text = _TAIL.split(text, maxsplit=1)[0]
    # Normalize curly braces to parentheses (common OCR substitution)
    text = text.replace("{", "(").replace("}", ")")
    # Insert a comma when a closing parenthesis/bracket is immediately followed by a new capitalized ingredient
    text = re.sub(r"([)\]])\s+(?=[A-Z][a-z]{2,})", r"\1, ", text)

    items, depth, buf = [], 0, []
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch in ",;" and depth == 0:
            piece = "".join(buf).strip(" .")
            if piece:
                items.append(piece)
            buf = []
        else:
            buf.append(ch)
    piece = "".join(buf).strip(" .")
    if piece:
        # If an unclosed '(' prevented splitting the tail, split on commas outside any complete '(...)'
        if depth > 0 and "," in piece:
            for sub in re.split(r",\s*(?![^()]*\))", piece):
                sub = sub.strip(" .")
                if sub:
                    items.append(sub)
        else:
            items.append(piece)
    return items


_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def declared_percentage(item: str) -> float | None:
    m = _PCT.search(item)
    return float(m.group(1)) if m else None


# --------------------------------------------------------------------------- INS additives

_ROMAN = r"(?:\((?:i{1,3}|iv|v|vi{0,3}|ix|x)\))"
_CODE = r"\d{3,4}[a-z]?" + _ROMAN + "?"
_INS_GROUP = re.compile(
    r"\b(?:INS|1NS|LNS|IS|1S)\s*[:.\-]?\s*((?:%s)(?:\s*(?:,|&|/|and|or)\s*(?:%s))*)" % (_CODE, _CODE), re.I
)
_E_CODE = re.compile(r"\bE\s?[-–]?\s*(\d{3,4}[a-z]?" + _ROMAN + r"?)\b", re.I)
_CLASS_LIST = re.compile(
    r"(?:colou?rs?|preservatives?|antioxidants?|emulsifiers?|stabili[sz]ers?|thickeners?|"
    r"acidity\s+regulators?|raising\s+agents?|flavour\s+enhancers?|sweeteners?|anticaking\s+agents?|"
    r"humectants?|glazing\s+agents?)\s*\(\s*((?:%s)(?:\s*[,&/.]\s*(?:%s))*)\s*\)" % (_CODE, _CODE),
    re.I,
)
_SPLIT_CODES = re.compile(r"\s+|[,/&]|\b(?:and|or)\b", re.I)
# Codes written inside parentheses without a class/INS/E prefix (e.g. "(330)", "(150d)").
# Restricted to 3-4 digit codes so percentages like "(68%)" and quantities like "(100 g)" are not matched.
_PAREN_CODE = re.compile(r"\(\s*(\d{3,4}[a-z]?)\s*\)")
# Parenthesized groups whose content is *only* codes and separators, so multiple
# space/comma-separated codes are recovered (e.g. "SWEETENERS(955 950)") while
# non-code parenthesized text like "(100 g)" or "(Refined Sugar)" is ignored.
_PAREN_CODES_ONLY = re.compile(
    r"\(\s*"
    r"\d{3,4}[a-z]?(?:\([ivx]+\))?"
    r"(?:\s*[,\s/&]\s*\d{3,4}[a-z]?(?:\([ivx]+\))?)*"
    r"\s*\)",
    re.I,
)

_NAME_TO_INS_CACHE: dict[str, str] | None = None
_NAME_SINGLE_CACHE: list[str] | None = None
_NAME_MULTI_CACHE: list[str] | None = None


def _get_name_to_ins() -> dict[str, str]:
    global _NAME_TO_INS_CACHE, _NAME_SINGLE_CACHE, _NAME_MULTI_CACHE
    if _NAME_TO_INS_CACHE is not None and _NAME_SINGLE_CACHE is not None:
        return _NAME_TO_INS_CACHE
    mapping = {}
    try:
        db = kb.ins_db()
        for code, entry in db.items():
            name = entry.get("name", "")
            clean = re.sub(r"\(.*?\)", "", name).strip().lower()
            parts = [p.strip() for p in clean.split("/")] if "/" in clean else [clean]
            for p in parts:
                if len(p) >= 4 and p not in ("preservative", "emulsifier", "acidity regulator", "colour", "color"):
                    mapping[p] = code
            aliases = re.findall(r"\(([A-Za-z0-9\-\s]{2,15})\)", name)
            for a in aliases:
                a = a.strip().lower()
                if len(a) >= 3 and not a.startswith("vitamin"):
                    mapping[a] = code
    except Exception:
        pass
    mapping.update({
        "soy lecithin": "322",
        "soya lecithin": "322",
        "lecithin": "322",
        "baking soda": "500(ii)",
        "baking powder": "500(ii)",
        "msg": "621",
        "tbhq": "319",
        "citric acid": "330",
        "sodium benzoate": "211",
        "potassium sorbate": "202",
        "tartrazine": "102",
        "curcumin": "100",
        "sunset yellow": "110",
        "carmoisine": "122",
        "sucralose": "955",
        "aspartame": "951",
        "acesulfame potassium": "950",
        "acesulfame k": "950",
        "guar gum": "412",
        "xanthan gum": "415",
        "pectin": "440",
        "phosphoric acid": "338",
        "sodium citrate": "331",
        "sodium citrates": "331",
        "carrageenan": "407",
        "carrageenan": "407",
        "agar": "406",
        "gum arabic": "414",
        "acacia gum": "414",
        "tragacanth": "413",
        "karaya gum": "416",
        "sodium alginate": "401",
        "propylene glycol": "1520",
        "glycerin": "422",
        "glycerol": "422",
        "sorbitol": "420",
        "mannitol": "421",
        "xylitol": "967",
        "maltitol": "965",
        "isomalt": "953",
        "erythritol": "968",
        "saccharin": "954",
        "cyclamate": "952",
        "stevia": "960",
        "thaumatin": "957",
        "neotame": "961",
        "advantame": "969",
        "annatto": "160b",
        "paprika": "160c",
        "turmeric": "100",
        "caramel": "150",
        "sodium carbonate": "500",
        "potassium carbonate": "501",
        "ammonium carbonate": "503",
        "calcium carbonate": "170",
        "sodium bicarbonate": "500(ii)",
        "potassium bicarbonate": "501(ii)",
        "ammonium bicarbonate": "503(ii)",
        "calcium phosphate": "341",
        "sodium phosphate": "339",
        "potassium phosphate": "340",
        "magnesium phosphate": "343",
        "sodium sulfate": "514",
        "sodium sulfite": "221",
        "sodium metabisulfite": "223",
        "potassium metabisulfite": "224",
        "calcium sulfite": "226",
        "hydrogen peroxide": "1445",
        "azodicarbonamide": "927a",
        "ascorbic acid": "300",
        "sodium ascorbate": "301",
        "calcium ascorbate": "302",
        "tocopherol": "307",
        "citric acid": "330",
        "malic acid": "296",
        "tartaric acid": "334",
        "lactic acid": "270",
        "acetic acid": "260",
        "sodium acetate": "262",
        "potassium acetate": "261",
        "calcium acetate": "263",
        "sodium lactate": "325",
        "potassium lactate": "326",
        "calcium lactate": "327",
        "sodium adipate": "356",
        "potassium adipate": "357",
        "sodium fumarate": "365",
        "sodium succinate": "358",
        "sodium malate": "350",
        "calcium malate": "352",
    })
    _NAME_TO_INS_CACHE = mapping
    single = sorted([n for n in mapping if " " not in n and len(n) >= 5], key=len, reverse=True)
    multi = sorted([n for n in mapping if " " in n and len(n) >= 7], key=len, reverse=True)
    _NAME_SINGLE_CACHE = single
    _NAME_MULTI_CACHE = multi
    return mapping


def _canon(code: str) -> str:
    code = code.strip().lower().replace(" ", "")
    return code


def _repair_code_token(tok: str) -> str:
    """Repair common OCR digit/letter confusions in code-shaped tokens.

    Only O/o -> 0 and l/I -> 1 are applied, and only when the token looks like a
    code containing at least one real digit. The result must still pass the
    _CODE validation, so random repairs cannot become false positives.
    """
    t = tok.strip()
    if not re.fullmatch(r"[0-9OolIl]{3,4}[a-z]?(?:\([ivx]+\))?", t, re.I):
        return t
    if not any(c.isdigit() for c in t):
        return t
    return t.translate(str.maketrans("OolI", "0011"))


def extract_ins_codes(text: str) -> list[str]:
    """Find INS/E-number codes and chemical additive names in text. Returns canonical, de-duplicated codes in order."""
    text = normalize(text)
    # common OCR confusion right after "INS": O/o -> 0, l/I -> 1 (only when the token has a real digit)
    def _fix(m: re.Match) -> str:
        digits = m.group(2)
        if not any(c.isdigit() for c in digits):
            return m.group(0)
        return m.group(1) + digits.translate(str.maketrans("OolI", "0011"))
    text = re.sub(r"(\b(?:INS|1NS|LNS|IS|1S)\s*[:.\-]?\s*)([0-9OolI]{3,4})(?=[a-z(\s,)&/.]|$)", _fix, text, flags=re.I)

    seen, out = set(), []

    def add(raw: str):
        for part in _SPLIT_CODES.split(raw):
            part = _repair_code_token(part)
            part = _canon(part)
            if part and re.fullmatch(_CODE, part, re.I) and part not in seen:
                seen.add(part)
                out.append(part)

    for m in _INS_GROUP.finditer(text):
        add(m.group(1))
    for m in _CLASS_LIST.finditer(text):
        add(m.group(1))
    for m in _E_CODE.finditer(text):
        add(m.group(1))
    for m in _PAREN_CODE.finditer(text):
        add(m.group(1))
    for m in _PAREN_CODES_ONLY.finditer(text):
        # group(0) is the full "(...)"; split the inner codes on separators/whitespace.
        inner = m.group(0)[1:-1]
        for part in _SPLIT_CODES.split(inner):
            add(part)

    return out


def _infer_class(num: int) -> str:
    if 100 <= num <= 199:
        return "colour"
    if 200 <= num <= 299:
        return "preservative / acidity regulator"
    if 300 <= num <= 399:
        return "antioxidant / acidity regulator"
    if 400 <= num <= 499:
        return "thickener / emulsifier / stabiliser"
    if 500 <= num <= 599:
        return "acidity regulator / anticaking agent"
    if 600 <= num <= 699:
        return "flavour enhancer"
    if 900 <= num <= 999:
        return "glazing / sweetener / other"
    if 1000 <= num <= 1599:
        return "other (modified starch, etc.)"
    return "other"


def resolve_ins(code: str) -> dict:
    """Look up an INS code. Unknown codes are reported honestly as not in the local database."""
    db = kb.ins_db()
    c = _canon(code)
    base = re.sub(_ROMAN + "$", "", c)  # strip roman numeral suffix for canonical code
    candidates = [c, base]
    for cand in candidates:
        if cand in db:
            d = dict(db[cand])
            d["known"] = True
            d["queried"] = c
            d["code"] = base  # canonical code without roman numeral
            return d
    num_match = re.match(r"\d+", c)
    num = int(num_match.group(0)) if num_match else 0
    return {
        "code": base, "queried": c, "name": f"INS {c}", "class": _infer_class(num),
        "flag": "info", "source": None, "known": False,
        "note": "Not in the NutriLense local additive list. Class is inferred from the INS number range only.",
    }


def analyse_additives(text: str) -> list[dict]:
    return [resolve_ins(c) for c in extract_ins_codes(text)]


# --------------------------------------------------------------------------- composition flags

def analyse_sugars(items: list[str]) -> dict:
    terms = kb.sugar_terms()
    hits, positions = [], {}
    for idx, item in enumerate(items):
        for t in find_terms(item, terms):
            # skip shorter terms already covered by a longer matched phrase in the same item
            if any(t != o and t in o for o in positions.get(idx, [])):
                continue
            positions.setdefault(idx, []).append(t)
    for idx, ts in positions.items():
        for t in ts:
            hits.append({"term": t, "position": idx + 1})
    # drop plain "sugar" if a more specific phrase from same position includes it
    hits = [h for h in hits if not any(h["term"] != o["term"] and h["position"] == o["position"] and h["term"] in o["term"] for o in hits)]
    distinct = sorted({h["term"] for h in hits})
    return {
        "hits": hits,
        "distinct_terms": distinct,
        "distinct_count": len(distinct),
        "in_first_three": any(h["position"] <= 3 for h in hits),
    }


def analyse_fats(items: list[str]) -> list[dict]:
    out = []
    for key, grp in kb.fat_groups().items():
        found = []
        for idx, item in enumerate(items):
            for t in find_terms(item, grp["terms"]):
                found.append({"term": t, "position": idx + 1})
        if found:
            out.append({"group": key, "label": grp["label"], "level": grp["level"], "hits": found})
    return out


_MAY_CONTAIN = re.compile(r"may\s+contain(?:\s+traces\s+of)?\s*[:\-]?\s*([^.]*)", re.I)
_CONTAINS = re.compile(r"\bcontains?\s*(?:permitted\s+)?(?:natural\s+|synthetic\s+)?(?:colou?rs?|flavou?rs?|[a-z ]*)?\s*[:\-]?\s*([^.]*)", re.I)


def analyse_allergens(ingredients_text: str, extra_text: str = "", items: list[str] | None = None) -> dict:
    """Allergen groups in the ingredient list, 'Contains ...' statements,
    and 'May contain ...' statements."""
    terms = kb.allergen_terms()
    full = normalize(ingredients_text + ". " + extra_text)
    may_text = " ".join(m.group(1) for m in _MAY_CONTAIN.finditer(full))
    contains_text = " ".join(m.group(1) for m in _CONTAINS.finditer(full))
    # remove the 'may contain ...' sentence from what we treat as declared ingredients
    declared = _MAY_CONTAIN.sub(" ", full)
    contains, may = {}, {}
    for group, ts in terms.items():
        d = find_terms(declared, ts)
        if d:
            contains[group] = d
        c = find_terms(contains_text, ts)
        if c:
            contains.setdefault(group, []).extend(c)
        m = find_terms(may_text, ts)
        if m:
            may[group] = m
    # Backup: check each individual ingredient item for allergen terms.
    # Catches cases where full-text search misses due to garbling/formatting.
    if items:
        for it in items:
            it_low = normalize(it).lower()
            for group, ts in terms.items():
                if find_terms(it_low, ts):
                    contains.setdefault(group, [])
                    if it not in contains[group]:
                        contains[group].append(it)
    return {"contains": contains, "may_contain": may}


def analyse_veg(ingredients_text: str, additives: list[dict]) -> dict:
    animal = kb.animal_terms()
    low = normalize(ingredients_text)
    non_veg = find_terms(low, animal["non_veg_terms"])
    egg = find_terms(low, animal["egg_terms"])
    dairy_vegan = find_terms(low, animal["non_vegan_dairy_terms"])
    ins_animal = [a["code"] for a in additives if a.get("source") == "animal"]
    ins_maybe = [a["code"] for a in additives if a.get("source") == "may_be_animal"]
    return {
        "non_veg_terms": non_veg + [f"INS {c}" for c in ins_animal if f"INS {c}" not in non_veg],
        "egg_terms": egg,
        "non_vegan_terms": sorted(set(dairy_vegan + [f"INS {c}" for c in ins_animal])),
        "uncertain_source_ins": ins_maybe,
    }


def analyse_nova(items_text: str, additives: list[dict]) -> dict:
    markers = find_terms(items_text, kb.nova_markers())
    cls_markers = sorted({a["class"] for a in additives if a["class"] in {
        "colour", "sweetener", "flavour enhancer", "emulsifier", "modified starch", "stabiliser", "thickener"}})
    all_markers = sorted(set(markers) | set(cls_markers))
    return {
        "likely_nova4": bool(all_markers),
        "markers": all_markers,
        "method": "Marker heuristic: any industrial-use ingredient or additive class suggests NOVA group 4. Not a formal classification.",
    }


def check_logo_consistency(logo: str | None, veg: dict) -> dict:
    animal_hits = veg["non_veg_terms"] + veg["egg_terms"]
    if logo is None:
        return {"status": "logo_not_detected", "message": "No FSSAI veg / non-veg logo was detected, so no cross-check was made."}
    if logo == "veg" and animal_hits:
        return {"status": "mismatch", "message": "Green (vegetarian) logo detected, but the ingredient list mentions: " + ", ".join(sorted(set(animal_hits))) + ". Check the pack."}
    if logo == "non_veg" and not animal_hits:
        return {"status": "consistent_or_unclear", "message": "Brown (non-vegetarian) logo detected; no animal ingredient was found in the text that was read."}
    return {"status": "consistent", "message": "Logo and ingredient text do not contradict each other."}


_UNCERTAIN_ALLERGEN_TERMS = (
    "spices", "condiments", "seasoning", "flavour", "flavouring", "flavor", "flavoring",
    "emulsifier", "lecithin", "stabiliser", "stabilizer", "thickener",
    "modified starch", "starch", "maltodextrin", "hydrolysed", "hydrolyzed",
    "may contain", "traces",
)


def _normalize_variant_key(item_text: str) -> str:
    """Normalise an extracted ingredient for exact lookup without merging or guessing."""
    s = normalize(item_text).lower()
    # Remove declared percentages like "(68%)" or "68%"
    s = re.sub(r"\(?\s*\d+(?:\.\d+)?\s*%\s*\)?", " ", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return _WS.sub(" ", s).strip()


def map_ingredient_name(item_text: str) -> tuple[str | None, bool]:
    """Return (simplified_name, is_ambiguous) from the reference variant dataset.

    Returns ``(None, ...)`` when no reliable unambiguous mapping exists so the
    original extracted text is kept unchanged.
    """
    reliable, ambiguous = kb.ingredient_variants()
    if not reliable and not ambiguous:
        return None, False
    candidates = [
        _normalize_variant_key(item_text),
        _normalize_variant_key(re.sub(r"\([^)]*\)", " ", item_text)),
    ]
    for key in candidates:
        if not key:
            continue
        if key in ambiguous:
            return None, True
        if key in reliable:
            return reliable[key], False
    return None, False


def _is_garbled_item(text: str) -> bool:
    """Detect OCR-corrupted ingredient tokens that cannot be reliably classified."""
    s = (text or "").strip()
    if sum(c.isalpha() for c in s) < 3:
        return True
    tokens = [t.strip(".,;:()[]{}") for t in s.split() if t.strip(".,;:()[]{}")]
    if not tokens:
        return True
    # Tokens mixing digits and letters/symbols (e.g. '3il5oK', 'S74UOa@LULE', '3wupeuioaig')
    # excluding valid units/INS codes like '950', '150d', '500(ii)', '100g', '68%'
    garbled = 0
    for tok in tokens:
        if re.fullmatch(r"(?:ins|e)?\d{1,4}[a-z]?(?:\([ivx]+\))?(?:%|g|mg|ml)?", tok, re.I):
            continue
        has_alpha = any(c.isalpha() for c in tok)
        has_digit_or_sym = any(c.isdigit() or c in "@#$%^&*_=+~`|\\" for c in tok)
        if has_alpha and has_digit_or_sym:
            garbled += 1
    return garbled >= max(1, len(tokens) // 2)


def classify_ingredient_allergen(
    item_text: str,
    simplified_name: str | None = None,
    is_ambiguous: bool = False,
) -> tuple[str, list[str]]:
    """Classify a single ingredient against the verified allergen list.

    Returns ``(status, matched_groups)`` where status is one of:
    ``"Allergen"``, ``"Uncertain"``, ``"Unable to determine"``, or
    ``"Not identified as an allergen"``.
    """
    terms = kb.allergen_terms()
    check_text = item_text if not simplified_name else f"{item_text} {simplified_name}"
    matched_groups: list[str] = []
    for group, ts in terms.items():
        if find_terms(check_text, ts):
            matched_groups.append(group)
    if matched_groups:
        return "Allergen", sorted(matched_groups)
    if _is_garbled_item(item_text):
        return "Unable to determine", []
    if is_ambiguous or find_terms(check_text, _UNCERTAIN_ALLERGEN_TERMS):
        return "Uncertain", []
    return "Not identified as an allergen", []


def analyse_ingredients(ingredients_text: str, extra_text: str = "") -> dict:
    ingredients_text = repair_garble(normalize(ingredients_text))
    items = split_ingredients(ingredients_text)
    additives = analyse_additives(ingredients_text + " " + repair_garble(normalize(extra_text)))
    enriched_items = []
    for i, t in enumerate(items):
        simplified, is_ambiguous = map_ingredient_name(t)
        allergen_status, allergen_groups = classify_ingredient_allergen(t, simplified, is_ambiguous)
        enriched_items.append({
            "position": i + 1,
            "text": t,
            "original_text": t,
            "simplified_name": simplified,
            "allergen_status": allergen_status,
            "allergen_groups": allergen_groups,
            "declared_pct": declared_percentage(t),
        })
    allergens = analyse_allergens(ingredients_text, extra_text, items=items)
    if allergens["contains"]:
        allergens["status"] = "Allergen detected"
    elif not enriched_items or any(it["allergen_status"] == "Unable to determine" for it in enriched_items):
        allergens["status"] = "Unable to determine"
    elif any(it["allergen_status"] == "Uncertain" for it in enriched_items) or allergens["may_contain"]:
        allergens["status"] = "Uncertain"
    else:
        allergens["status"] = "Not identified as an allergen"
    return {
        "raw": ingredients_text,
        "items": enriched_items,
        "additives": additives,
        "sugars": analyse_sugars(items),
        "fats": analyse_fats(items),
        "allergens": allergens,
        "veg": analyse_veg(ingredients_text, additives),
        "nova": analyse_nova(ingredients_text.lower(), additives),
    }
