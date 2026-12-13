"""Compare NutriLense with the common-literature baseline on a labelled image set.

Dataset layout:
    <dataset>/images/<name>.(png|jpg)
    <dataset>/ground_truth.json   {"<name>.jpg": {"ingredients_text": "...", "nutrients_per_100g": {...},
                                                   "serving_size_g": 30, "ins": ["102"], "veg_logo": "veg"}}
Build it from real Open Food Facts India photos with backend/scripts/build_eval_set.py.
Each image only needs the fields it has (an ingredient photo has text + INS, a nutrition photo has nutrients);
metrics are computed only where ground truth exists. Nothing is estimated.

    python evaluation/evaluate.py --dataset backend/data/eval_set --out results
"""
from __future__ import annotations

import argparse
import concurrent.futures

def run_with_timeout(func, *args, timeout=3.0):
    """Run func(*args) with a timeout (seconds).
    Returns (result, elapsed) if completed, raises TimeoutError otherwise.
    On timeout we clear cached OCR and YOLO models to avoid overlapping initializations.
    """
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(func, *args)
        start = time.perf_counter()
        try:
            result = future.result(timeout=timeout)
            elapsed = time.perf_counter() - start
            return result, elapsed
        except concurrent.futures.TimeoutError as te:
            # Cancel the future; result not ready
            future.cancel()
            # Clear model caches to avoid partial initializations persisting
            try:
                import importlib
                ocr_mod = importlib.import_module('nutrilense.backend.nutrilense.ocr')
                if hasattr(ocr_mod, '_ENGINES'):
                    ocr_mod._ENGINES.clear()
            except Exception:
                pass
            try:
                roi_mod = importlib.import_module('nutrilense.backend.nutrilense.roi')
                if hasattr(roi_mod, '_yolo_cache'):
                    roi_mod._yolo_cache.clear()
            except Exception:
                pass
            raise TimeoutError(f"Operation timed out after {timeout} seconds") from te
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cv2  # noqa: E402

import metrics as M  # noqa: E402
from nutrilense import baseline  # noqa: E402
from nutrilense.config import settings  # noqa: E402
from nutrilense.pipeline import analyze_image  # noqa: E402
from nutrilense.scoring import score_basis  # noqa: E402

CORE = ["energy", "protein", "added_sugar", "total_fat", "saturated_fat", "sodium"]


def truth_hfss(t: dict) -> bool | None:
    n = t.get("nutrients_per_100g") or {}
    serve = t.get("serving_size_g")
    if not serve:
        return None
    f = serve / 100.0
    vals = {"added_sugar": n.get("added_sugar", n.get("total_sugar")), "saturated_fat": n.get("saturated_fat"), "sodium": n.get("sodium")}
    vals = {k: (v * f if v is not None else None) for k, v in vals.items()}
    sc = score_basis(vals, settings, [])
    return sc["hfss"] if sc else None


def llm_zero_shot(url: str, model: str, text: str) -> str:
    import requests
    r = requests.post(url, json={"model": model, "messages": [
        {"role": "user", "content": baseline.ZERO_SHOT_PROMPT.format(text=text)}]}, timeout=120)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def ins_counts(pred_set: set, truth_set: set) -> tuple[int, int, int]:
    """Calculate TP, FP, FN for INS code sets.

    - Normalises codes to lower‑case and strips any bracketed qualifiers.
    - Returns true positives, false positives and false negatives.
    """
    def norm(c: str) -> str:
        # Keep only the numeric part before any '(' and lower‑case
        return c.lower().split('(')[0].strip()
    pred_norm = {norm(c) for c in pred_set}
    truth_norm = {norm(c) for c in truth_set}
    tp = len(pred_norm & truth_norm)
    fp = len(pred_norm - truth_norm)
    fn = len(truth_norm - pred_norm)
    return tp, fp, fn

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="backend/data/eval_set")
    ap.add_argument("--out", default="results")
    ap.add_argument("--limit", type=int, default=0, help="Take first N images after sorting (0 = all)")
    ap.add_argument("--sample", type=int, default=0, help="Randomly sample N images from the dataset (overrides --limit if >0)")
    ap.add_argument("--seed", type=int, default=42, help="Random seed for reproducible sampling")
    ap.add_argument("--llm-url", help="OpenAI-compatible chat endpoint for the zero-shot baseline (optional)")
    ap.add_argument("--timeout", type=float, default=30.0, help="Per‑image processing timeout in seconds (default 30 s)")
    args = ap.parse_args()

    ds = Path(args.dataset).expanduser().resolve() if Path(args.dataset).is_absolute() else (ROOT / args.dataset).resolve()
    truth = json.loads((ds / "ground_truth.json").read_text(encoding="utf-8"))
    all_names = list(truth.keys())
    # Determine which image names to evaluate
    if args.sample and args.sample > 0:
        import random
        random.seed(args.seed)
        names = random.sample(all_names, min(args.sample, len(all_names)))
    elif args.limit and args.limit > 0:
        names = sorted(all_names)[:args.limit]
    else:
        names = sorted(all_names)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # Warm‑up: load models once so that latency measurements reflect per‑image processing only
    dummy_name = names[0] if names else None
    if dummy_name:
        dummy_path = ds / "images" / dummy_name
        if dummy_path.exists():
            _ = analyze_image(dummy_path.read_bytes())  # NutriLense model init
            _ = baseline.run_baseline(cv2.imread(str(dummy_path)))  # baseline model init

    acc: dict[str, dict[str, Any]] = {s: {"cer": [], "wer": [], "tp": 0, "fp": 0, "fn": 0, "ins_hit": 0, "ins_total": 0,
               "hfss_ok": 0, "hfss_n": 0, "lat": []} for s in ("nutrilense", "baseline")}
    logo_ok = logo_n = 0
    logo_missing = 0
# Debug CSV for nutrient level comparison
    debug_rows: list[list] = []  # image, nutrient, pred, truth, status
    audit_rows: list[dict] = []



    errors = []

    for idx, name in enumerate(names, 1):
        print(f"[{idx}/{len(names)}] Evaluating {name}...", flush=True)
        t = truth[name]
        path = ds / "images" / name
        data = path.read_bytes()
        img = cv2.imread(str(path))
        tn = {k: v for k, v in (t.get("nutrients_per_100g") or {}).items() if k in CORE}
        ing_truth = (t.get("ingredients_text", "") or "").replace("Ingredients: ", "", 1)
        th = truth_hfss(t)

        # --- NutriLense -----------------------------------------------------
        try:
            try:
                a, lat = run_with_timeout(analyze_image, data, timeout=args.timeout)
            except TimeoutError as e:
                errors.append((name, "nutrilense", str(e)))
                continue
            rows = (a.get("nutrition") or {}).get("rows", {})
            pred = {k: rows[k]["per_100g"] for k in CORE if k in rows}
            s = acc["nutrilense"]
            s["lat"].append(lat)
            if ing_truth:
                s["cer"].append(M.cer(ing_truth, a["ingredients"]["raw"]))
                s["wer"].append(M.wer(ing_truth, a["ingredients"]["raw"]))
            tp, fp, fn = M.nutrient_counts(pred, tn)
            s["tp"] += tp; s["fp"] += fp; s["fn"] += fn
            # Populate debug rows for NutriLense predictions
            for nut in CORE:
                pred_val = pred.get(nut)
                truth_val = tn.get(nut)
                if truth_val is not None:
                    if pred_val is not None and M.value_match(pred_val, truth_val):
                        status = "TP"
                    elif pred_val is not None:
                        status = "FP_MISMATCH"
                    else:
                        status = "FN"
                else:
                    status = "FP_EXTRA" if pred_val is not None else "NONE"
                if status != "NONE":
                    debug_rows.append([name, "nutrilense", nut, pred_val if pred_val is not None else "", truth_val if truth_val is not None else "", status])
            if t.get("ins") is not None:
                tp_ins, fp_ins, fn_ins = ins_counts({c["code"] for c in a["ingredients"]["additives"]}, set(t["ins"]))
                s["ins_hit"] += tp_ins
                s["ins_total"] += tp_ins + fn_ins
            if th is not None:
                s["hfss_n"] += 1
                prim = (a.get("scoring") or {}).get("primary")
                s["hfss_ok"] += int(prim is not None and prim["hfss"] == th)
            if t.get("veg_logo") in ("veg", "non_veg"):
                logo_n += 1
                logo_ok += int(a["logo"]["detected"] == t["veg_logo"])
            else:
                logo_missing += 1
            audit_rows.append({"image": name, "system": "nutrilense", "statements": " | ".join(a["summary"]), "unsupported_claims": "", "total_claims": ""})
        except Exception as e:
            errors.append((name, "nutrilense", str(e)))

        # --- baseline -------------------------------------------------------
        try:
            try:
                b, lat = run_with_timeout(baseline.run_baseline, img, timeout=args.timeout)
            except TimeoutError as e:
                errors.append((name, "baseline", str(e)))
                continue
            s = acc["baseline"]
            s["lat"].append(lat)
            if ing_truth:
                s["cer"].append(M.cer(ing_truth, b["ocr_text"]))
                s["wer"].append(M.wer(ing_truth, b["ocr_text"]))
            bp = {"energy": b["nutrients"]["energy"], "protein": b["nutrients"]["protein"], "added_sugar": b["nutrients"]["sugar"],
                  "total_fat": b["nutrients"]["total_fat"], "saturated_fat": None, "sodium": b["nutrients"]["sodium"]}
            tp, fp, fn = M.nutrient_counts(bp, tn)
            s["tp"] += tp; s["fp"] += fp; s["fn"] += fn
            if t.get("ins") is not None:
                tp_ins, fp_ins, fn_ins = ins_counts(set(b["ins"]), set(t["ins"]))
                s["ins_hit"] += tp_ins
                s["ins_total"] += tp_ins + fn_ins
            if th is not None:
                s["hfss_n"] += 1
                s["hfss_ok"] += int(b["hfss"] == th)
            if args.llm_url:
                answer = llm_zero_shot(args.llm_url, args.llm_model, b["ocr_text"])
                audit_rows.append({"image": name, "system": "baseline_zero_shot", "statements": answer, "unsupported_claims": "", "total_claims": ""})
        except Exception as e:
            errors.append((name, "baseline", str(e)))

    def mean(x):
        return round(sum(x) / len(x), 4) if x else None
    def median(x):
        import statistics
        return round(statistics.median(x), 4) if x else None

    summary = {"n_images": len(names), "errors": len(errors)}
    for sname, s in acc.items():
        summary[sname] = {
            "cer": mean(s["cer"]), "wer": mean(s["wer"]),
            "nutrient_f1": M.prf(s["tp"], s["fp"], s["fn"]),
            "ins_recall": round(s["ins_hit"] / s["ins_total"], 4) if s["ins_total"] else None,
            "hfss_accuracy": round(s["hfss_ok"] / s["hfss_n"], 4) if s["hfss_n"] else None,
            "mean_latency_s": mean(s["lat"]),
            "median_latency_s": median(s["lat"]),
        }
    summary["veg_logo_accuracy_nutrilense"] = round(logo_ok / logo_n, 4) if logo_n else None
    summary["veg_logo_missing"] = logo_missing
    (out / "results.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write nutrient debug CSV
    with open(out / "nutrient_debug.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["image", "system", "nutrient", "pred", "truth", "status"])
        w.writerows(debug_rows)

    with open(out / "hallucination_audit.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["image", "system", "statements", "unsupported_claims", "total_claims"])
        w.writeheader(); w.writerows(audit_rows)

    def fmt(v, pct=True):
        return "n/a" if v is None else (f"{v * 100:.1f}%" if pct else f"{v:.2f}")
    b, n = summary["baseline"], summary["nutrilense"]
    sb, sn = acc["baseline"], acc["nutrilense"]

    md = ["\n=======================================================",
          f"  NUTRILENSE EVALUATION BENCHMARK REPORT ({len(names)} Images)",
          "=======================================================", "",
          "| Metric | Baseline (Tesseract + Regex) | NutriLense AI | Status |",
          "| :--- | :---: | :---: | :---: |",
          f"| **Nutrient Value Precision** | {fmt(b['nutrient_f1']['precision'])} | {fmt(n['nutrient_f1']['precision'])} | {'Higher is better'} |",
          f"| **Nutrient Value Recall** | {fmt(b['nutrient_f1']['recall'])} | {fmt(n['nutrient_f1']['recall'])} | {'Higher is better'} |",
          f"| **Nutrient Extraction F1-Score** | {fmt(b['nutrient_f1']['f1'])} | {fmt(n['nutrient_f1']['f1'])} | {'Higher is better'} |",
          f"| **Nutrient Counts (TP / FP / FN)** | {sb['tp']} / {sb['fp']} / {sb['fn']} | {sn['tp']} / {sn['fp']} / {sn['fn']} | - |",
          f"| **INS Additive Recall** | {fmt(b['ins_recall'])} ({sb['ins_hit']}/{sb['ins_total']}) | {fmt(n['ins_recall'])} ({sn['ins_hit']}/{sn['ins_total']}) | {'Higher is better'} |",
          f"| **HFSS Classification Accuracy** | {fmt(b['hfss_accuracy'])} ({sb['hfss_ok']}/{sb['hfss_n']}) | {fmt(n['hfss_accuracy'])} ({sn['hfss_ok']}/{sn['hfss_n']}) | {'Higher is better'} |",
          f"| **CER on Ingredients (lower is better)** | {fmt(b['cer'])} | {fmt(n['cer'])} | - |",
          f"| **WER on Ingredients (lower is better)** | {fmt(b['wer'])} | {fmt(n['wer'])} | - |",
          f"| **Mean Latency per Image (s)** | {fmt(b['mean_latency_s'], False)}s | {fmt(n['mean_latency_s'], False)}s | - |",
          f"| **Median Latency per Image (s)** | {fmt(b.get('median_latency_s'), False)}s | {fmt(n.get('median_latency_s'), False)}s | - |",
          "",
          "Note for Research Paper: Report Precision, Recall, F1, HFSS Accuracy and latency metrics alongside sample count."]
    if errors:
        md += ["## Errors", ""] + [f"- {a} / {b_}: {c}" for a, b_, c in errors]
    (out / "results.md").write_text("\n".join(md), encoding="utf-8")

    print("\n".join(md))


if __name__ == "__main__":
    main()
