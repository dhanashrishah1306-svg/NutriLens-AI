"""Fast heuristic panel detection without trained YOLO weights.

Detects two kinds of regions on a photographed label:
1. Ingredient list panel (long comma-separated text with INS/E codes)
2. Allergen statement panel ("Contains ...", "May contain ...")

Uses contour-based text-block detection (faster than MSER) and runs tesseract
via subprocess (avoiding pytesseract's pandas/numpy incompatibility) only on
the top candidate blocks. Designed to run proactively on every image
with minimal latency overhead.
"""
from __future__ import annotations

import cv2
import numpy as np
import re
import subprocess
import shutil


_ING_KEYWORDS = (
    "sugar", "salt", "oil", "fat", "flour", "milk", "wheat", "rice", "starch",
    "glucose", "syrup", "acid", "gum", "lecithin", "powder", "extract",
    "flavour", "flavor", "color", "colour", "preservative", "emulsifier",
    "stabiliser", "stabilizer", "ins", "e-number", "vitamin", "mineral",
    "antioxidant", "acidity", "raising", "thickener", "glazing", "humectant",
    "sweetener", "molasses", "jaggery", "honey", "butter", "ghee", "cream",
    "curd", "paneer", "cheese", "whey", "casein", "groundnut", "peanut",
    "sesame", "soy", "soya", "tofu", "egg", "albumin", "fish", "prawn",
    "shrimp", "crab", "almond", "cashew", "walnut", "mustard", "sulphite",
    "sulfite", "celery", "lupin", "lactose", "maltodextrin", "dextrose",
    "fructose", "sucrose", "maltose", "sorbitol", "xylitol", "stevia",
    "carrageenan", "agar", "pectin", "guar", "xanthan", "cellulose",
    "gelatin", "gelatine", "caramel", "annatto", "curcumin", "turmeric",
    "paprika", "spice", "herb", "yeast", "enzyme", "water", "aqua", "vinegar",
    "citric", "ascorbic", "tocopherol", "sorbate", "benzoate", "phosphoric",
    "sodium", "potassium", "calcium", "magnesium", "iron", "zinc",
    "hydrogenated", "palm", "sunflower", "soybean", "canola", "rapeseed",
    "olive", "coconut", "rice", "bran", "cottonseed", "vanilla", "cocoa",
    "chocolate", "coffee", "tea", "fruit", "vegetable",
)

_NON_ING_KEYWORDS = (
    "nutrition", "energy", "calorie", "protein", "carbohydrate", "sugars",
    "fat", "saturated", "trans", "sodium", "cholesterol", "fibre", "fiber",
    "per 100", "per serve", "serving", "rda", "typical values",
    "nutritional information", "nutrition facts", "best before", "use by",
    "manufactured", "marketed", "packed", "net wt", "net weight", "mrp",
    "batch", "fssai", "customer care", "storage", "store", "barcode",
    "lic", "no",
)

_ALLERGEN_STATEMENT_KEYWORDS = (
    "contains", "may contain", "traces of", "allergen", "allergy",
    "produced in", "manufactured in", "processed in", "packed in",
    "made in", "wheat", "milk", "egg", "peanut", "tree nut", "soy", "soya",
    "fish", "shellfish", "crustacean", "mollusc", "sesame", "sulphite",
    "sulfite", "lupin", "celery", "mustard",
)

_ALLERGEN_STATEMENT_PATTERN = re.compile(
    r"\b(contains?|may\s+contain|traces?\s+of|allergen\s+(?:advice|information|statement)|"
    r"produced\s+in|manufactured\s+in|processed\s+in|packed\s+in|made\s+in)\b",
    re.I,
)


def _text_blocks(gray: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Find text blocks via threshold + contours (faster than MSER)."""
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3))
    dilated = cv2.dilate(th, kernel, iterations=1)
    cnts, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[tuple[int, int, int, int]] = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w < 30 or h < 15:
            continue
        if w > gray.shape[1] * 0.95 or h > gray.shape[0] * 0.95:
            continue
        boxes.append((x, y, w, h))
    return boxes


def _merge_boxes(boxes: list[tuple[int, int, int, int]], gap: int = 8) -> list[tuple[int, int, int, int]]:
    if not boxes:
        return []
    boxes = sorted(boxes, key=lambda b: (b[1], b[0]))
    merged: list[list[int]] = [list(boxes[0])]
    for bx, by, bw, bh in boxes[1:]:
        last = merged[-1]
        lx, ly, lw, lh = last
        if (bx <= lx + lw + gap and bx + bw + gap >= lx and
                by <= ly + lh + gap and by + bh + gap >= ly):
            nx = min(lx, bx)
            ny = min(ly, by)
            nx2 = max(lx + lw, bx + bw)
            ny2 = max(ly + lh, by + bh)
            merged[-1] = [nx, ny, nx2 - nx, ny2 - ny]
        else:
            merged.append([bx, by, bw, bh])
    return [tuple(m) for m in merged]


def _run_tesseract_on_crop(crop: np.ndarray) -> str:
    """Run tesseract CLI on a crop image and return extracted text."""
    tesseract_cmd = shutil.which("tesseract")
    if tesseract_cmd is None:
        return ""
    import tempfile
    import os
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = tmp.name
        cv2.imwrite(tmp_path, crop)
        result = subprocess.run(
            [tesseract_cmd, tmp_path, "stdout", "--oem", "3", "--psm", "6"],
            capture_output=True, timeout=30,
        )
        os.unlink(tmp_path)
        if result.returncode == 0 and result.stdout:
            try:
                return result.stdout.decode("utf-8", errors="replace")
            except Exception:
                return ""
        return ""
    except Exception:
        return ""


def _block_ing_score(text: str) -> float:
    """Score a text block for how ingredient-list-like it is."""
    if not text:
        return 0.0
    low = text.lower()
    score = 0.0
    n_commas = low.count(",")
    score += min(n_commas * 1.5, 8.0)
    n_codes = len(re.findall(r"\b(?:ins|e)\s*[-]?\s*\d{3,4}[a-z]?\b", low, re.I))
    score += min(n_codes * 2.0, 6.0)
    n_pct = len(re.findall(r"\d+(?:\.\d+)?\s*%", low))
    score += min(n_pct * 1.0, 4.0)
    kw_hits = sum(1 for k in _ING_KEYWORDS if k in low)
    score += min(kw_hits * 0.8, 6.0)
    nip_hits = sum(1 for k in _NON_ING_KEYWORDS if k in low)
    score -= min(nip_hits * 1.2, 8.0)
    n_words = len(low.split())
    if 5 <= n_words <= 300:
        score += 2.0
    elif n_words > 600:
        score -= 3.0
    return score


def _block_allergen_score(text: str) -> float:
    """Score a text block for how allergen-statement-like it is."""
    if not text:
        return 0.0
    low = text.lower()
    score = 0.0
    if _ALLERGEN_STATEMENT_PATTERN.search(low):
        score += 8.0
    kw_hits = sum(1 for k in _ALLERGEN_STATEMENT_KEYWORDS if k in low)
    score += min(kw_hits * 1.0, 6.0)
    n_words = len(low.split())
    if 2 <= n_words <= 60:
        score += 2.0
    elif n_words > 150:
        score -= 3.0
    n_commas = low.count(",")
    score += min(n_commas * 1.0, 4.0)
    if n_commas > 5 and n_words > 50:
        score -= 3.0
    return score


def detect_panels(img: np.ndarray,
                  max_ing_blocks: int = 2,
                  max_allergen_blocks: int = 2) -> dict[str, list[tuple[tuple[int, int, int, int], float]]]:
    """Detect ingredient panels and allergen statement panels separately.

    Returns:
        {"ing": [(box, conf), ...], "allergen": [(box, conf), ...]}
    """
    if shutil.which("tesseract") is None:
        return {"ing": [], "allergen": []}

    h, w = img.shape[:2]
    scale = 1.0
    if max(h, w) > 800:
        scale = 800 / max(h, w)
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        h, w = img.shape[:2]

    gray = cv2.cvtColor(img, cv2.IMREAD_GRAYSCALE if len(img.shape) == 2 else cv2.COLOR_BGR2GRAY)

    blocks = _text_blocks(gray)
    blocks = _merge_boxes(blocks)
    if not blocks:
        return {"ing": [], "allergen": []}

    ing_candidates: list[tuple[tuple[int, int, int, int], float]] = []
    allergen_candidates: list[tuple[tuple[int, int, int, int], float]] = []

    for bx, by, bw, bh in blocks:
        if bw < 50 or bh < 20:
            continue
        if bw > w * 0.95 or bh > h * 0.95:
            continue

        crop = img[by:by + bh, bx:bx + bw]
        try:
            text = _run_tesseract_on_crop(crop)
        except Exception:
            text = ""

        ing_score = _block_ing_score(text)
        alg_score = _block_allergen_score(text)

        cy = (by + bh / 2) / h
        if 0.25 < cy < 0.90:
            ing_score += 1.0
        elif cy < 0.20:
            ing_score -= 2.0

        if ing_score >= 2.0:
            orig_box = (int(bx / scale), int(by / scale),
                        int(bw / scale), int(bh / scale))
            conf = min(1.0, ing_score / 20.0)
            ing_candidates.append((orig_box, conf))

        if alg_score >= 3.0:
            orig_box = (int(bx / scale), int(by / scale),
                        int(bw / scale), int(bh / scale))
            conf = min(1.0, alg_score / 20.0)
            allergen_candidates.append((orig_box, conf))

    ing_candidates.sort(key=lambda c: -c[1])
    allergen_candidates.sort(key=lambda c: -c[1])

    return {
        "ing": ing_candidates[:max_ing_blocks],
        "allergen": allergen_candidates[:max_allergen_blocks],
    }


def read_panel_ocr(img: np.ndarray, box: tuple[int, int, int, int],
                   engine: str = "tesseract") -> str:
    x, y, w, h = box
    crop = img[y:y + h, x:x + w]
    if crop.size == 0:
        return ""
    if engine == "tesseract":
        return _run_tesseract_on_crop(crop)
    return ""
