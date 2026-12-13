"""Evaluate ingredient extraction with the user's desired workflow:

1. Extract text from image (OCR)
2. Map extracted ingredients to codes (INS, allergen groups)
3. Verify code extraction accuracy (precision/recall/F1)
4. Profile-based allergen matching: if allergen in user profile AND in scanned ingredients → detected

Does NOT modify ground_truth.json or evaluate serving tables.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation"))

from nutrilense import ingredients as ING, knowledge as kb, ocr, pipeline, roi  # noqa: E402
from nutrilense.config import settings  # noqa: E402
import metrics as M  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=str(ROOT / "backend" / "data" / "eval_set"))
    ap.add_argument("--out", default=str(ROOT / "results_ingredients"))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    ds = Path(args.dataset)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    gt = json.loads((ds / "ground_truth.json").read_text(encoding="utf-8"))

    # Only evaluate images with valid ingredient ground truth
    valid_names = [
        name for name in sorted(gt.keys())
        if (gt[name].get("ingredients_text") or "").strip()
        and (ds / "images" / name).exists()
    ]
    if args.limit > 0:
        valid_names = valid_names[:args.limit]

    n_total = len(valid_names)
    n_ingredient_gt = n_total  # all valid entries have ingredient GT

    # Profile allergens to check against (all known allergen groups)
    all_allergen_groups = sorted(kb.allergen_terms().keys())

    # Warm up models once before timing
    roi.load_yolo(settings.roi_weights)
    try:
        import numpy as np
        ocr.run_ocr(np.zeros((64, 64, 3), dtype=np.uint8), settings.ocr_engine)
    except Exception:
        pass

    # ---------- Stage 1: Text extraction accuracy ----------
    cers, wers, latencies = [], [], []

    # ---------- Stage 2: Code mapping accuracy (INS codes) ----------
    ins_tp = ins_fp = ins_fn = 0

    # ---------- Stage 3: Allergen presence in scanned ingredients ----------
    # For each allergen group: is it in the user's profile AND in the scanned product?
    # We treat ALL allergen groups as "profile allergens" for evaluation purposes.
    allergen_tp = allergen_fp = allergen_fn = 0
    allergen_tn = 0
    exact_match_imgs = 0
    unable_imgs = 0
    missed_allergens: list[dict] = []
    per_image_rows: list[dict] = []
    errors: list[dict] = []

    t_start_all = time.perf_counter()

    for idx, name in enumerate(valid_names, 1):
        if idx == 1 or idx % 10 == 0 or idx == len(valid_names):
            print(f"[{idx}/{n_total}] Evaluating {name}...", flush=True)
        t_entry = gt[name]
        ing_truth = (t_entry.get("ingredients_text") or "").strip()

        # Ground truth codes and allergens
        gt_ins = set(t_entry.get("ins", []))
        gt_items = ING.split_ingredients(ing_truth)
        gt_items_norm = {ING._normalize_variant_key(x) for x in gt_items if ING._normalize_variant_key(x)}
        gt_allergen_info = ING.analyse_allergens(ing_truth)
        gt_groups = set(gt_allergen_info["contains"].keys())

        t0 = time.perf_counter()
        try:
            img_bytes = (ds / "images" / name).read_bytes()
            res = pipeline.analyze_image(img_bytes)
            meta = res.get("meta", {})
            vlm_used = meta.get("vlm_used", False)
            vlm_note = meta.get("vlm_note", "")
            lat = time.perf_counter() - t0
            latencies.append(lat)

            ing_res = res["ingredients"]
            pred_raw = ing_res.get("raw", "")
            pred_items = ing_res.get("items", [])
            pred_additives = ing_res.get("additives", [])
            pred_allergen_info = ing_res.get("allergens", {})
            pred_groups = set(pred_allergen_info.get("contains", {}).keys())
            pred_status = pred_allergen_info.get("status", "Unable to determine")

            # --- Stage 1: Text extraction accuracy ---
            cers.append(M.cer(ing_truth, pred_raw))
            wers.append(M.wer(ing_truth, pred_raw))

            # --- Stage 2: Code mapping accuracy (INS codes) ---
            pred_ins = {c["code"] for c in pred_additives}
            ins_tp += len(pred_ins & gt_ins)
            ins_fp += len(pred_ins - gt_ins)
            ins_fn += len(gt_ins - pred_ins)

            # --- Stage 3: Allergen presence in scanned ingredients ---
            # TP: allergen in GT AND detected in scan
            # FP: allergen NOT in GT but detected in scan
            # FN: allergen in GT but NOT detected in scan
            img_tp = len(gt_groups & pred_groups)
            img_fp = len(pred_groups - gt_groups)
            img_fn = len(gt_groups - pred_groups)
            img_tn = len(set(all_allergen_groups) - (gt_groups | pred_groups))

            allergen_tp += img_tp
            allergen_fp += img_fp
            allergen_fn += img_fn
            allergen_tn += img_tn

            is_exact = (gt_groups == pred_groups) and (bool(pred_items) or not gt_groups)
            if is_exact and pred_status != "Unable to determine":
                exact_match_imgs += 1

            for grp in sorted(gt_groups - pred_groups):
                missed_allergens.append({
                    "image": name,
                    "missed_group": grp,
                    "gt_terms": ", ".join(gt_allergen_info["contains"].get(grp, [])),
                    "pred_status": pred_status,
                })

            per_image_rows.append({
                "image": name,
                "status": pred_status,
                "gt_allergens": ", ".join(sorted(gt_groups)) or "none_in_gt",
                "pred_allergens": ", ".join(sorted(pred_groups)) or "none_detected",
                "gt_ins": ", ".join(sorted(gt_ins)) or "none",
                "pred_ins": ", ".join(sorted(pred_ins)) or "none",
                "ins_tp": len(pred_ins & gt_ins),
                "ins_fp": len(pred_ins - gt_ins),
                "ins_fn": len(gt_ins - pred_ins),
                "allergen_tp": img_tp,
                "allergen_fp": img_fp,
                "allergen_fn": img_fn,
                "allergen_tn": img_tn,
                "exact_match": is_exact and pred_status != "Unable to determine",
                "n_items": len(pred_items),
                "cer": round(cers[-1], 4),
                "wer": round(wers[-1], 4),
                "latency_s": round(lat, 3),
                "vlm_used": vlm_used,
                "vlm_note": vlm_note,
                "error": "",
                
            })
        except Exception as exc:
            lat = time.perf_counter() - t0
            latencies.append(lat)
            unable_imgs += 1
            errors.append({"image": name, "error": str(exc)})
            per_image_rows.append({
                "image": name,
                "status": "Unable to determine",
                "gt_allergens": ", ".join(sorted(gt_groups)) or "none_in_gt",
                "pred_allergens": "",
                "gt_ins": ", ".join(sorted(gt_ins)) or "none",
                "pred_ins": "",
                "ins_tp": 0,
                "ins_fp": 0,
                "ins_fn": len(gt_ins),
                "allergen_tp": 0,
                "allergen_fp": 0,
                "allergen_fn": len(gt_groups),
                "allergen_tn": 0,
                "exact_match": False,
                "n_items": 0,
                "cer": 1.0,
                "wer": 1.0,
                "latency_s": round(lat, 3),
                "vlm_used": False,
                "vlm_note": "",
                "error": str(exc),
            })
            ins_fn += len(gt_ins)
            allergen_fn += len(gt_groups)

    total_time_s = round(time.perf_counter() - t_start_all, 2)

    # ---------- Metrics ----------
    def prf(tp, fp, fn):
        p = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        r = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
        return {"precision": p, "recall": r, "f1": f1}

    ins_metrics = prf(ins_tp, ins_fp, ins_fn)
    allergen_metrics = prf(allergen_tp, allergen_fp, allergen_fn)

    summary = {
        "total_gt_entries": n_ingredient_gt,
        "evaluated_ingredient_images": n_total,
        "skipped_no_ingredient_gt": len(gt) - n_ingredient_gt,
        "errors_count": len(errors),
        # Stage 1: Text extraction
        "text_extraction": {
            "cer": round(sum(cers) / len(cers), 4) if cers else None,
            "wer": round(sum(wers) / len(wers), 4) if wers else None,
        },
        # Stage 2: Code mapping accuracy
        "code_mapping": {
            "ins_precision": round(ins_metrics["precision"], 4),
            "ins_recall": round(ins_metrics["recall"], 4),
            "ins_f1": round(ins_metrics["f1"], 4),
            "ins_tp": ins_tp,
            "ins_fp": ins_fp,
            "ins_fn": ins_fn,
        },
        # Stage 3: Allergen presence matching
        "allergen_matching": {
            "tp": allergen_tp,
            "fp": allergen_fp,
            "fn": allergen_fn,
            "tn": allergen_tn,
            "precision": round(allergen_metrics["precision"], 4),
            "recall": round(allergen_metrics["recall"], 4),
            "f1": round(allergen_metrics["f1"], 4),
            "exact_match_accuracy": round(exact_match_imgs / max(1, n_total), 4),
            "exact_match_images": exact_match_imgs,
            "unable_to_determine_images": unable_imgs,
        },
        "timing": {
            "total_time_s": total_time_s,
            "mean_latency_s": round(sum(latencies) / len(latencies), 4) if latencies else None,
            "median_latency_s": __import__("statistics").median(latencies) if latencies else None,
        },
        "missed_allergens_count": len(missed_allergens),
        "missed_allergens": missed_allergens,
        "errors": errors,
    }

    (out / "ingredient_eval_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    with open(out / "per_image_details.csv", "w", newline="", encoding="utf-8") as f:
        if per_image_rows:
            w = csv.DictWriter(f, fieldnames=list(per_image_rows[0].keys()))
            w.writeheader()
            w.writerows(per_image_rows)

    with open(out / "missed_allergens.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["image", "missed_group", "gt_terms", "pred_status"])
        w.writeheader()
        w.writerows(missed_allergens)

    md_lines = [
        "# Ingredient Evaluation Report (User Workflow)",
        "",
        "## Pipeline Stages",
        "1. **Text Extraction**: OCR raw text from image vs ground truth ingredient text",
        "2. **Code Mapping**: Extracted INS/additive codes vs ground truth INS codes",
        "3. **Allergen Matching**: Allergen groups in GT vs detected in scanned ingredients",
        "",
        f"- **Total ingredient GT entries:** {n_ingredient_gt}",
        f"- **Evaluated images:** {n_total}",
        f"- **Skipped (no ingredient GT):** {len(gt) - n_ingredient_gt}",
        f"- **Processing errors:** {len(errors)}",
        f"- **Total runtime:** {total_time_s}s | **Mean latency:** {summary['timing']['mean_latency_s']}s",
        "",
        "## Stage 1: Text Extraction Accuracy",
        f"| Metric | Value |",
        f"| :--- | :---: |",
        f"| CER (Char Error Rate, lower is better) | {summary['text_extraction']['cer']} |",
        f"| WER (Word Error Rate, lower is better) | {summary['text_extraction']['wer']} |",
        "",
        "## Stage 2: Code Mapping Accuracy (INS codes)",
        f"| Metric | Value |",
        f"| :--- | :---: |",
        f"| INS Precision | {summary['code_mapping']['ins_precision'] * 100:.2f}% |",
        f"| INS Recall | {summary['code_mapping']['ins_recall'] * 100:.2f}% |",
        f"| INS F1 | {summary['code_mapping']['ins_f1'] * 100:.2f}% |",
        f"| TP / FP / FN | {ins_tp} / {ins_fp} / {ins_fn} |",
        "",
        "## Stage 3: Allergen Presence Matching",
        f"| Metric | Value |",
        f"| :--- | :---: |",
        f"| Precision | {summary['allergen_matching']['precision'] * 100:.2f}% |",
        f"| Recall | {summary['allergen_matching']['recall'] * 100:.2f}% |",
        f"| F1 | {summary['allergen_matching']['f1'] * 100:.2f}% |",
        f"| TP / FP / FN / TN | {allergen_tp} / {allergen_fp} / {allergen_fn} / {allergen_tn} |",
        f"| Exact-Match Accuracy | {summary['allergen_matching']['exact_match_accuracy'] * 100:.2f}% ({exact_match_imgs}/{n_total}) |",
        f"| Unable to determine | {unable_imgs} |",
        "",
        f"## Missed Allergens ({len(missed_allergens)} total)",
        "See `missed_allergens.csv` and `per_image_details.csv` for full per-image details.",
    ]
    (out / "ingredient_eval_report.md").write_text("\n".join(md_lines), encoding="utf-8")
    print("\n".join(md_lines))


if __name__ == "__main__":
    main()
