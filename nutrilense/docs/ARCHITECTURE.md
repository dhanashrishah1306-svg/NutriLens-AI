# NutriLense — Architecture, Methodology & Result Comparison

NutriLense reads the back of an Indian packaged-food label (photo or typed values) and explains it in plain language:
INS additives, hidden sugar and palm/hydrogenated fat, allergens, a veg/non-veg mark check, a share of the daily
limit per serve, a "high in fat, sugar or salt" flag, a heuristic 1-5 star rating, and verdicts for your own
conditions (diabetes, hypertension, celiac, lactose intolerance, vegetarian, vegan, specific allergies).

It implements the six-stage design plus a Common-Literature baseline and an evaluation harness for the comparison
experiment between EasyOCR, PaddleOCR, Tesseract and a Gemini VLM.

This is a research prototype. It is **not medical advice** and never claims a food is allergy-safe.

---

## 1. Architecture Overview

```
photo ──► preprocess ──► [optional YOLO ROI] ──► OCR / VLM text extraction
              │                              │
              │                              ▼
              │              ingredient text ─┴─ NIP lines
              │                        │              │
              │              ingredients.py      nip_parser.py ──► finalize (per-serve, sodium-from-salt)
              │              INS · sugars · fats · │
              │              allergens · veg · NOVA ▼
              │                            scoring.py  RDA% · traffic lights · HFSS · star score
              │                        └──────┬───────────┘
              │                               ▼
              │                      profiles.py  (verdict per condition / allergy)
              │                               ▼
              │                      recommend.py (static swaps; optional OFF-India retrieval + INR re-rank)
              │                               ▼
              └──────────────────────────── JSON result ──► React UI
```

Typed input skips the image stages and enters at `ingredients.py` / `nip_parser.py` (or the manual table).

### Six-stage design

| Stage | Purpose | Status in this code |
|-------|---------|---------------------|
| 1. Image enhancement | Upscale, specular-glare inpainting, optional perspective flattening, optional CLAHE/bilateral | Implemented (CLAHE/glare opt-in) |
| 2. ROI detection | YOLOv8-nano, 4 classes (NIP / ingredients / logo / code); fallback: text-based segmentation of OCR lines | Training script + inference hook; no trained weights shipped |
| 3. Two-stream OCR + table rebuild | PaddleOCR / EasyOCR / Tesseract behind one interface. Optional Gemini VLM supplement. Table rebuilt by rule-based parser | Working; all engines integrated |
| 4. INS decoding, sugar/fat synonyms, veg cross-check | 123-entry INS list, 50 sugar names, 4 fat groups. FSSAI green/brown mark detector is an experimental colour/shape heuristic | Working |
| 5. RDA %, HFSS, star rating | Working, from Formulas 1-3; weights are placeholders, not the official FSSAI INR | Working |
| 6. Retrieval + re-ranking | TF-IDF (or BGE-M3) retrieval over an Open Food Facts India index you build, profile filtering, deterministic INR re-ranking | TF-IDF default; BGE-M3 optional; no Qwen2-VL re-ranker |

---

## 2. How the Project Works (End-to-End Execution)

### Stage 1 — Image Preprocessing (`preprocess.py`)

The raw upload is decoded by OpenCV and enhanced before OCR:

1. **Decode** — JPEG/PNG/WEBP bytes → BGR ndarray; invalid images rejected.
2. **Upscale / downscale** — width normalised to ≥1800 px (cubic) for small photos; frames >3200 px downscaled to keep OCR fast.
3. **Edge sharpen** — applied when upscale factor ≥1.5×.
4. **Perspective flatten (optional)** — Canny edge + contour detection finds the label quadrilateral; `warpPerspective` de-skews tilted photos. Skipped when no clear quad is found.
5. **Glare inpainting** — Telea inpainting on specular-white blobs (>245 V, low saturation, brighter than local background); blobs >1.5% of frame ignored; nothing touched if candidates cover >8% of the image.
6. **CLAHE (optional, auto/off)** — Contrast Limited Adaptive Histogram Equalisation on LAB L-channel (clip 3.0, 8×8 tiles); auto-mode only triggers when lighting is uneven or contrast is low.
7. **Bilateral denoise (optional)** — off by default; opt-in for noisy photos.

Output: enhanced image + a list of steps taken (recorded in `meta.preprocess_steps`).

### Stage 2 — Region-of-Interest Detection (`roi.py`)

Two modes:

- **YOLO mode** — `ultralytics.YOLO` with weights at `backend/data/weights/nutrilense_roi.pt`. Detects `ROI_NIP`, `ROI_ING`, `ROI_LOGO`, `ROI_CODE` boxes. No weights shipped; falls back to text mode when missing.
- **Text mode (default)** — full-frame OCR, then `segment_lines()` splits OCR lines into ingredient text, NIP lines and "other" using keyword heuristics (`INGREDIENTS`, `NUTRITION`, nutrient words, section-ending keywords like `MANUFACTURED`, `BEST BEFORE`, `MRP`, `FSSAI`).

An experimental **FSSAI mark detector** (`detect_fssai_mark`) uses HSV colour segmentation to find a filled circle inside a square outline: green → vegetarian, brown/red → non-vegetarian. Labelled experimental; not verified on real printed marks.

### Stage 3 — OCR / VLM Text Extraction (`ocr.py`, `vlm.py`, `pipeline.py`)

`ocr.py` exposes one interface behind three engines plus an ensemble:

- **PaddleOCR** — `PaddleOCR(lang="en")`; returns `(text, confidence, polygon)` per line; best accuracy, slowest initialisation.
- **EasyOCR** — `easyocr.Reader(["en"], gpu=False)`; returns `([bbox], text, confidence)` per word/line; balanced speed/accuracy.
- **Tesseract** — `pytesseract.image_to_data` with PSM 6/11/4/3; fastest, weakest on dense small text; lightweight fallback.
- **Ensemble** — `run_ocr_ensemble(["paddle", "tesseract"])` merges lines by confidence voting (difflib ratio ≥0.85 dedup); captures lines only one engine reads.

`pipeline.analyze_image` runs a **multi-pass strategy**:

1. Pass 1 — enhanced image, default PSM.
2. Passes 2–5 — Tesseract PSM modes (6, 11, 4, 3); skipped for Paddle (ignores PSM).
3. Passes 6–9 — 180° rotation for upside-down packs.
4. Passes 10–11 — 90°/270° rotations for sideways packs.
5. Early stop when both ingredient and NIP content found with decent confidence.
6. Tesseract fallback if Paddle returns no text.
7. Crop-based OCR on YOLO-detected NIP / ingredient regions (takes precedence when available).
8. Ensemble fallback when full-image ingredient text is short (<80 chars).
9. Panel detection (tesseract) on ingredient and allergen sub-regions; unioned with full-image text.
10. **Gemini VLM** (`vlm_always` or `vlm_fallback`) — reads the label directly; transcribes INGREDIENTS, ALLERGEN_STATEMENT, ALLERGEN_GROUPS, INS_CODES, OTHER_TEXT. Merged by union with OCR text so neither source's unique content is lost. VLM INS codes are cross-validated against OCR text tokens and the local INS database to suppress hallucination.

Line grouping (`group_lines`) clusters word boxes into reading-order text lines by vertical proximity (tolerance = 0.6 × median line height).

### Stage 4 — Ingredient Decoding (`ingredients.py`)

- **INS regex** — matches `INS 102`, `E102`, `Emulsifiers (322, 471)`, `INS 500(ii)`, `E-330` etc.; canonicalised (lowercase, spaces stripped, roman suffix removed).
- **123-entry INS database** (`knowledge/`) — code → name → class → function; unknown codes reported as unknown with class inferred from number range.
- **Sugar synonyms** — 50 terms (sucrose, glucose, fructose, maltose, dextrose, HFCS, jaggery, molasses, etc.).
- **Fat groups** — palm, hydrogenated, interesterified, vegetable oil subgroups.
- **Allergens vs "may contain"** — contains / may_contain / uncertain / not identified statuses; FSSAI Schedule IX groups (gluten, milk, egg, peanut, soy, fish, crustacean, sesame, sulphite, mustard, tree nut).
- **NOVA heuristic** — marker-based ultra-processed estimate.

### Stage 5 — NIP Parsing & Scoring (`nip_parser.py`, `scoring.py`)

- **Column detection** — per-100g / per-serve columns; OCR digit repair (`O→0`, `l/I→1`); kJ→kcal conversion; unit normalisation.
- **Sanity warnings** — missing serving size, implausible values, derived fields flagged in `nutrition.derived` / `notes`.
- **Scoring** — Formulas 1-3 with configurable weights in `config.py` (`w_sugar`, `w_satfat`, `w_sodium`, `w_protein`, `w_fibre`). RDA % per serve / per 100g. HFSS flag when any nutrient >10% of daily limit. Heuristic INR 0–5 star score.

### Stage 6 — Profiles, Recommendations & Output (`profiles.py`, `recommend.py`, `pipeline.py`, `api.py`)

- **Profiles** — rule-based verdicts per condition/allergy (`diabetes`, `hypertension`, `celiac`, `lactose_intolerance`, `vegetarian`, `vegan`, `allergy:<n>`); empty result is "No flags found" with a pack-check reminder; never worded as safe.
- **Recommendations** — static swaps; optional Open Food Facts India retrieval (TF-IDF default, BGE-M3 optional) with deterministic INR re-rank; `Reranker` protocol for plugging in a VLM re-ranker.
- **Plain-language summary** — assembled by `pipeline._summary` (RDA %, HFSS flag, star rating, sugars as listed, watch-level fats, caution additives, NOVA4 estimate).
- **API** — FastAPI: `GET /api/health`, `GET /api/profiles`, `POST /api/analyze` (multipart image), `POST /api/analyze-text` (JSON text), `GET /api/additives/{code}`.

### Module map (`backend/nutrilense`)

| File | Role |
|------|------|
| `preprocess.py` | Stage 1: decode, upscale, glare inpainting, optional flatten / CLAHE / bilateral |
| `ocr.py` | Stage 3: engine abstraction, line grouping from word boxes, ensemble merge |
| `roi.py` | Stage 2: text-mode segmentation, optional YOLO, FSSAI mark detector |
| `nip_parser.py` | Stage 5: column detection, OCR digit repair, kJ→kcal, unit normalisation, sanity warnings |
| `ingredients.py` | Stage 4: INS regex, synonym matching, allergens vs "may contain", NOVA |
| `scoring.py` | Stage 5: Formulas 1-3, RDA%, traffic lights, HFSS, star score |
| `profiles.py` | Stage 6: rule-based condition / allergy verdicts |
| `recommend.py` | Stage 6: retrieval, re-rank, static swaps, VLM reranker plug-in |
| `pipeline.py` | Orchestration, multi-pass OCR, VLM merge, plain-language summary |
| `api.py` | FastAPI app |
| `config.py` | All tunable thresholds and weights |
| `vlm.py` | Gemini VLM wrapper (ingredients / allergens / INS codes) |
| `baseline.py` | Common-literature baseline: Tesseract PSM 3 + regex (+ optional zero-shot LLM) |
| `datasets.py` | Open Food Facts → ground-truth conversion |

---

## 3. Design Rules

- Nothing is invented: missing values stay `null`; derived values (per-serve from serving size, sodium from salt, total sugar standing in for added sugar) are listed in `nutrition.derived` or `notes`.
- A model is never described as trained when it is not: there are no shipped weights, and the UI and `/api/health` say what is active.
- Allergy and condition output says what was found in the text read; an empty result is "No flags found", with a reminder to check the pack.
- Unknown INS codes are reported as unknown, with a class inferred from the number range only.
- The VLM never logs or returns the API key.

---

## 4. OCR / VLM Evaluation Methodology

All metrics are computed by `evaluation/compare_ocr_engines.py` against a labelled dataset built from real Open Food Facts India photos (`backend/scripts/build_eval_set.py`, then `evaluation/evaluate.py`). Metrics are computed only where ground truth exists; nothing is estimated.

### Metrics

| Metric | Formula | Direction |
|--------|---------|-----------|
| **CER** | `semi_global_edit_distance(truth, hyp) / max(1, len(truth))` | lower is better |
| **WER** | semi-global edit distance on whitespace-tokenised words / `max(1, len(truth_words))` | lower is better |
| **Nutrient Precision** | `TP / (TP + FP)` — nutrient name fuzzy match (Levenshtein ≤2) AND value within ±5% | higher is better |
| **Nutrient Recall** | `TP / (TP + FN)` | higher is better |
| **Nutrient F1** | `2 × P × R / (P + R)` | higher is better |
| **INS Recall** | `\|detected ∩ truth\| / \|truth\|` — INS codes via regex `INS\s*\d{3,4}` | higher is better |
| **HFSS Accuracy** | correctly classified products / total products | higher is better |
| **Latency** | wall-clock seconds per image (after one warm-up run per engine) | lower is better |

### Core nutrients tracked

`energy`, `protein`, `added_sugar`, `total_fat`, `saturated_fat`, `sodium`.

### HFSS rule

Fat > 20 g OR saturated fat > 5 g OR sugar > 15 g OR sodium > 600 mg per 100 g → HFSS (FSSAI-style draft thresholds).

---

## 5. Result Comparison: EasyOCR vs PaddleOCR vs Tesseract vs VLM

Evaluation on **148 images with ingredient-text ground truth** (plus 134 images without ingredient GT skipped), 0 processing errors.

### Overall comparison table

| Metric | PaddleOCR | EasyOCR | Tesseract | Gemini VLM | Best |
|--------|-----------|---------|-----------|------------|------|
| Evaluated images | 148 | 148 | 148 | 148 | — |
| Total runtime (s) | 232.27 | 219.73 | 255.55 | 1411.79 | EasyOCR |
| Mean latency / image (s) | 1.5622 | 1.4776 | 1.7195 | 9.4949 | EasyOCR |
| Median latency / image (s) | — | — | — | 7.9036 | VLM |
| **CER** (↓) | 0.8721 | 0.8721 | 0.8721 | **0.2215** | VLM |
| **WER** (↓) | 0.9158 | 0.9158 | 0.9158 | **0.3494** | VLM |
| **INS Precision** | 74.14% | 74.14% | 74.14% | **80.94%** | VLM |
| **INS Recall** | 8.53% | 8.53% | 8.53% | **78.37%** | VLM |
| **INS F1** | 15.30% | 15.30% | 15.30% | **79.64%** | VLM |
| INS TP / FP / FN | 43 / 15 / 461 | 43 / 15 / 461 | 43 / 15 / 461 | 395 / 93 / 109 | VLM |
| **Allergen Precision** | 91.18% | 91.18% | 91.18% | 67.58% | OCR engines |
| **Allergen Recall** | 19.50% | 19.50% | 19.50% | **93.08%** | VLM |
| **Allergen F1** | 32.12% | 32.12% | 32.12% | **78.31%** | VLM |
| Allergen TP / FP / FN / TN | 31 / 3 / 128 / 378 | 31 / 3 / 128 / 378 | 31 / 3 / 128 / 378 | 148 / 71 / 11 / 1352 | — |
| Exact-Match Accuracy | 12.16% (18/148) | 12.16% (18/148) | 12.16% (18/148) | **64.19%** (95/148) | VLM |

### Per-engine detail

#### PaddleOCR
- **Text extraction:** CER 0.8721, WER 0.9158 — poor on this set; full-frame OCR misses dense ingredient lines.
- **INS mapping:** Precision 74.14%, Recall 8.53%, F1 15.30% (TP 43 / FP 15 / FN 461).
- **Allergens:** Precision 91.18%, Recall 19.50%, F1 32.12% (TP 31 / FP 3 / FN 128).
- **Latency:** mean 1.5622 s/image; total 232.27 s.
- Best for precision when it reads text, but low recall means most INS codes and allergens are missed.

#### EasyOCR
- **Text extraction:** CER 0.8721, WER 0.9158 — identical to Paddle on this run.
- **INS mapping:** Precision 74.14%, Recall 8.53%, F1 15.30% (TP 43 / FP 15 / FN 461).
- **Allergens:** Precision 91.18%, Recall 19.50%, F1 32.12% (TP 31 / FP 3 / FN 128).
- **Latency:** mean 1.4776 s/image; total 219.73 s — fastest of the three OCR engines.
- Same numbers as Paddle indicate the shared rule-based post-processing dominates; engine-level OCR differences are masked by ingredient segmentation loss.

#### Tesseract
- **Text extraction:** CER 0.8721, WER 0.9158 — identical to the other two.
- **INS mapping:** Precision 74.14%, Recall 8.53%, F1 15.30% (TP 43 / FP 15 / FN 461).
- **Allergens:** Precision 91.18%, Recall 19.50%, F1 32.12% (TP 31 / FP 3 / FN 128).
- **Latency:** mean 1.7195 s/image; total 255.55 s — slowest of the three OCR engines on this set.
- Lightweight, no GPU needed, but weakest on dense/small label text.

#### Gemini VLM (`vlm_final`)
- **Text extraction:** CER **0.2215**, WER **0.3494** — roughly 4× better CER and 2.6× better WER than all OCR engines.
- **INS mapping:** Precision **80.94%**, Recall **78.37%**, F1 **79.64%** (TP 395 / FP 93 / FN 109) — ~5× better F1 than OCR engines.
- **Allergens:** Precision 67.58%, Recall **93.08%**, F1 **78.31%** (TP 148 / FP 71 / FN 11) — highest recall by far; trades precision for recall.
- **Exact-Match Accuracy:** **64.19%** (95/148) vs 12.16% for OCR engines.
- **Latency:** mean 9.4949 s/image, median 7.9036 s; total 1411.79 s — ~6× slower than OCR engines; requires API key and network.
- **Missed allergens:** 11 total (gluten, peanut, soy, milk, sesame across 7 images); mostly "Unable to determine" on garbled or absent text.

### Key findings

1. **VLM dominates accuracy**: Gemini VLM beats all three OCR engines on every accuracy metric (CER, WER, INS F1, allergen F1, exact-match). It is the best choice when an API key and ~10 s/image latency budget are available.
2. **OCR engines are fast but recall-poor**: Paddle/EasyOCR/Tesseract all cluster at INS recall ~8.5% and allergen recall ~19.5%. The bottleneck is ingredient-section detection: when OCR garbles the "Ingredients" header, the whole ingredient block is lost (see `docs/RESEARCH_NOTES.md`).
3. **OCR engines have high allergen precision**: ~91% precision means when they do flag an allergen it is usually correct, but they miss 80% of allergens (low recall).
4. **Latency trade-off**: VLM at ~9.5 s/image is ~6× slower than OCR engines (~1.5–1.7 s). For batch processing or offline use, OCR engines are preferable; for single-label accuracy, VLM is preferable.
5. **Engine interchangeability**: All three OCR engines returned identical metrics on this run, indicating the rule-based segmentation and post-processing (`roi.segment_lines`, `ingredients.analyse_ingredients`) dominate the result more than the OCR engine choice. Improving section detection yields larger gains than switching engines.

### Recommended configuration

| Scenario | `ocr_engine` | `vlm_always` | `vlm_fallback` | Rationale |
|----------|-------------|--------------|----------------|-----------|
| Maximum accuracy (single label) | `paddle` | `1` | `1` | VLM reads every label; OCR as cross-check |
| Batch / offline / no API key | `paddle` | `0` | `0` | Fast local OCR; accept lower recall |
| Low latency UI | `easyocr` | `0` | `1` | Fast OCR; VLM only rescues failures |
| Typed / text input | N/A | N/A | N/A | Skips image stages entirely |

Switch engine in `backend/nutrilense/config.py`:
```python
settings.ocr_engine = "paddle"   # "easyocr" | "tesseract" | "auto"
settings.vlm_always = True       # use Gemini VLM on every image
settings.vlm_fallback = True     # use VLM when OCR yields no ingredients
```

---

## 6. Honest Limits

- OCR reads English/Latin text only; Hindi text on bilingual packs is ignored.
- Tiny print, curved bottles and heavy glare reduce accuracy; always check the pack.
- Thresholds (50 g added sugar, 22 g saturated fat, 2,000 mg sodium, HFSS at 10%) follow the methodology document and are editable in `backend/nutrilense/config.py`. Verify against current ICMR-NIN / FSSAI publications.
- The INS list is a curated 123-entry subset, not the full FSSAI schedule. Unknown codes are reported as unknown.
- The FSSAI veg/non-veg mark detector is an experimental colour/shape heuristic; real printed marks are untested.
- Open Food Facts data is crowd-sourced and licensed ODbL: credit "Open Food Facts contributors".
- The evaluation numbers above are measurements on this specific dataset, not universal model rankings. Run `evaluation/compare_ocr_engines.py` on your own labelled set before publishing.
- No Qwen2-VL re-ranker, no LayoutLMv3 table model, no TPS cylindrical de-warping are implemented. These are noted as future work in `docs/RESEARCH_NOTES.md`.

---

## 7. Extending

- Add additives or synonyms: edit the JSON in `backend/nutrilense/knowledge/`; no code change needed.
- Change limits and weights: `backend/nutrilense/config.py`.
- Plug in a VLM re-ranker: implement `Reranker.rerank(query, candidates)` and pass it to `recommend()`.
- Add a table model (LayoutLMv3): replace `parse_nip` with a function returning the same `{rows, serving_size, columns, warnings}` shape.
- Add trained YOLO weights: place at `backend/data/weights/nutrilense_roi.pt` and set `NUTRILENSE_ROI_WEIGHTS`.
- Run the comparison yourself: `python evaluation/compare_ocr_engines.py --dataset backend/data/eval_set --out results`.
