# Ingredient Evaluation Report (User Workflow)

## Pipeline Stages
1. **Text Extraction**: OCR raw text from image vs ground truth ingredient text
2. **Code Mapping**: Extracted INS/additive codes vs ground truth INS codes
3. **Allergen Matching**: Allergen groups in GT vs detected in scanned ingredients

- **Total ingredient GT entries:** 5
- **Evaluated images:** 5
- **Skipped (no ingredient GT):** 277
- **Processing errors:** 0
- **Total runtime:** 17.79s | **Mean latency:** 3.5448s

## Stage 1: Text Extraction Accuracy
| Metric | Value |
| :--- | :---: |
| CER (Char Error Rate, lower is better) | 0.4758 |
| WER (Word Error Rate, lower is better) | 0.848 |

## Stage 2: Code Mapping Accuracy (INS codes)
| Metric | Value |
| :--- | :---: |
| INS Precision | 100.00% |
| INS Recall | 7.69% |
| INS F1 | 14.29% |
| TP / FP / FN | 1 / 0 / 12 |

## Stage 3: Allergen Presence Matching
| Metric | Value |
| :--- | :---: |
| Precision | 100.00% |
| Recall | 100.00% |
| F1 | 100.00% |
| TP / FP / FN / TN | 3 / 0 / 0 / 52 |
| Exact-Match Accuracy | 100.00% (5/5) |
| Unable to determine | 0 |

## Missed Allergens (0 total)
See `missed_allergens.csv` and `per_image_details.csv` for full per-image details.