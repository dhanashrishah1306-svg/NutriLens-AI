import csv
from collections import Counter

rows = list(csv.DictReader(open('per_image_details.csv', encoding='utf-8')))
print(f'Total rows: {len(rows)}')

status_counts = Counter(r['status'] for r in rows)
print('\nStatus distribution:')
for s, c in status_counts.most_common():
    print(f'  {s}: {c}')

no_text = [r for r in rows if r['n_items'] == '0' or r['cer'] == '1.0']
print(f'\nImages with no/garbled OCR text: {len(no_text)}')

ins_miss_no_pred = [r for r in rows if r['gt_ins'] not in ('', 'none_in_gt', 'none_detected') and r['pred_ins'] in ('', 'none_detected')]
print(f'Images with GT INS codes but zero predictions: {len(ins_miss_no_pred)}')
for r in ins_miss_no_pred[:10]:
    print(f'  {r["image"]}: GT={r["gt_ins"]}, pred={r["pred_ins"]}, status={r["status"]}, CER={r["cer"]}')

allergen_ocr_fail = [r for r in rows if int(r['allergen_fn']) > 0 and r['status'] in ('Unable to determine', 'Not identified as an allergen')]
print(f'\nAllergen FN with OCR-failure status: {len(allergen_ocr_fail)}')
for r in allergen_ocr_fail[:10]:
    print(f'  {r["image"]}: GT={r["gt_allergens"]}, pred={r["pred_allergens"]}, status={r["status"]}')
