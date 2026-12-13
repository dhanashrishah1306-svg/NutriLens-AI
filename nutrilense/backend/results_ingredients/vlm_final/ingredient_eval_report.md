# Ingredient Evaluation Report (User Workflow)

## Pipeline Stages
1. **Text Extraction**: OCR raw text from image vs ground truth ingredient text
2. **Code Mapping**: Extracted INS/additive codes vs ground truth INS codes
3. **Allergen Matching**: Allergen groups in GT vs detected in scanned ingredients

- **Total ingredient GT entries:** 148
- **Evaluated images:** 148
- **Skipped (no ingredient GT):** 134
- **Processing errors:** 0
- **Total runtime:** 1411.79s | **Mean latency:** 9.4949s

## Stage 1: Text Extraction Accuracy
| Metric | Value |
| :--- | :---: |
| CER (Char Error Rate, lower is better) | 0.2215 |
| WER (Word Error Rate, lower is better) | 0.3494 |

## Stage 2: Code Mapping Accuracy (INS codes)
| Metric | Value |
| :--- | :---: |
| INS Precision | 80.94% |
| INS Recall | 78.37% |
| INS F1 | 79.64% |
| TP / FP / FN | 395 / 93 / 109 |

## Stage 3: Allergen Presence Matching
| Metric | Value |
| :--- | :---: |
| Precision | 67.58% |
| Recall | 93.08% |
| F1 | 78.31% |
| TP / FP / FN / TN | 148 / 71 / 11 / 1352 |
| Exact-Match Accuracy | 64.19% (95/148) |
| Unable to determine | 0 |

## Missed Allergens (11 total)
See `missed_allergens.csv` and `per_image_details.csv` for full per-image details.