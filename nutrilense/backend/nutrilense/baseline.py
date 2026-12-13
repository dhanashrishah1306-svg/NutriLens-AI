"""Common-literature baseline (Section 4 of the methodology document), for experiments.

Pipeline: raw image -> Tesseract PSM 3 on the full frame -> regex keyword/number matching ->
(optional) Random Forest on TF-IDF of ingredient text (FoodX-style) or a zero-shot LLM prompt.
"""
from __future__ import annotations

import re

import cv2

from .config import settings

ZERO_SHOT_PROMPT = "Analyze this food label text and tell if it is healthy.\n\n{text}"


def baseline_ocr(img) -> str:
    import pytesseract
    return pytesseract.image_to_string(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), config="--oem 3 --psm 3")


_KEYS = {
    "energy": r"energy", "protein": r"protein", "carbohydrate": r"carbohydrate", "sugar": r"sugar",
    "total_fat": r"fat", "sodium": r"sodium",
}


def baseline_parse(text: str) -> dict:
    """Naive regex: first number after each keyword; no column disambiguation."""
    out = {}
    for k, kw in _KEYS.items():
        m = re.search(kw + r"[^0-9\n]{0,25}(\d+(?:[.,]\d+)?)", text, re.I)
        out[k] = float(m.group(1).replace(",", ".")) if m else None
    return out


def baseline_ins(text: str) -> list[str]:
    """Plain 'INS 123' / 'E123' regex (no class lists, no OCR repair)."""
    codes = re.findall(r"\bINS\s*(\d{3,4}[a-z]?)", text, re.I) + re.findall(r"\bE(\d{3,4}[a-z]?)\b", text)
    return sorted({c.lower() for c in codes})


def baseline_hfss(parsed: dict) -> bool | None:
    """Naive HFSS: compares the first number found against 10% of the daily limits."""
    vals = {"sugar": (parsed.get("sugar"), 5.0), "sodium": (parsed.get("sodium"), 200.0)}
    known = [v for v, _ in vals.values() if v is not None]
    if not known:
        return None
    return any(v is not None and v > lim for v, lim in vals.values())


def train_rf(texts: list[str], labels: list[str]):
    """Random Forest (100 trees, Gini) on TF-IDF vectors, per the document's protocol."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import Pipeline
    return Pipeline([
        ("tfidf", TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2)),
        ("rf", RandomForestClassifier(n_estimators=100, criterion="gini", random_state=42, n_jobs=-1)),
    ]).fit(texts, labels)


def run_baseline(img) -> dict:
    text = baseline_ocr(img)
    parsed = baseline_parse(text)
    return {"ocr_text": text, "nutrients": parsed, "ins": baseline_ins(text), "hfss": baseline_hfss(parsed)}
