from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT / "evaluation"))

import metrics as M
from nutrilense.pipeline import analyze_image
from nutrilense.config import settings
from nutrilense.scoring import score_basis

ENGINES = ["paddle", "easyocr", "tesseract"]
CORE = ["energy", "protein", "added_sugar", "total_fat", "saturated_fat", "sodium"]


def truth_hfss(t):
    n = t.get("nutrients_per_100g") or {}
    serve = t.get("serving_size_g")
    if not serve:
        return None
    factor = serve / 100.0
    vals = {
        "added_sugar": n.get("added_sugar", n.get("total_sugar")),
        "saturated_fat": n.get("saturated_fat"),
        "sodium": n.get("sodium"),
    }
    vals = {k: v * factor if v is not None else None for k, v in vals.items()}
    score = score_basis(vals, settings, [])
    return score["hfss"] if score else None


def mean(values):
    return round(sum(values) / len(values), 4) if values else None


def main():
    dataset = BACKEND / "data" / "eval_set"
    output = BACKEND / "results" / "ocr_comparison"
    output.mkdir(parents=True, exist_ok=True)

    truth = json.loads((dataset / "ground_truth.json").read_text(encoding="utf-8"))
    names = sorted(truth)

    records = []
    summaries = {}
    errors = []

    # Warm up each engine once. Warm-up is excluded from latency measurements.
    first_path = dataset / "images" / names[0]
    first_data = first_path.read_bytes()

    for engine in ENGINES:
        print(f"\nWarming up {engine}...")
        try:
            warm = analyze_image(first_data, ocr_engine=engine)
            print("Warm-up successful:", warm["meta"]["ocr_engine"])
        except Exception as exc:
            print("Warm-up failed:", repr(exc))
            errors.append({
                "image": names[0],
                "engine": engine,
                "error": "Warm-up: " + repr(exc)
            })

    for index, name in enumerate(names, start=1):
        path = dataset / "images" / name

        if not path.exists():
            for engine in ENGINES:
                errors.append({
                    "image": name,
                    "engine": engine,
                    "error": "Image file not found"
                })
            continue

        data = path.read_bytes()
        t = truth[name]
        ingredient_truth = (t.get("ingredients_text") or "").replace(
            "Ingredients: ", "", 1
        )
        nutrient_truth = {
            k: v for k, v in (t.get("nutrients_per_100g") or {}).items()
            if k in CORE and v is not None
        }
        hfss_truth = truth_hfss(t)

        for engine in ENGINES:
            try:
                start = time.perf_counter()
                result = analyze_image(data, ocr_engine=engine)
                wall_time = time.perf_counter() - start

                rows = (result.get("nutrition") or {}).get("rows", {})
                predicted = {
                    k: rows[k]["per_100g"]
                    for k in CORE
                    if k in rows and rows[k].get("per_100g") is not None
                }

                tp, fp, fn = M.nutrient_counts(predicted, nutrient_truth)

                cer_value = (
                    M.cer(ingredient_truth, result["ingredients"]["raw"])
                    if ingredient_truth else None
                )
                wer_value = (
                    M.wer(ingredient_truth, result["ingredients"]["raw"])
                    if ingredient_truth else None
                )

                ins_hit = ins_total = None
                if t.get("ins") is not None:
                    predicted_ins = {
                        str(x["code"]).lower()
                        for x in result["ingredients"]["additives"]
                    }
                    ins_hit, ins_total = M.set_recall(
                        predicted_ins,
                        {str(x).lower() for x in t["ins"]}
                    )

                hfss_correct = None
                if hfss_truth is not None:
                    primary = (result.get("scoring") or {}).get("primary")
                    hfss_correct = int(
                        primary is not None and primary["hfss"] == hfss_truth
                    )

                timings = result["meta"]["timings"]

                records.append({
                    "engine": engine,
                    "image": name,
                    "status": result.get("status"),
                    "cer": cer_value,
                    "wer": wer_value,
                    "nutrient_tp": tp,
                    "nutrient_fp": fp,
                    "nutrient_fn": fn,
                    "ins_hit": ins_hit,
                    "ins_total": ins_total,
                    "hfss_correct": hfss_correct,
                    "ocr_ms": timings.get("ocr_ms"),
                    "pipeline_total_ms": timings.get("total_ms"),
                    "wall_time_s": round(wall_time, 4),
                    "error": ""
                })

            except Exception as exc:
                error = repr(exc)
                errors.append({
                    "image": name,
                    "engine": engine,
                    "error": error
                })
                records.append({
                    "engine": engine,
                    "image": name,
                    "status": "error",
                    "error": error
                })

        if index % 10 == 0 or index == len(names):
            print(f"Processed {index}/{len(names)} images")

    for engine in ENGINES:
        subset = [r for r in records if r["engine"] == engine and not r.get("error")]
        tp = sum(r["nutrient_tp"] for r in subset)
        fp = sum(r["nutrient_fp"] for r in subset)
        fn = sum(r["nutrient_fn"] for r in subset)

        ins_hit = sum(r["ins_hit"] or 0 for r in subset)
        ins_total = sum(r["ins_total"] or 0 for r in subset)

        hfss_rows = [r for r in subset if r["hfss_correct"] is not None]
        cer_values = [r["cer"] for r in subset if r["cer"] is not None]
        wer_values = [r["wer"] for r in subset if r["wer"] is not None]

        summaries[engine] = {
            "successful_images": len(subset),
            "failed_images": sum(
                1 for r in records
                if r["engine"] == engine and r.get("error")
            ),
            "cer": mean(cer_values),
            "wer": mean(wer_values),
            "nutrient_f1": M.prf(tp, fp, fn),
            "ins_recall": round(ins_hit / ins_total, 4) if ins_total else None,
            "ins_hits": ins_hit,
            "ins_total": ins_total,
            "hfss_accuracy": (
                round(sum(r["hfss_correct"] for r in hfss_rows) / len(hfss_rows), 4)
                if hfss_rows else None
            ),
            "hfss_evaluated_images": len(hfss_rows),
            "mean_ocr_latency_ms": mean([
                r["ocr_ms"] for r in subset if r.get("ocr_ms") is not None
            ]),
            "mean_pipeline_latency_ms": mean([
                r["pipeline_total_ms"] for r in subset
                if r.get("pipeline_total_ms") is not None
            ]),
            "mean_wall_time_s": mean([
                r["wall_time_s"] for r in subset
                if r.get("wall_time_s") is not None
            ])
        }

    (output / "comparison_results.json").write_text(
        json.dumps({
            "dataset_images": len(names),
            "engines": summaries,
            "errors": errors
        }, indent=2),
        encoding="utf-8"
    )

    if records:
        fields = list(dict.fromkeys(
            key for record in records for key in record
        ))
        with open(output / "per_image_results.csv", "w",
                  newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(records)

    with open(output / "errors.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "engine", "error"])
        writer.writeheader()
        writer.writerows(errors)

    def pct(value):
        return "n/a" if value is None else f"{value * 100:.2f}%"

    lines = [
        f"# Three-engine OCR comparison ({len(names)} dataset images)",
        "",
        "Lower CER/WER is better. Higher F1, recall and accuracy are better.",
        "Latency is measured after one warm-up run per engine.",
        "",
        "| Metric | PaddleOCR | EasyOCR | Tesseract |",
        "|---|---:|---:|---:|"
    ]

    metric_rows = [
        ("Successful images", "successful_images", str),
        ("CER", "cer", pct),
        ("WER", "wer", pct),
        ("Nutrient precision", "nutrient_f1", lambda x: pct(x["precision"])),
        ("Nutrient recall", "nutrient_f1", lambda x: pct(x["recall"])),
        ("Nutrient F1", "nutrient_f1", lambda x: pct(x["f1"])),
        ("INS recall", "ins_recall", pct),
        ("HFSS accuracy", "hfss_accuracy", pct),
        ("Mean OCR latency (ms)", "mean_ocr_latency_ms", lambda x: str(x)),
        ("Mean pipeline latency (ms)", "mean_pipeline_latency_ms", lambda x: str(x)),
    ]

    for label, key, formatter in metric_rows:
        values = []
        for engine in ENGINES:
            value = summaries[engine][key]
            values.append(
                formatter(value) if key != "nutrient_f1"
                else formatter(value)
            )
        lines.append(f"| {label} | " + " | ".join(values) + " |")

    lines += [
        "",
        "## Evaluation notes",
        "- CER/WER are calculated only on images with ingredient-text ground truth.",
        "- Nutrient metrics use the six core nutrients and the existing tolerance logic.",
        "- INS recall is calculated only where INS ground truth is present.",
        "- HFSS accuracy is calculated only where serving size and required ground truth are available.",
        "- Failed images are recorded in errors.csv.",
        "- First-run model initialization is excluded from latency measurements.",
        "- These are measurements on this dataset, not universal model rankings.",
        ""
    ]

    (output / "comparison_results.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )

    print("\n" + "\n".join(lines))
    print("\nSaved results to:", output.resolve())


if __name__ == "__main__":
    main()
