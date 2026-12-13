"""Stage 2: region-of-interest handling.

Two modes:
 * YOLO mode  - if ultralytics is installed AND a trained weights file exists (see scripts/train_roi.py),
                it detects ROI_NIP / ROI_ING / ROI_LOGO / ROI_CODE boxes. No weights are shipped.
 * Text mode  - default: run OCR on the whole image, then split lines into NIP / ingredient / other blocks
                using section keywords. Works on pasted text too.

Also contains an experimental colour/shape detector for the FSSAI vegetarian (green) and
non-vegetarian (brown) marks.
"""
from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np

ROI_CLASSES = ["ROI_NIP", "ROI_ING", "ROI_LOGO", "ROI_CODE"]

# --------------------------------------------------------------------------- text-mode segmentation

_ING_START = re.compile(
    r"(?:\b|(?<=[^a-z]))(?:(?:in|h|1|l)gr[ec][cd][i1l]?[ec][mn]ts?|ingred\w*|ingredlents?|ingredient\s*list)\b\s*[:\-]?",
    re.I,
)
_NIP_START = re.compile(
    r"(?:\b|(?<=[^a-z]))(?:nutr[i1l!][ti1l!]?[i1l!]?[o0]n(?:al)?\s*(?:[i1l!]nf[o0]|facts?|values?|informat[i1l!][o0]n)?|"
    r"nutr[i1l!]t[i1l!]ve\s*values?|appr[o0]x\.?\s*(?:values?|nutr)?|typ[i1l!]cal\s*values?|"
    r"per\s*100\s*(?:g|ml)|n\s*u\s*t\s*r\s*i\s*t\s*i\s*o\s*n)\b",
    re.I,
)
_NUTRIENT_WORD = re.compile(
    r"\b(ener[gqyv]y?|calor\w*|prot[ec][li1]n|carboh[yv]drat\w*|carbs?|s[au]g[au]rs?|sugur|"
    r"fat|saturated|trans|sod[li1]u[mn]|s0dium|cholesterol|fib(?:re|er|cr)|salt)\b",
    re.I,
)
_END_ING = re.compile(
    r"\b(nutrition(?:al)?\s+(?:information|facts|value)|manufactured|marketed|packed|best\s+before|use\s+by|"
    r"net\s+(?:wt|weight|quantity)|storage|store\s+in|customer\s+care|fssai|mrp|batch|veg(?:etarian)?\s+logo|per\s+100\s*g)\b",
    re.I,
)

# Ingredient-content heuristics: used when no "ingredients" header is detected.
_ING_WORD = re.compile(
    r"\b(sugar|salt|oil|fat|flour|milk|wheat|rice|starch|glucose|syrup|acid|gum|lecithin|"
    r"powder|extract|flavour|flavor|color|colour|preservative|emulsifier|stabiliser|stabilizer|"
    r"ins\s*\d|e\s*\d{3}|vitamin|mineral|antioxidant|acidity|raising|thickener|glazing|humectant|"
    r"sweetener|molasses|jaggery|honey|butter|ghee|cream|curd|paneer|cheese|whey|casein|"
    r"groundnut|peanut|sesame|soy|soya|tofu|egg|albumin|fish|prawn|shrimp|crab|almond|cashew|"
    r"walnut|mustard|sulphite|sulfite|celery|lupin|mollusc|mollusk|lactose|maltodextrin|"
    r"dextrose|fructose|sucrose|fructose|maltose|sorbitol|xylitol|maltitol|isomalt|mannitol|"
    r"erythritol|aspartame|sucralose|saccharin|acesulfame|cyclamate|stevia|thaumatin|"
    r"carrageenan|agar|pectin|guar|xanthan|cellulose|gelatin|gelatine|caramel|annatto|"
    r"curcumin|turmeric|paprika|saffron|cumin|coriander|cardamom|clove|cinnamon|pepper|"
    r"ginger|garlic|onion|chilli|chili|fenugreek|asafoetida|hing|tamarind|jaggery|"
    r"refined|hydrogenated|palm|vegetable|sunflower|groundnut|sesame|mustard|soybean|"
    r"canola|rapeseed|olive|coconut|rice\s*bran|cottonseed|safflower|groundnut\s*oil|"
    r"vanilla|cocoa|chocolate|coffee|tea|fruit|vegetable|spice|herb|yeast|enzyme|culture|"
    r"water|aqua|brine|vinegar|citric|ascorbic|tocopherol|lecithin|mono\|diglyceride|"
    r"sorbate|benzoate|sulphite|nitrate|nitrite|phosphoric|phosphoric|sodium|potassium|"
    r"calcium|magnesium|zinc|iron|copper|iodine|selenium|chromium|manganese|molybdenum|"
    r"fluoride|chloride|silicate|carbonate|bicarbonate|sulfate|chloride|hydroxide|oxide|"
    r"silicon|titanium|aluminium|tin|silver|gold|bentonite|kaolin|talc|starch|modified\s*starch|"
    r"acetylated|oxidized|hydrolysed|hydrolyzed|protein|isolate|concentrate|albumin|"
    r"caseinate|whey\s*protein|soy\s*protein|pea\s*protein|rice\s*protein|wheat\s*protein|"
    r"gluten|vital\s*wheat|textured|soya\s*chunks|soya\s*granules|textured\s*vegetable\s*protein|"
    r"tsp|tbsp|cup|ml|g|gm|kg|mg|%|percent|per\s*100|contains|may\s*contain|traces?\s*of|allergen\s*advice)\b",
    re.I,
)

_NOT_NIP = re.compile(r"fssai|lic\.?\s*no|\bbatch\b|\bmrp\b|best\s+before|barcode|customer\s+care|manufactured", re.I)


def _looks_like_ingredient_line(line: str) -> bool:
    """Heuristic: does this line look like it belongs in an ingredient list?"""
    l = line.strip()
    if not l:
        return False
    # Ingredient lines typically have commas, %, or INS/E numbers, or known ingredient words
    if re.search(r",\s", l) or re.search(r"\d+(?:\.\d+)?\s*%", l) or re.search(r"\b(?:INS|E\s*-?\s*)\d{3,4}[a-z]?\b", l, re.I):
        return True
    if _ING_WORD.search(l):
        return True
    return False


def segment_lines(lines: list[str]) -> dict:
    """Split OCR lines into ingredient text, NIP lines and the rest."""
    ing_idx = next((i for i, l in enumerate(lines) if _ING_START.search(l)), None)

    # Fallback: if no "ingredients" header found, scan for ingredient-like lines.
    if ing_idx is None:
        for i, l in enumerate(lines):
            if _looks_like_ingredient_line(l) and not _NIP_START.search(l) and not _NOT_NIP.search(l):
                ing_idx = i
                break

    ing_lines: list[str] = []
    if ing_idx is not None:
        first = _ING_START.split(lines[ing_idx], maxsplit=1)
        ing_lines.append(first[-1].strip() if len(first) > 1 else lines[ing_idx].strip())
        for l in lines[ing_idx + 1:]:
            if _END_ING.search(l):
                break
            ing_lines.append(l)

    # NIP: from the first NIP header (or first nutrient row) through nutrient/number rows
    nip_lines: list[str] = []
    start = next((i for i, l in enumerate(lines) if _NIP_START.search(l)), None)
    if start is None:
        start = next((i for i, l in enumerate(lines) if _NUTRIENT_WORD.search(l) and re.search(r"\d", l)), None)
    if start is None:
        start = next((i for i, l in enumerate(lines) if _NUTRIENT_WORD.search(l)), None)

    if start is not None:
        gap = 0
        nip_lines.append(lines[start])
        for l in lines[start + 1:]:
            if _NOT_NIP.search(l):
                break
            is_nutrient = bool(_NUTRIENT_WORD.search(l))
            is_header_or_num = bool(
                re.search(r"per\s*(100|serv)|serving|rda|approx|typical", l, re.I)
                or re.fullmatch(r"[\d\s.,%gmkcalkj/:\-]+", l.strip(), re.I)
                or len(re.findall(r"\d+(?:\.\d+)?", l)) >= 1
            )
            if is_nutrient or is_header_or_num:
                nip_lines.append(l)
                gap = 0
            else:
                gap += 1
                if gap >= 4:
                    has_future_nutrient = any(_NUTRIENT_WORD.search(fut) for fut in lines[lines.index(l) + 1:lines.index(l) + 4])
                    if not has_future_nutrient:
                        break

    # If NIP lines is still empty or very small, but lines in the image contain nutrient words, collect them all
    if len(nip_lines) < 2:
        candidate_nip = [
            l for l in lines
            if (_NUTRIENT_WORD.search(l) or re.search(r"per\s*100|serving|approx", l, re.I))
            and not _NOT_NIP.search(l)
        ]
        if candidate_nip:
            nip_lines = candidate_nip

    nip_set = set(nip_lines)
    ing_text = " ".join(x for x in ing_lines if x).strip()
    other = [l for l in lines if l not in nip_set and l not in ing_lines]
    return {"ingredients_text": ing_text, "nip_lines": nip_lines, "other": other}


# --------------------------------------------------------------------------- YOLO mode (optional)

class YoloRoi:
    def __init__(self, weights: Path):
        from ultralytics import YOLO  # optional dependency
        self.model = YOLO(str(weights))

    def detect(self, img: np.ndarray, conf: float = 0.25) -> list[dict]:
        res = self.model.predict(img, conf=conf, verbose=False)[0]
        out = []
        for b in res.boxes:
            cls = res.names[int(b.cls)]
            x1, y1, x2, y2 = [float(v) for v in b.xyxy[0]]
            out.append({"cls": cls, "conf": float(b.conf), "box": (x1, y1, x2, y2)})
        return out


_yolo_cache: dict = {}


def load_yolo(weights: Path):
    """Return a YoloRoi or None when weights/ultralytics are unavailable.
    Caches the loaded model to avoid repeated loading.
    """
    key = str(weights)
    if key in _yolo_cache:
        print("[YOLO] Reusing cached YOLO model")
        return _yolo_cache[key]
    print("[YOLO] Loading YOLO model from", weights)
    inst = None
    if Path(weights).is_file():
        try:
            inst = YoloRoi(weights)
        except Exception as e:
            print("[YOLO] Failed to load YOLO model:", e)
            inst = None
    _yolo_cache[key] = inst
    return inst


def crop(img: np.ndarray, box: tuple, pad: int = 8) -> np.ndarray:
    h, w = img.shape[:2]
    x1, y1, x2, y2 = box
    return img[max(0, int(y1) - pad):min(h, int(y2) + pad), max(0, int(x1) - pad):min(w, int(x2) + pad)]


# --------------------------------------------------------------------------- FSSAI mark detector (experimental)

def _band_cov(mask: np.ndarray, cx: float, cy: float, half: float, thick: float, side: str) -> float:
    h, w = mask.shape
    t = max(1, int(thick))
    span = int(half * 0.8)
    if side in ("top", "bottom"):
        y = int(cy - half) if side == "top" else int(cy + half)
        x1, x2 = int(cx - span), int(cx + span)
        y1, y2 = y - t, y + t
    else:
        x = int(cx - half) if side == "left" else int(cx + half)
        y1, y2 = int(cy - span), int(cy + span)
        x1, x2 = x - t, x + t
    x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return 0.0
    band = mask[y1:y2, x1:x2] > 0
    # fraction of positions along the side where the outline is present (independent of line thickness)
    return float(band.any(axis=0).mean() if side in ("top", "bottom") else band.any(axis=1).mean())


def detect_fssai_mark(img: np.ndarray) -> dict:
    """Find a filled circle inside a square outline, coloured green (veg) or brown (non-veg).

    EXPERIMENTAL colour/shape heuristic, not the YOLOv8 logo detector from the methodology document.
    Returns {"detected": "veg"|"non_veg"|None, "confidence": float, "method": ...}.
    """
    h, w = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    masks = {
        "veg": cv2.inRange(hsv, (40, 70, 50), (90, 255, 255)),
        "non_veg": cv2.inRange(hsv, (0, 90, 40), (22, 255, 220)) | cv2.inRange(hsv, (170, 90, 40), (179, 255, 220)),
    }
    best = {"detected": None, "confidence": 0.0, "method": "colour/shape heuristic (experimental)"}
    img_area = h * w
    for kind, m in masks.items():
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        # RETR_LIST so the inner filled circle is found even though it sits inside the square outline
        cnts, _ = cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            area = cv2.contourArea(c)
            if not (0.00005 * img_area < area < 0.01 * img_area):
                continue
            (cx, cy), r = cv2.minEnclosingCircle(c)
            if r <= 0 or area / (np.pi * r * r) < 0.82:   # a disc fills ~0.9+ of its enclosing circle, a square only ~0.64
                continue
            d = 2 * r
            # the square outline sits roughly 0.8-1.2 circle-diameters from the circle centre
            best_half, score = None, 0.0
            for factor in (0.8, 0.85, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2, 1.3):
                half = factor * d
                cov = min(_band_cov(m, cx, cy, half, 0.13 * d, s) for s in ("top", "bottom", "left", "right"))
                if cov > score:
                    best_half, score = half, cov
            if score > 0.70 and score > best["confidence"]:
                best = {"detected": kind, "confidence": round(float(score), 2),
                        "box": (float(cx - best_half), float(cy - best_half), float(cx + best_half), float(cy + best_half)),
                        "method": best["method"]}
    return best
