# Dataset guide (Indian labels)

No public dataset has bounding boxes for Indian nutrition tables, ingredient blocks and FSSAI marks. Use these in order.

## 1. Open Food Facts India (text + product photos)

```bash
cd backend
python scripts/fetch_off_india.py --max-pages 20 --out data/off_india_raw.jsonl      # polite API mode
#   or complete: download the OFF JSONL dump, then
python scripts/fetch_off_india.py --from-dump openfoodfacts-products.jsonl.gz --out data/off_india_raw.jsonl
python scripts/build_off_index.py --raw data/off_india_raw.jsonl --out data/off_india_index.jsonl      # for swap suggestions
python scripts/build_eval_set.py  --raw data/off_india_raw.jsonl --limit 200 --out data/eval_set        # photos + ground truth
```

- Licence: ODbL. Credit "Open Food Facts contributors" and share derived databases under the same licence.
- Contributor-entered; values can be wrong or incomplete. Products missing saturated fat, sodium or sugar are dropped by the index builder.
- Open Food Facts stores sodium in grams per 100 g; the builder converts to mg.
- The script was written against API v2 but could not be run offline when this project was built. Check the field names against https://openfoodfacts.github.io/openfoodfacts-server/api/ if a request fails.
- The methodology document says "25,000+ Indian products". Count what you actually download and report that number.

## 2. ICMR-NIN IFCT 2017

Published food-composition tables for raw ingredients. Not bundled (licence and PDF format). Use it as the authoritative lookup for ingredient-level questions if you extend the RAG stage; the current code does not read it.

## 3. NutriLense-IN-1K (your own benchmark)

1. Collect about 1,000 back-of-pack photos across: snacks, biscuits, dairy, noodles, cereals, sauces/pickles. Mix clean catalogue shots and real phone photos with glare, tilt and folds.
2. Annotate boxes `ROI_NIP`, `ROI_ING`, `ROI_LOGO`, `ROI_CODE` in Roboflow or Label Studio (export YOLOv8 format).
3. Write `ground_truth.json` (format in `evaluation/evaluate.py`): ingredient text, six core nutrients per 100 g, serving size, INS codes, veg mark.
4. Train the detector: `python scripts/train_roi.py --data <export folder>`.

Photograph only products you bought; do not redistribute images you do not own.

## 4. What the Open Food Facts evaluation set contains

`build_eval_set.py` downloads each product's nutrition-table photo and ingredient-list photo and writes `ground_truth.json`:

| Photo | Ground truth taken from Open Food Facts |
| --- | --- |
| `<code>_nutrition.jpg` | per-100 g energy, protein, sugars, fat, saturated fat, sodium (g converted to mg); serving size; only products whose data is entered "per 100 g" |
| `<code>_ingredients.jpg` | ingredient text (English entries only) and INS codes from the additive tags |

Limits you must state when reporting results: ground truth is contributor-typed (typos happen, added sugar is often missing and is then simply not scored); INS ground truth only lists additives OFF recognised, so recall is measured but precision is not; the FSSAI-mark accuracy line stays "n/a" because OFF has no mark labels (annotate marks yourself in step 3). Images are CC BY-SA contributor photos: credit "Open Food Facts contributors". Hand-check about 50 random entries and report the error rate you find.

## 5. Running the comparison

```bash
python evaluation/evaluate.py --dataset backend/data/eval_set --out results
# optional zero-shot LLM baseline (any OpenAI-compatible endpoint, e.g. local Ollama):
python evaluation/evaluate.py --dataset data/eval_set --out results --llm-url http://localhost:11434/v1/chat/completions --llm-model llama3
```

Outputs `results.json`, `results.md` and `hallucination_audit.csv`. Hallucination rate is a manual audit: count unsupported claims per answer.
