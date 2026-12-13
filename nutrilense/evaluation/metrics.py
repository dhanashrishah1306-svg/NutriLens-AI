"""Evaluation metrics from the methodology document (Section 4C). Pure Python."""
from __future__ import annotations

import re


def _lev(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def _semi_global(truth, hyp) -> int:
    """Edit distance of ``truth`` against the best-matching window of ``hyp`` (free text before/after).

    Lets us score systems that dump the whole page's text (the baseline) and systems that return only a
    cropped region on equal terms.
    """
    n, m = len(truth), len(hyp)
    if n == 0:
        return 0
    prev = [0] * (m + 1)                     # free start anywhere in hyp
    for i in range(1, n + 1):
        cur = [i] + [0] * m
        for j in range(1, m + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (truth[i - 1] != hyp[j - 1]))
        prev = cur
    return min(prev)                         # free end anywhere in hyp


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def cer(truth: str, hyp: str) -> float:
    t, h = norm_text(truth), norm_text(hyp)
    return _semi_global(t, h) / max(1, len(t))


def wer(truth: str, hyp: str) -> float:
    t, h = norm_text(truth).split(), norm_text(hyp).split()
    return _semi_global(t, h) / max(1, len(t))


def value_match(pred, truth, rel_tol: float = 0.01, abs_tol: float = 0.05) -> bool:
    return pred is not None and abs(pred - truth) <= max(abs_tol, rel_tol * abs(truth))


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "tp": tp, "fp": fp, "fn": fn}


def nutrient_counts(pred: dict, truth: dict) -> tuple[int, int, int]:
    """Calculate TP, FP, FN for nutrient extraction.

    - Keys are normalised to lower case.
    - Values are compared with `value_match` (relative/absolute tolerance).
    - Extra predictions not present in ground truth count as false positives.
    - Missing ground‑truth entries count as false negatives.
    """
    # Normalise keys and ensure numeric values
    pred_norm = {k.lower(): float(v) for k, v in pred.items() if v is not None}
    truth_norm = {k.lower(): float(v) for k, v in truth.items() if v is not None}
    tp = fp = fn = 0
    # Evaluate each ground‑truth nutrient
    for k, tv in truth_norm.items():
        pv = pred_norm.get(k)
        if pv is None:
            fn += 1
        elif value_match(pv, tv):
            tp += 1
        else:
            fp += 1
            fn += 1
    # Count false positives for unexpected predictions
    for k in pred_norm:
        if k not in truth_norm:
            fp += 1
    return tp, fp, fn
    tp = fp = fn = 0
    for k, tv in truth.items():
        pv = pred.get(k)
        if pv is None:
            fn += 1
        elif value_match(pv, tv):
            tp += 1
        else:
            fp += 1
            fn += 1
    return tp, fp, fn


def set_recall(pred: set, truth: set) -> tuple[int, int]:
    return len(pred & truth), len(truth)


def rel_improvement(base: float, new: float, lower_is_better: bool = False) -> float | None:
    if base in (None, 0) or new is None:
        return None
    return round((new - base) / base * 100, 1)
