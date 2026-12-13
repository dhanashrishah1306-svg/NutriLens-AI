# Ingredient Evaluation Report (User Workflow)

## Pipeline Stages
1. **Text Extraction**: OCR raw text from image vs ground truth ingredient text
2. **Code Mapping**: Extracted INS/additive codes vs ground truth INS codes
3. **Allergen Matching**: Allergen groups in GT vs detected in scanned ingredients

- **Total ingredient GT entries:** 148
- **Evaluated images:** 148
- **Skipped (no ingredient GT):** 134
- **Processing errors:** 0
- **Total runtime:** 219.73s | **Mean latency:** 1.4776s

## Stage 1: Text Extraction Accuracy
| Metric | Value |
| :--- | :---: |
| CER (Char Error Rate, lower is better) | 0.8721 |
| WER (Word Error Rate, lower is better) | 0.9158 |

## Stage 2: Code Mapping Accuracy (INS codes)
| Metric | Value |
| :--- | :---: |
| INS Precision | 74.14% |
| INS Recall | 8.53% |
| INS F1 | 15.30% |
| TP / FP / FN | 43 / 15 / 461 |

## Stage 3: Allergen Presence Matching
| Metric | Value |
| :--- | :---: |
| Precision | 91.18% |
| Recall | 19.50% |
| F1 | 32.12% |
| TP / FP / FN / TN | 31 / 3 / 128 / 378 |
| Exact-Match Accuracy | 12.16% (18/148) |
| Unable to determine | 0 |

## Missed Allergens (128 total)
See `missed_allergens.csv` and `per_image_details.csv` for full per-image details.