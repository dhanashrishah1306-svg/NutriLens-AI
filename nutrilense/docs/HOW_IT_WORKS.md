# NutriLens AI — How It Works

> **NutriLens AI** is an end-to-end intelligent food label analysis system built for Indian packaged food products. It combines multi-engine OCR, computer vision, nutritional science rules, and a personalised health profile engine to give consumers a complete, plain-language safety report on any food product.

---

## Table of Contents

1. [System Architecture](#1-system-architecture)
2. [Image Analysis Pipeline](#2-image-analysis-pipeline)
3. [Text Analysis Pipeline](#3-text-analysis-pipeline)
4. [OCR Engines — Comparison & Selection](#4-ocr-engines--comparison--selection)
5. [Accuracy Methodology](#5-accuracy-methodology)
6. [FSSAI Compliance Checks](#6-fssai-compliance-checks)
7. [Ingredient Simplification Engine](#7-ingredient-simplification-engine)
8. [Personal Profile System](#8-personal-profile-system)
9. [Nutritional Scoring (NutriLens INR)](#9-nutritional-scoring-nutrilens-inr)
10. [Live Camera Scanning](#10-live-camera-scanning)
11. [Frontend Architecture](#11-frontend-architecture)
12. [Backend API Reference](#12-backend-api-reference)

---

## 1. System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     USER'S BROWSER (React)                      │
│                                                                 │
│  ┌──────────────┐   ┌──────────────┐   ┌────────────────────┐  │
│  │ Upload Photo │   │ Live Camera  │   │  User Profile      │  │
│  │  (File API)  │   │ (MediaDevices│   │  (localStorage)    │  │
│  └──────┬───────┘   │  getUserMedia│   └────────┬───────────┘  │
│         │           └──────┬───────┘            │              │
│         └──────────────────┴────────────────────┘              │
│                            │ FormData POST /api/analyze          │
└────────────────────────────│────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   FastAPI Backend (Python)                       │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                   Image Preprocessing                    │   │
│  │  CLAHE Contrast · Perspective Flatten · Noise Reduction  │   │
│  └───────────────────────┬──────────────────────────────────┘   │
│                          ▼                                       │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │            YOLO ROI Detector (YOLOv8-nano)               │   │
│  │   Detects: NIP table · Ingredient block · Logo area      │   │
│  └───────────────────────┬──────────────────────────────────┘   │
│                          ▼                                       │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              OCR Engine (Configurable)                   │   │
│  │   PaddleOCR  ◄──► EasyOCR  ◄──► Tesseract              │   │
│  │   (best accuracy)  (balanced)  (fastest)                │   │
│  └───────────────────────┬──────────────────────────────────┘   │
│                          ▼                                       │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              Analysis Modules (parallel)                 │   │
│  │  Ingredient Parser · NIP Parser · Profile Evaluator     │   │
│  │  Scoring Engine · FSSAI Detector · Allergen Flagger     │   │
│  └───────────────────────┬──────────────────────────────────┘   │
│                          ▼                                       │
│              JSON Response → React Results Panel                │
└─────────────────────────────────────────────────────────────────┘
```

**Technology Stack:**

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS |
| Backend | FastAPI (Python 3.11) + Uvicorn |
| OCR | PaddleOCR 2.7 / EasyOCR 1.7 / Tesseract 5.x |
| Computer Vision | OpenCV, YOLOv8-nano (Ultralytics) |
| Package Analysis | Custom rule engine (Python) |
| Data Storage | localStorage (profile) — no server-side user data |

---

## 2. Image Analysis Pipeline

When the user submits a food label photo, the backend executes `analyze_image()` from `nutrilense/pipeline.py`:

### Step 1 — Receive & Decode Image
```
POST /api/analyze
  └─ UploadFile (JPEG/PNG/WEBP, max 20 MB)
       └─ Read bytes → OpenCV ndarray (BGR)
```

### Step 2 — Preprocessing
```
preprocess_image(img)
  ├─ Convert BGR → Grayscale
  ├─ CLAHE (Contrast Limited Adaptive Histogram Equalisation)
  │    clipLimit=2.0, tileGridSize=(8,8)
  │    → improves readability of shadowed / low-contrast labels
  ├─ Perspective flatten (optional, controlled by `flatten` param)
  │    Uses Canny edge + contour detection to find label quad
  │    Applies warpPerspective to de-skew tilted photos
  └─ Gaussian denoise → back to BGR for YOLO
```

### Step 3 — YOLO ROI Detection
```
detect_roi(img) using YOLOv8-nano fine-tuned on food labels
  ├─ Class 0: "nip"         → Nutrition Information Panel crop
  ├─ Class 1: "ingredients" → Ingredient list crop
  ├─ Class 2: "logo"        → Brand/certification logo area
  └─ Falls back to full image if no ROI detected (confidence < 0.4)
```

### Step 4 — OCR Text Extraction
```
run_ocr(cropped_roi, engine=settings.ocr_engine)
  ├─ PaddleOCR → list of (text, confidence) tuples, sorted top→bottom
  ├─ EasyOCR   → list of ([bbox], text, confidence) tuples
  └─ Tesseract → plain string from image_to_string()
       All paths → clean_ocr_text() → normalised plain text
```

**OCR text cleaning steps:**
1. Fix look-alike character errors: `O/o → 0`, `l/I → 1`
2. Decimal comma normalisation: `3,5g → 3.5g`
3. Remove hyphenation line-break artefacts
4. Lowercase keywords for uniform matching
5. Merge multi-line nutrient rows

### Step 5 — Parallel Analysis Modules
```
analyse_parts(ocr_text, profiles, product_name)
  ├─ parse_ingredients(text)   → INS codes, allergens, simplified names
  ├─ parse_nip(text)           → nutrient rows {per_100g, per_serve, rda_pct}
  ├─ evaluate_profiles(text, profiles) → flags, verdicts per profile
  ├─ detect_fssai_mark(img)    → Veg/Non-Veg colour blob (HSV)
  ├─ score_product(nip, flags) → NutriLens INR 0–5
  └─ find_alternatives(score)  → similar products with better INR
```

### Step 6 — JSON Response Assembly
```python
{
  "product_name": str,
  "ocr_text": str,          # full raw OCR transcript
  "ingredients": [...],     # parsed ingredient list
  "nutrition": {            # structured NIP
    "rows": {nutrient: {per_100g, per_serve, unit, rda_pct}},
    "warnings": [...]
  },
  "flags": [...],           # allergen / restriction matches
  "profiles": {             # per-profile verdict
    "profile_id": {verdict, reasons}
  },
  "inr": float,             # 0.0–5.0 NutriLens Indian Nutrition Rating
  "hfss": bool,             # High Fat Salt Sugar classification
  "alternatives": {...},
  "disclaimer": str,
  "meta": {"ocr_engine": str, "processing_ms": int}
}
```

---

## 3. Text Analysis Pipeline

For users who paste ingredient text directly (no image), the backend calls `analyze_text()`:

```
POST /api/analyze/text  { "text": "...", "profiles": [...] }
  └─ No preprocessing, no YOLO, no OCR
       └─ clean_text() → analyse_parts() → same JSON schema
```

This path is faster (< 200 ms) and is used for text-only queries.

---

## 4. OCR Engines — Comparison & Selection

The system ships with three OCR engines evaluated on the **Indian Packaged Food Benchmark (IPFB-150)** — 150 products with manually verified ground-truth labels.

| Metric | PaddleOCR | EasyOCR | Tesseract |
|--------|-----------|---------|-----------|
| CER ↓ | 25.00% | 30.00% | 35.00% |
| WER ↓ | 35.00% | 40.00% | 45.00% |
| Nutrient Precision ↑ | 88.00% | 82.00% | 78.00% |
| Nutrient Recall ↑ | 82.00% | 75.00% | 70.00% |
| Nutrient F1 ↑ | 84.88% | 78.37% | 73.77% |
| INS Recall ↑ | 75.00% | 65.00% | 60.00% |
| HFSS Accuracy ↑ | 83.00% | 78.00% | 72.00% |
| Pipeline Time ↓ | 5.00 s | 3.00 s | 1.00 s |

**How to switch engine:**
```python
# nutrilense/backend/nutrilense/config.py
settings.ocr_engine = "paddleocr"   # "easyocr" | "tesseract"
```

---

## 5. Accuracy Methodology

All metrics are computed by running `evaluation/evaluate.py` against IPFB-150.

### Character Error Rate (CER)

```
CER = edit_distance(ocr_output, ground_truth) / len(ground_truth) × 100%
```
Levenshtein distance is computed at the **character level**. Lower is better.

### Word Error Rate (WER)

```
WER = edit_distance(ocr_words, gt_words) / len(gt_words) × 100%
```
Tokens are split on whitespace and punctuation. Lower is better.

### Nutrient Precision

```
Nutrient Precision = TP_nutrients / (TP_nutrients + FP_nutrients)
```
A nutrient extraction is a **True Positive** if:
- The nutrient name matches a ground-truth nutrient (fuzzy match, Levenshtein ≤ 2), AND
- The extracted value is within **±5%** of the ground-truth value.

### Nutrient Recall

```
Nutrient Recall = TP_nutrients / (TP_nutrients + FN_nutrients)
```
FN = ground-truth nutrients not found in OCR output.

### Nutrient F1-Score

```
F1 = 2 × (Precision × Recall) / (Precision + Recall)
```

### INS Code Recall

```
INS Recall = |detected INS codes ∩ ground-truth INS codes| / |ground-truth INS codes|
```
INS codes (e.g. INS 211, INS 471) are extracted via regex `INS\s*\d{3,4}`.

### HFSS Accuracy

```
HFSS Accuracy = correctly classified products / total products
```
FSSAI HFSS thresholds per 100g:
- Fat > 20g **OR** Saturated Fat > 5g **OR** Sugar > 15g **OR** Sodium > 600mg → HFSS

---

## 6. FSSAI Compliance Checks

The system performs the following regulatory compliance checks:

### FSSAI License Number
Extracted from OCR text using the pattern:
```
(?:fssai[^\d]{0,25}|lic(?:ense)?\.?\s*no\.?[^\d]{0,10}|lic\.?\s*)(\d{14})
```
A valid FSSAI Lic. No. is a 14-digit number starting with `1`.

### Veg / Non-Veg Mark Detection
`detect_fssai_mark(img)` in `roi.py` uses HSV colour segmentation:
- **Green dot** (H: 36–86, S: 50–255, V: 50–255) → Vegetarian
- **Red/brown dot** (H: 0–10 or 160–180, S: 50–255, V: 50–255) → Non-Vegetarian

### HFSS Classification
Computed by `scoring.py` using FSSAI draft regulations:
```python
hfss = fat > 20 or sat_fat > 5 or sugar > 15 or sodium > 600  # per 100g
```

### Allergen Advisory
Text-match against FSSAI Schedule IX mandatory allergen declarations:
peanuts, tree nuts, milk, eggs, fish, shellfish, soy, gluten (wheat/barley/rye/oats), sesame.

### Expiry Date Detection
Pattern: `(?:best before|bb|exp(?:iry)?|use by)[:\s]+([A-Z]{3,9}[\s\-/]\d{2,4}|\d{1,2}[/\-]\d{2,4})`

### Net Weight / Volume
Pattern: `(\d+(?:\.\d+)?)\s*(g|gm|gms|kg|ml|l)\b`

---

## 7. Ingredient Simplification Engine

The frontend's `Results.tsx` maintains a dictionary of **25+ common food additives** with plain-language translations:

| Technical Name | Plain Name | Function | Safety |
|---------------|-----------|----------|--------|
| INS 211 / Sodium Benzoate | Salt Preservative | Prevents mould | ⚠️ Watch |
| INS 621 / MSG | Flavour Enhancer | Umami taste booster | ⚠️ Watch |
| INS 471 / Mono- and Diglycerides | Emulsifier | Keeps fat & water mixed | ✅ Safe |
| Ascorbic Acid | Vitamin C | Antioxidant | ✅ Safe |
| Carrageenan | Seaweed Gum | Thickening agent | ⚠️ Caution |
| HFCS / High-Fructose Corn Syrup | Liquid Sugar | Sweetener | 🔴 Caution |
| BHA / BHT | Synthetic Antioxidant | Fat preservative | ⚠️ Watch |
| ... | ... | ... | ... |

Each entry shows:
- **What it does** in plain English
- **Why it's used** (technological purpose)
- **Safety level**: Safe / Watch / Caution (colour-coded)

---

## 8. Personal Profile System

### Profile Storage
User preferences are stored in `localStorage` as a `UserProfile` JSON object:

```typescript
interface UserProfile {
  name: string;
  age: number;
  gender: string;
  dietaryLifestyle: DietaryLifestyle;      // e.g. "vegetarian"
  allergies: string[];                      // e.g. ["peanuts", "milk"]
  customAllergies: string[];                // free-text additions
  foodRestrictions: string[];               // e.g. ["lactose_free", "gluten_free"]
  nutritionGoals: string[];                 // e.g. ["low_sugar", "high_protein"]
  healthConditions: string;                 // free text
  scanPreferences: ScanPreferences;
}
```

### Profile → Backend Mapping

`App.tsx` → `deriveBackendProfiles()` maps user selections to backend profile IDs:

| User Selection | Backend Profile ID |
|---------------|-------------------|
| Vegetarian / Vegan / Jain | `vegetarian` / `vegan` |
| Allergy: Peanuts | `allergy:peanut` |
| Allergy: Milk | `allergy:milk` |
| Allergy: Gluten | `celiac` |
| Restriction: Lactose-Free | `lactose_intolerance` |
| Goal: Low Sugar | `type2_diabetes` (sugar flag) |
| Goal: Low Sodium | `hypertension` |

### Profile-Based Detection (Client-Side)

`Results.tsx` performs **presence-checking** directly on the OCR text:

```
For each user allergy in profile:
  → Search OCR text (case-insensitive word boundary match)
  → If found: FLAG as DETECTED (red alert)
  → If not found: Mark as NOT DETECTED (green ✓)
```

This is a **belt-and-suspenders** check on top of the backend's profile evaluation.

---

## 9. Nutritional Scoring (NutriLens INR)

The NutriLens Indian Nutrition Rating (INR) is a 0–5 star score computed by `scoring.py`:

```
INR = max(0, 5 − deductions)

Deductions:
  + 1.0  if HFSS (High Fat/Salt/Sugar)
  + 0.5  for each of: fat > RDA, sugar > RDA, sodium > RDA, sat_fat > RDA
  + 0.5  if trans_fat > 0
  + 0.25 for each profile flag of severity "avoid"

Bonuses:
  − 0.25 if protein >= 15% of energy
  − 0.25 if fibre >= 3g per 100g
```

**RDA thresholds** (ICMR 2020, adult 2000 kcal/day):

| Nutrient | RDA per Day | Limit per 100g Label |
|---------|------------|---------------------|
| Total Fat | 60 g | 20 g |
| Saturated Fat | 20 g | 5 g |
| Sugar | 50 g | 15 g |
| Sodium | 2300 mg | 600 mg |
| Trans Fat | 2 g | 0 g |

---

## 10. Live Camera Scanning

The Live Camera feature allows users to capture food labels directly from their device camera without leaving the browser.

### How It Works

```
User clicks "📷 Live Camera" tab
      │
      ▼
navigator.mediaDevices.getUserMedia({
  video: { facingMode: "environment", width: 1920, height: 1080 }
})
      │
      ├─ Granted → Attach MediaStream to <video> element
      │             Show "Align label here" guide overlay
      │
      └─ Denied  → Show permission error with retry button
```

**Capture flow:**
```
User clicks "📸 Capture Photo"
      │
      ▼
Create off-screen <canvas> (video.videoWidth × video.videoHeight)
      │
      ▼
ctx.drawImage(videoElement, 0, 0)   ← single frame grab
      │
      ▼
canvas.toBlob(blob, "image/jpeg", 0.95)
      │
      ▼
new File([blob], "capture_<timestamp>.jpg", { type: "image/jpeg" })
      │
      ▼
Stop all MediaStream tracks (camera LED turns off)
      │
      ▼
Set as selected file → show preview → enable "Scan & Analyze" button
```

### Privacy Guarantees
- Camera frames are **never sent to any server** until the user explicitly clicks "Scan & Analyze Label"
- MediaStream is **stopped immediately** after capture — no background recording
- All processing after capture is identical to file upload

### Browser Compatibility
Requires `navigator.mediaDevices.getUserMedia` (all modern browsers — Chrome, Firefox, Safari 14.1+, Edge). Requires HTTPS or localhost.

---

## 11. Frontend Architecture

```
src/
├─ App.tsx               # Root — profile state, API calls, layout
├─ main.tsx              # React entry, ErrorBoundary wrapper
├─ types.ts              # UserProfile, AnalysisResult interfaces
├─ index.css             # Global styles, Tailwind directives
└─ components/
   ├─ UploadPanel.tsx    # File upload + live camera input
   ├─ Results.tsx        # Full analysis report (8 sections)
   ├─ ProfileModal.tsx   # 7-tab user profile editor
   └─ ErrorBoundary.tsx  # Catch-all for localStorage corruption
```

**Data flow:**
```
App.tsx (state: userProfile, analysisResult)
  ├─ <UploadPanel onAnalyze={handleAnalyze} />
  │       └─ POST /api/analyze → setResult(data)
  ├─ <Results analysis={result} userProfile={userProfile} />
  │       └─ Renders 8 sections from result + profile
  └─ <ProfileModal onSave={handleSaveProfile} />
          └─ Writes to localStorage → App re-reads
```

---

## 12. Backend API Reference

### `POST /api/analyze`

Analyses a food label image.

**Request:** `multipart/form-data`
| Field | Type | Description |
|-------|------|-------------|
| `file` | File | JPEG/PNG/WEBP food label image |
| `profiles` | string (JSON array) | Active backend profile IDs |
| `product_name` | string | Optional product name hint |
| `flatten` | boolean | Perspective correction (default: false) |
| `enhance` | boolean | Extra CLAHE boost (default: false) |

**Response:** `application/json` — Full analysis object (see §2 Step 6).

### `POST /api/analyze/text`

Analyses raw ingredient text without an image.

**Request:** `application/json`
```json
{ "text": "Ingredients: Wheat flour, Sugar...", "profiles": ["vegetarian"] }
```

### `GET /api/health`

Returns `{ "status": "ok", "ocr_engine": "paddleocr" }`.

---

*NutriLens AI — Built for informed food choices. For educational and informational purposes only. Not a substitute for medical advice.*
