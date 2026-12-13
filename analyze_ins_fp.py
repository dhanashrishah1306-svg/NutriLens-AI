import csv
from collections import Counter

with open(r'C:\Users\dhana\Downloads\NutriLense (1)\nutrilense\backend\results_ingredients\vlm_final\per_image_details.csv') as f:
    r = csv.DictReader(f)
    rows = list(r)

fp_rows = [row for row in rows if int(row['ins_fp']) > 0]
print(f"Total rows: {len(rows)}, rows with INS FP: {len(fp_rows)}")
print(f"Total INS FP: {sum(int(row['ins_fp']) for row in fp_rows)}")
print()

all_fp_codes = Counter()
for row in fp_rows:
    gt = set(x.strip() for x in row['gt_ins'].split(',') if x.strip() and row['gt_ins'] != 'none')
    pred = set(x.strip() for x in row['pred_ins'].split(',') if x.strip() and row['pred_ins'] != 'none')
    fp = pred - gt
    for code in fp:
        all_fp_codes[code] += 1

print("Top 25 INS FP codes across all images:")
for code, count in all_fp_codes.most_common(25):
    print(f"  {code}: {count} times")

print()
print("Sample images with FP codes:")
for row in fp_rows[:20]:
    print(f"  {row['image']}: gt={row['gt_ins']} pred={row['pred_ins']} fp={row['ins_fp']}")
