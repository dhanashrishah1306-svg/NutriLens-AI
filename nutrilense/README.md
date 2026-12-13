# NutriLense – AI-Powered Indian Food Label Analyzer

## 1. Project Overview

**NutriLense** is an AI-powered food label analysis system designed to help users understand the nutritional information and ingredients present in packaged food products in India.

Users can upload an image of a packaged food label or manually enter its ingredient and nutritional information. The system analyzes the label and presents the results in simple, understandable language.

NutriLense identifies:

- INS additive codes and their simplified names.
- Hidden sources of sugar.
- Palm oil and hydrogenated fat ingredients.
- Declared allergens and possible cross-contamination warnings.
- Vegetarian and non-vegetarian indicators.
- Nutritional values and percentage of recommended daily intake (RDA) per serving.
- High Fat, Sugar and Salt (HFSS) indicators.
- A heuristic nutritional rating from 1–5 stars.
- Personalized food suitability verdicts based on user profiles.

Supported profiles include diabetes, hypertension, celiac disease, lactose intolerance, vegetarianism, veganism and specific food allergies.

> **Research prototype disclaimer:** NutriLense is an experimental research project, not a medical diagnostic tool. Its results should not replace professional medical advice or direct verification of food packaging. It never guarantees that a product is allergy-safe.

---

## 2. Key Features

| Feature | Description |
|---|---|
| Food label scanning | Analyzes uploaded food-label images. |
| OCR and VLM extraction | Extracts ingredient and nutritional information using OCR engines and Gemini VLM. |
| Additive identification | Decodes INS codes using a curated database. |
| Hidden ingredient detection | Identifies sugar synonyms and palm or hydrogenated fat groups. |
| Allergen detection | Identifies declared allergens and may-contain warnings. |
| Vegetarian verification | Performs an experimental FSSAI mark check. |
| Nutritional analysis | Calculates RDA percentages and nutritional indicators. |
| HFSS detection | Flags products using configurable nutritional thresholds. |
| Personalized recommendations | Evaluates products against user-defined dietary profiles. |
| Product retrieval | Retrieves and re-ranks alternative products using an Open Food Facts India index. |
| Manual input | Allows users to analyze typed ingredient and nutrition information without image processing. |

---

## 3. System Architecture

NutriLense follows a six-stage processing pipeline.

### 3.1 Overall Workflow

```text
                  FOOD LABEL IMAGE
                         |
                         v
                1. IMAGE ENHANCEMENT
                         |
                         v
                  2. ROI DETECTION
                  (Optional YOLO)
                         |
                         v
              3. OCR / VLM EXTRACTION
                         |
                 +-------+-------+
                 |               |
                 v               v
          INGREDIENT TEXT     NIP TEXT
                 |               |
                 v               v
          4. INGREDIENT       5. NUTRITION
             ANALYSIS           PARSING
                 |               |
                 v               v
          INS / SUGAR /      RDA / HFSS /
          FAT / ALLERGENS    STAR SCORING
                 |               |
                 +-------+-------+
                         |
                         v
                6. PROFILE ANALYSIS
                 AND RECOMMENDATIONS
                         |
                         v
                   JSON RESPONSE
                         |
                         v
                     REACT UI
```

**Manual text input:** Users can bypass image enhancement, ROI detection and OCR by entering ingredient and nutritional information directly.

### 3.2 Six-Stage Design

| Stage | Component | Purpose | Implementation Status |
|---|---|---|---|
| 1 | Image enhancement | Upscaling, glare inpainting, optional perspective flattening, CLAHE and bilateral filtering. | Working; CLAHE and glare correction are optional. |
| 2 | ROI detection | Detects NIP, ingredients, logo and code regions using YOLOv8-nano. | Training script and inference hook available; no trained weights shipped. |
| 3 | OCR and table reconstruction | Extracts text using PaddleOCR, EasyOCR, Tesseract and optional Gemini VLM. | Working; all engines integrated. |
| 4 | Ingredient analysis | Identifies INS codes, sugar and fat synonyms, allergens, vegetarian indicators and NOVA information. | Working. |
| 5 | Nutritional scoring | Calculates RDA percentages, traffic-light indicators, HFSS flags and star ratings. | Working; scoring weights are placeholders. |
| 6 | Retrieval and recommendations | Retrieves alternatives and applies profile-based filtering and re-ranking. | TF-IDF available by default; BGE-M3 optional. |

---

## 4. Technology Stack and Module Structure

### 4.1 Backend Modules

Location: `backend/nutrilense/`

| File | Responsibility |
|---|---|
| `preprocess.py` | Image decoding, upscaling, glare inpainting and optional image enhancement. |
| `roi.py` | Text-based segmentation, optional YOLO inference and FSSAI mark detection. |
| `ocr.py` | OCR engine abstraction, line grouping and ensemble merging. |
| `nip_parser.py` | Nutrition table parsing, column detection, OCR digit repair, unit normalization and sanity checks. |
| `ingredients.py` | INS code recognition, ingredient synonyms, allergen detection and NOVA classification. |
| `scoring.py` | RDA calculations, traffic-light indicators, HFSS classification and star scoring. |
| `profiles.py` | Rule-based food suitability checks for conditions and allergies. |
| `recommend.py` | Product retrieval, re-ranking, static alternatives and VLM reranker integration. |
| `pipeline.py` | Coordinates image processing, OCR, VLM merging and final result generation. |
| `api.py` | FastAPI application and API endpoints. |
| `config.py` | Configurable thresholds, model settings and scoring weights. |
| `vlm.py` | Gemini VLM integration for ingredient, allergen and INS extraction. |
| `baseline.py` | Common-literature baseline using Tesseract PSM 3, regex and optional zero-shot LLM. |
| `datasets.py` | Converts Open Food Facts data into evaluation ground truth. |

### 4.2 Knowledge Base

Location: `backend/nutrilense/knowledge/`

Contains editable JSON resources for:

- INS additive codes.
- Sugar synonyms.
- Fat categories.
- Allergen groups.
- Animal-derived ingredients and terminology.

The current implementation includes a curated list of 123 INS entries, 50 sugar names and four fat groups.

### 4.3 Frontend

The frontend is developed using:

- React
- TypeScript
- Vite
- Tailwind CSS

It provides the user interface for image uploads, profile selection, label analysis and result visualization.

### 4.4 Supporting Directories

| Directory | Purpose |
|---|---|
| `backend/scripts/` | Dataset preparation, index building, ROI training and baseline training scripts. |
| `backend/tests/` | Unit tests and synthetic food-label generation. |
| `evaluation/` | Evaluation scripts and metric calculations. |
| `frontend/` | React application. |
| `docs/` | Architecture, research notes and dataset documentation. |
| `samples/` | Typed-input examples. |

---

## 5. OCR and VLM Evaluation

### 5.1 Evaluation Dataset

The OCR and VLM systems were evaluated on a dataset containing:

- 148 images with ingredient-text ground truth.
- 134 additional images without ingredient ground truth, excluded from evaluation.
- Zero processing errors among the evaluated images.

All metrics are calculated only where ground truth is available. No missing values are estimated.

### 5.2 Overall Performance Comparison

| Metric | PaddleOCR | EasyOCR | Tesseract | Gemini VLM |
|---|---:|---:|---:|---:|
| Evaluated images | 148 | 148 | 148 | 148 |
| Total runtime (s) | 232.27 | 219.73 | 255.55 | 1411.79 |
| Mean latency/image (s) | 1.5622 | 1.4776 | 1.7195 | 9.4949 |
| CER ↓ | 0.8721 | 0.8721 | 0.8721 | 0.2215 |
| WER ↓ | 0.9158 | 0.9158 | 0.9158 | 0.3494 |
| INS Precision | 74.14% | 74.14% | 74.14% | 80.94% |
| INS Recall | 8.53% | 8.53% | 8.53% | 78.37% |
| INS F1 | 15.30% | 15.30% | 15.30% | 79.64% |
| INS TP / FP / FN | 43 / 15 / 461 | 43 / 15 / 461 | 43 / 15 / 461 | 395 / 93 / 109 |
| Allergen Precision | 91.18% | 91.18% | 91.18% | 67.58% |
| Allergen Recall | 19.50% | 19.50% | 19.50% | 93.08% |
| Allergen F1 | 32.12% | 32.12% | 32.12% | 78.31% |
| Exact-match accuracy | 12.16% (18/148) | 12.16% (18/148) | 12.16% (18/148) | 64.19% (95/148) |

### 5.3 Key Findings

**1. Gemini VLM achieves higher extraction accuracy.**

Gemini VLM outperforms the three OCR engines across the reported accuracy metrics, including CER, WER, INS F1, allergen F1 and exact-match accuracy.

**2. Traditional OCR engines are faster but have low recall.**

PaddleOCR, EasyOCR and Tesseract achieve approximately 8.53% INS recall and 19.50% allergen recall. This suggests that ingredient-section detection is a major bottleneck.

**3. OCR engines demonstrate high allergen precision.**

Their allergen precision is approximately 91.18%, meaning that detected allergens are usually correct. However, their low recall indicates that many allergens are missed.

**4. VLM accuracy comes with a latency trade-off.**

Gemini VLM takes approximately 9.49 seconds per image, compared with 1.48–1.72 seconds for traditional OCR engines.

**5. The three OCR engines produced identical metrics.**

This suggests that rule-based segmentation and post-processing have a greater influence on the current evaluation results than the choice of OCR engine itself.

### 5.4 Recommended Configuration

| Use Case | OCR Engine | VLM Always | VLM Fallback | Reason |
|---|---|---:|---:|---|
| Maximum accuracy | PaddleOCR | Enabled | Enabled | VLM analyzes every image; OCR provides a cross-check. |
| Batch/offline processing | PaddleOCR | Disabled | Disabled | Fast local processing without an API key. |
| Low-latency UI | EasyOCR | Disabled | Enabled | Fast OCR with VLM assistance when needed. |
| Typed input | Not required | Not required | Not required | Skips image processing entirely. |

Configuration file: `backend/nutrilense/config.py`

```python
settings.ocr_engine = "paddle"  # "easyocr" | "tesseract" | "auto"
settings.vlm_always = True
settings.vlm_fallback = True
```

---

## 6. Installation and Setup

### 6.1 Prerequisites

Install the following:

- Python 3.10–3.12
- Node.js 18+
- Tesseract 5.x for Tesseract OCR, or PaddleOCR through the setup option.
- Gemini API key if using the VLM functionality.

### 6.2 One-Time Setup

Open PowerShell and navigate to the `nutrilense/` project directory.

Run:

```powershell
.\scripts\setup.ps1
```

To install PaddleOCR instead of using Tesseract:

```powershell
.\scripts\setup.ps1 -WithPaddle
```

If Tesseract is installed but not available through PATH:

```powershell
$env:PATH += ";C:\Program Files\Tesseract-OCR"
```

### 6.3 Start the Backend

Open the first terminal:

```powershell
cd backend

$env:NUTRILENSE_GEMINI_ENABLED = "1"
$env:NUTRILENSE_VLM_ALWAYS = "1"
$env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"

.\.venv\Scripts\python.exe -m uvicorn nutrilense.api:app --reload --host 127.0.0.1 --port 8000
```

Backend URL:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### 6.4 Start the Frontend

Open a second terminal:

```powershell
cd frontend
npm run dev
```

Frontend URL:

`http://localhost:5173`

### 6.5 Analyze a Food Label

1. Open `http://localhost:5173`.
2. Navigate to the Upload Panel.
3. Select an image of a packaged food label.
4. Choose the relevant dietary or health profiles.
5. Click **Scan & Analyze Label**.
6. View the extracted ingredients, nutritional information, scoring and personalized results in the Results panel.

---

## 7. API Reference

NutriLense uses FastAPI to expose its backend functionality.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Checks available OCR engines, ROI weights and Open Food Facts index status. |
| GET | `/api/profiles` | Returns available condition and allergy profile IDs. |
| POST | `/api/analyze` | Analyzes an uploaded food-label image. |
| POST | `/api/analyze-text` | Analyzes manually entered ingredient and nutritional information. |
| GET | `/api/additives/{code}` | Looks up an individual INS additive code. |

### 7.1 Image Analysis Request

`POST /api/analyze`

Multipart parameters include:

- `image` – uploaded food-label image.
- `profiles` – JSON list of selected dietary profiles.
- `flatten` – optional perspective correction.
- `enhance_contrast` – optional contrast enhancement.
- `product_name` – optional product name.
- `category` – optional product category.

### 7.2 Text-Based Analysis Request

`POST /api/analyze-text`

Accepts JSON containing:

- `ingredients_text`
- `nutrition_text` or `manual`
- `profiles`

### 7.3 Example API Response

```json
{
  "status": "ok",
  "meta": {
    "ocr_engine": "paddle",
    "vlm_used": true,
    "vlm_note": "ok",
    "roi_mode": "text-segmentation",
    "preprocess_steps": []
  },
  "ingredients": {
    "raw": "...",
    "items": [
      {
        "position": 1,
        "text": "...",
        "simplified_name": "...",
        "allergen_status": "...",
        "declared_pct": null
      }
    ],
    "additives": [
      {
        "code": "322",
        "name": "Lecithin",
        "known": true
      }
    ],
    "sugars": {},
    "fats": [],
    "allergens": {
      "contains": {},
      "may_contain": {},
      "status": "..."
    },
    "veg": {},
    "nova": {}
  },
  "nutrition": {
    "rows": {},
    "serving_size": null,
    "warnings": []
  },
  "scoring": {
    "primary": {}
  },
  "profiles": [],
  "alternatives": {},
  "summary": "...",
  "disclaimer": "..."
}
```

The example uses abbreviated placeholder values to illustrate the response structure.

---

## 8. Dataset Preparation and Real-World Data

NutriLense uses Open Food Facts India data to construct its product index and evaluation dataset.

### 8.1 Fetch Raw Dataset

From the `backend/` directory:

```powershell
.\.venv\Scripts\python.exe scripts\fetch_off_india.py --max-pages 20 --out data\off_india_raw.jsonl
```

### 8.2 Build Product Index

```powershell
.\.venv\Scripts\python.exe scripts\build_off_index.py --raw data\off_india_raw.jsonl --out data\off_india_index.jsonl
```

### 8.3 Build Evaluation Dataset

```powershell
.\.venv\Scripts\python.exe scripts\build_eval_set.py --raw data\off_india_raw.jsonl --limit 200 --out data\eval_set
```

### 8.4 Run Ingredient Evaluation

From the project root:

```powershell
backend\.venv\Scripts\python.exe evaluation\eval_ingredients.py --dataset backend\data\eval_set --out results_ingredients
```

The images in `backend/data/eval_set/images` are real contributor-uploaded Open Food Facts product photos.

Internet access is required for the dataset-fetching process.

**Data attribution:** Open Food Facts is crowd-sourced data licensed under ODbL. Credit Open Food Facts contributors when using the dataset.

---

## 9. Evaluation Methodology

Evaluation is performed using:

`evaluation/eval_ingredients.py`

The evaluation dataset is constructed from real Open Food Facts India label images using:

`backend/scripts/build_eval_set.py`

### 9.1 Evaluation Metrics

| Metric | Calculation | Desired Direction |
|---|---|---|
| Character Error Rate (CER) | Character-level semi-global edit distance divided by the number of ground-truth characters. | Lower is better. |
| Word Error Rate (WER) | Word-level semi-global edit distance divided by the number of ground-truth words. | Lower is better. |
| INS Precision | TP / (TP + FP) | Higher is better. |
| INS Recall | TP / (TP + FN) | Higher is better. |
| INS F1 | 2 × Precision × Recall / (Precision + Recall) | Higher is better. |
| Allergen Precision | TP / (TP + FP), using allergen-group matching. | Higher is better. |
| Allergen Recall | TP / (TP + FN). | Higher is better. |
| Allergen F1 | 2 × Precision × Recall / (Precision + Recall). | Higher is better. |
| Exact-match accuracy | Correctly classified products / total evaluated products. | Higher is better. |
| Latency | Wall-clock processing time per image after one warm-up run per engine. | Lower is better. |

### 9.2 Core Nutrients Tracked

- Energy
- Protein
- Added sugar
- Total fat
- Saturated fat
- Sodium

### 9.3 HFSS Classification Rule

The current implementation uses the following configurable draft thresholds per 100 g:

| Nutrient | Threshold |
|---|---:|
| Total fat | Greater than 20 g |
| Saturated fat | Greater than 5 g |
| Sugar | Greater than 15 g |
| Sodium | Greater than 600 mg |

A product is flagged as HFSS if any one of these conditions is met.

These are implementation-specific, FSSAI-style draft thresholds and should not be interpreted as a definitive official classification.

### 9.4 Exact-Match Definition

Exact-match accuracy is based on:

1. Matching allergen group sets between ground truth and prediction.
2. Detecting at least one ingredient item.
3. Ensuring that the prediction status is not `Unable to determine`.

It does not require the complete ingredient text to match verbatim.

---

## 10. Current Limitations and Research Considerations

NutriLense is a research prototype, and the following limitations should be considered when interpreting its output.

### 10.1 Image and OCR Limitations

- OCR currently reads English/Latin text only. Hindi text on bilingual packages is ignored.
- Tiny print, curved packaging and heavy glare can reduce extraction accuracy.
- Ingredient-section detection remains a significant bottleneck for traditional OCR engines.
- The FSSAI vegetarian/non-vegetarian mark detector is an experimental colour-and-shape heuristic. Real printed marks have not been comprehensively tested.

### 10.2 Nutritional and Ingredient Knowledge Limitations

- The INS database contains a curated subset of 123 entries, not the complete FSSAI schedule.
- Unknown INS codes are reported as unknown.
- Sugar, fat and allergen identification depends on the available terminology and rule-based matching.
- The current scoring weights are placeholders and are not the official FSSAI Indian Nutrient Rating (INR).
- Thresholds are editable in `backend/nutrilense/config.py`.
- The methodology uses thresholds such as 50 g added sugar, 22 g saturated fat and 2,000 mg sodium. These should be verified against current ICMR-NIN and FSSAI publications before external use.

### 10.3 Model and Retrieval Limitations

- Gemini VLM requires an API key and network access.
- Traditional OCR engines run locally.
- ROI detection has a training script and inference hook, but no trained weights are shipped.
- BGE-M3 is optional; TF-IDF is the default retrieval approach.
- Qwen2-VL re-ranking, LayoutLMv3-based table extraction and TPS-based cylindrical de-warping are not implemented.

### 10.4 Evaluation Limitations

- The reported results reflect performance on the specific evaluation dataset, not universal model rankings.
- The 134 images without ingredient ground truth are excluded from the reported metrics.
- Further evaluation on independently labelled food-label datasets is recommended before making broader performance claims.

---

## 11. Future Research and Development

Potential areas for further investigation include:

1. Improving ingredient-section detection and recovery from OCR errors.
2. Supporting Hindi and other Indian regional languages.
3. Training and validating YOLO-based ROI detection.
4. Improving nutrition-table reconstruction for complex packaging layouts.
5. Investigating specialized document-layout models.
6. Evaluating cylindrical packaging correction.
7. Expanding and validating the INS and ingredient knowledge bases.
8. Improving personalized recommendations and product retrieval.
9. Validating nutritional scoring against current official standards.
10. Expanding evaluation to larger, independently labelled datasets.

These are potential research directions, not claims about implemented functionality.

---

## 12. Documentation

Additional project documentation is available in the `docs/` directory.

| File | Description |
|---|---|
| `docs/ARCHITECTURE.md` | Detailed system architecture, methodology and result comparison. |
| `docs/RESEARCH_NOTES.md` | Measured results, implementation limitations and methodological corrections. |
| `docs/DATASET_GUIDE.md` | Instructions for building the Open Food Facts India evaluation dataset. |

---

## 13. Project Summary

NutriLense combines computer vision, OCR, vision-language models, ingredient knowledge bases and rule-based nutritional analysis to make Indian packaged-food labels easier to understand.

Its six-stage architecture connects image processing and text extraction with ingredient interpretation, nutritional scoring and personalized dietary assessments.

The evaluation demonstrates that Gemini VLM achieves substantially higher extraction accuracy than the tested traditional OCR configurations, while local OCR provides a faster processing alternative.

The project provides a foundation for further research into accessible food-label interpretation, nutritional transparency and personalized food analysis.

**NutriLense — Making food labels easier to understand.**
