import csv
import re
import sys
sys.path.insert(0, r'C:\Users\dhana\Downloads\NutriLense (1)\nutrilense\backend')
from nutrilense import ingredients as ING

# Load a few images' OCR text to see what names generate FP codes
with open(r'C:\Users\dhana\Downloads\NutriLense (1)\nutrilense\backend\results_ingredients\vlm_final\per_image_details.csv') as f:
    r = csv.DictReader(f)
    rows = list(r)

fp_rows = [row for row in rows if int(row['ins_fp']) > 0]

# For each FP image, get the pred codes and see which ones are NOT explicit in GT
# but come from name matching
print("=== Detailed FP analysis ===\n")
for row in fp_rows[:15]:
    gt = set(x.strip() for x in row['gt_ins'].split(',') if x.strip() and row['gt_ins'] != 'none')
    pred = set(x.strip() for x in row['pred_ins'].split(',') if x.strip() and row['pred_ins'] != 'none')
    fp = pred - gt
    if fp:
        print(f"{row['image']}: FP codes = {sorted(fp)}")
        print(f"  GT: {sorted(gt)}")
        print(f"  Pred: {sorted(pred)}")
