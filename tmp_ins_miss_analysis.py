"""Analyze the 21 remaining missed INS codes (after improvements) across the
first 10 ingredient-GT images, separating OCR misses from parser misses."""
import json, sys, re
from pathlib import Path

PROJ = Path(r"C:\Users\dhana\Downloads\NutriLense (1)\nutrilense")
ROOT = PROJ
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation"))

from nutrilense import ingredients as ING
from nutrilense.pipeline import analyze_image

DS = ROOT / "backend" / "data" / "eval_set"
gt = json.loads((DS / "ground_truth.json").read_text(encoding="utf-8"))
names = sorted([n for n, t in gt.items() if (t.get("ingredients_text") or "").strip()])[:10]

name_map = ING._get_name_to_ins()

total_fn = 0
ocr_misses = []
parser_misses = []

for name in names:
    t = gt[name]
    gt_ins = set(t.get("ins", []))
    if not gt_ins:
        continue
    data = (DS / "images" / name).read_bytes()
    res = analyze_image(data)
    ing = res["ingredients"]
    pred_raw = ing.get("raw", "")
    pred_ins = {c["code"] for c in ing.get("additives", [])}
    missed = gt_ins - pred_ins
    total_fn += len(missed)
    print(f"\n=== {name}  (gt={sorted(gt_ins)} pred={sorted(pred_ins)})")
    print(f"  OCR text head: {pred_raw[:200]!r}")
    for code in sorted(missed):
        low = pred_raw.lower()
        canon_code = code.lower()
        # direct code present in OCR text?
        code_in_ocr = re.search(r"\b" + re.escape(canon_code) + r"\b", low) is not None
        # name present in OCR text?
        name_in_ocr = False
        for nm, c in name_map.items():
            if c.lower() == canon_code and re.search(r"(?<![a-z])" + re.escape(nm) + r"(?![a-z])", low):
                name_in_ocr = True
                break
        if code_in_ocr or name_in_ocr:
            parser_misses.append((name, code, "code_in_ocr" if code_in_ocr else "name_in_ocr"))
            tag = "PARSER MISS"
        else:
            ocr_misses.append((name, code))
            tag = "OCR MISS"
        print(f"    {tag}: {code}  (code_in_ocr={code_in_ocr}, name_in_ocr={name_in_ocr})")

print(f"\n================ TOTAL FN = {total_fn}  (gt-pred union across 10 images)")
print(f"OCR misses ({len(ocr_misses)}):")
for n, c in ocr_misses:
    print(f"   {n}: {c}")
print(f"Parser misses ({len(parser_misses)}):")
for n, c, why in parser_misses:
    print(f"   {n}: {c}  ({why})")
