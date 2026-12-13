# NutriLense

Reads the back of an Indian packaged-food label (photo or typed values) and explains it in plain language:
INS additives, hidden sugar and palm/hydrogenated fat, allergens, a veg/non-veg mark check, share of the daily
limit per serve, a "high in fat, sugar or salt" flag, a heuristic 1-5 star rating, and verdicts for your own
conditions (diabetes, hypertension, celiac, lactose intolerance, vegetarian, vegan, specific allergies).

It implements the six-stage design in *NutriLense: System Architecture, Literature Survey & Research Methodology*,
plus the Common-Literature baseline and an evaluation harness for the comparison experiment.
This is a research prototype. It is **not medical advice** and never claims a food is allergy-safe.

## What works today

| Stage in the methodology | Status in this code |
| --- | --- |
| 1. Image enhancement | Upscale, specular-glare inpainting, optional perspective flattening, optional CLAHE/bilateral. TPS cylindrical de-warping is **not** implemented. |
| 2. ROI detection (YOLOv8-nano, 4 classes) | Training script + inference hook. **No trained weights shipped.** Default: text-based segmentation of OCR lines. |
| 3. Two-stream OCR + table rebuild | PaddleOCR / EasyOCR / Tesseract behind one interface. Table rebuilt by a rule-based parser (no LayoutLMv3 model). |
| 4. INS decoding, sugar/fat synonyms, veg cross-check | Working. 123-entry INS list, 50 sugar names, fat groups. FSSAI green/brown mark detector is an **experimental colour/shape heuristic**. |
| 5. RDA %, HFSS, star rating | Working, from the document's Formulas 1-3. Weights are **placeholders, not the official FSSAI INR**. |
| 6. Retrieval + re-ranking | TF-IDF (or BGE-M3) retrieval over an Open Food Facts India index you build, profile filtering, deterministic INR re-ranking. **No Qwen2-VL re-ranker.** Generic swap ideas work without any index. |
| Baseline + evaluation | Tesseract PSM 3 + regex + Random Forest/zero-shot hooks; `evaluation/evaluate.py` reports measured numbers only. |

Read `docs/RESEARCH_NOTES.md` before writing a paper from this: it lists what is measured, what is not, and
corrections to a few statements in the source document.

## Quick start

See **INSTALL.md** for the full guide (Windows 11 PowerShell first). Short version:

```powershell
.\scripts\setup.ps1            # Python venv + deps + npm install
.\scripts\run_backend.ps1      # http://127.0.0.1:8000  (API docs at /docs)
.\scripts\run_frontend.ps1     # http://localhost:5173
```

You need Python 3.10-3.12, Node.js 18+, and Tesseract (or PaddleOCR via `-WithPaddle`).
Typed input works with no OCR installed; try `samples/sample_text_input.json`.

### Real data (Open Food Facts India)

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\fetch_off_india.py --max-pages 20 --out data\off_india_raw.jsonl
.\.venv\Scripts\python.exe scripts\build_off_index.py --raw data\off_india_raw.jsonl --out data\off_india_index.jsonl   # healthier-swap suggestions
.\.venv\Scripts\python.exe scripts\build_eval_set.py --raw data\off_india_raw.jsonl --limit 200 --out data\eval_set     # real photos + ground truth
cd ..
backend\.venv\Scripts\python.exe evaluation\evaluate.py --dataset backend\data\eval_set --out results
```

The photos in `data/eval_set/images` are real Open Food Facts contributor photos; use them to try the app. Needs internet access.

## Project layout

```
backend/nutrilense/    engine: preprocess, ocr, roi, nip_parser, ingredients, scoring, profiles, recommend, pipeline, api
backend/nutrilense/knowledge/   INS list, sugar names, fats, allergens, animal-derived terms (editable JSON)
backend/nutrilense/datasets.py   Open Food Facts -> ground-truth conversion
backend/scripts/       fetch_off_india, build_off_index, build_eval_set, train_roi, train_baseline_rf
backend/tests/         42 tests (unittest/pytest); a small test-only label renderer lives in tests/synthetic_fixture.py
evaluation/            metrics.py, evaluate.py (NutriLense vs baseline)
frontend/              React + TypeScript + Vite + Tailwind
docs/                  ARCHITECTURE.md, RESEARCH_NOTES.md, DATASET_GUIDE.md
samples/               typed-input example (real label photos come from the dataset step below)
```

## API

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | OCR engines found, whether ROI weights / OFF index exist |
| `GET /api/profiles` | Available condition and allergy profile ids |
| `POST /api/analyze` | Multipart: `image`, `profiles` (JSON list), `flatten`, `enhance_contrast`, `product_name`, `category` |
| `POST /api/analyze-text` | JSON: `ingredients_text`, `nutrition_text` or `manual`, `profiles` |
| `GET /api/additives/{code}` | Look up one INS code |

## Honest limits

- OCR reads English/Latin text only; Hindi text on bilingual packs is ignored.
- Tiny print, curved bottles and heavy glare reduce accuracy; always check the pack.
- Thresholds (50 g added sugar, 22 g saturated fat, 2,000 mg sodium, HFSS at 10%) follow the methodology document and are editable in `backend/nutrilense/config.py`. Verify them against current ICMR-NIN / FSSAI publications.
- The INS list is a curated subset, not the full FSSAI schedule. Unknown codes are reported as unknown.
- Open Food Facts data is crowd-sourced and licensed ODbL: credit "Open Food Facts contributors".
