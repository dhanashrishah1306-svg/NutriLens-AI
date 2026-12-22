# NutriLens AI
### Intelligent Food Label Analysis Using OCR, Gemini Vision, and Ingredient Intelligence

## 1. Overview

**NutriLens AI** is an intelligent food-label analysis system designed to extract and interpret information from packaged food labels using Optical Character Recognition (OCR), Vision Language Models (VLMs), and rule-based ingredient analysis.

The system aims to simplify the understanding of food packaging by identifying ingredients, food additives, allergens, and nutritional information from product-label images.

NutriLens combines text extraction, ingredient processing, additive identification, allergen analysis, and nutritional information extraction into an integrated pipeline.

## 2. Key Features

- **Food Label Text Extraction:** Extracts text from food packaging images using OCR.
- **Multiple OCR Engines:** Supports PaddleOCR, EasyOCR, and Tesseract.
- **Gemini Vision Integration:** Uses Google's Gemini model for visual understanding and assistance with food-label interpretation.
- **Ingredient Analysis:** Identifies and processes ingredient information.
- **INS Additive Identification:** Recognizes food additives and their corresponding INS codes.
- **Allergen Detection:** Identifies potential allergens such as milk, soy, nuts, and other allergen groups.
- **Nutrition Information Extraction:** Extracts nutritional fields such as energy, protein, sugar, total fat, saturated fat, and sodium.
- **Merged Analysis Pipeline:** Combines OCR output, visual-model assistance, and ingredient-processing logic.
- **Evaluation Framework:** Supports evaluation using precision, recall, F1-score, exact-match accuracy, and text-recognition error metrics.

## 3. System Architecture

The NutriLens workflow consists of the following stages:

1. **Image Input:** The user provides an image of a packaged food label.
2. **Image Preprocessing:** The input image is prepared for text extraction.
3. **OCR Processing:** Text is extracted using the selected OCR engine.
4. **VLM Processing:** Gemini Vision can assist with visual interpretation and label understanding.
5. **Ingredient Processing:** Extracted ingredient text is processed and normalized.
6. **INS Identification:** Food additive codes are identified and mapped.
7. **Allergen Analysis:** Ingredient information is examined for potential allergens.
8. **Nutrition Extraction:** Nutritional values are identified from the label.
9. **Result Generation:** The processed information is presented in a structured format.

## 4. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| PaddleOCR | Optical character recognition |
| EasyOCR | Optical character recognition |
| Tesseract OCR | Optical character recognition |
| Google Gemini API | Vision-language processing |
| OpenCV | Image preprocessing |
| Pandas | Data processing and evaluation |
| NumPy | Numerical operations |
| Jupyter Notebook | Experimentation and evaluation |

Additional libraries may be used depending on the selected modules and environment.

## 5. Project Structure

The repository is organized into the following main components. Exact filenames may vary by project version.

```text
NutriLens-AI/
│
├── backend/
│   └── nutrilense/
│       ├── pipeline.py
│       ├── ocr.py
│       ├── vlm.py
│       └── ...
│
├── evaluation/
│   ├── eval_ingredients.py
│   ├── metrics.py
│   └── ...
│
├── dataset/
│   └── ...
│
├── frontend/
│   └── ...
│
├── tests/
│   └── ...
│
├── notebooks/
│   └── ...
│
├── .env.example
├── requirements.txt
└── README.md
```

## 6. Installation and Setup

### Step 1: Clone the repository

```bash
git clone https://github.com/dhanashrishah1306-svg/NutriLens-AI.git
cd NutriLens-AI
```

### Step 2: Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

On Linux or macOS:

```bash
source venv/bin/activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

Some OCR engines may require additional system-level installation or model downloads.

### Step 4: Configure Gemini API

Create a `.env` file in the project root and configure the API key expected by the application.

For example:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Keep your API key private. Never commit your `.env` file to GitHub.

Check the project's configuration code for the exact environment variable name and supported Gemini model.

## 7. Running the Application

Start the application using the entry point provided in the project.

For example, if the frontend uses Streamlit:

```bash
streamlit run app.py
```

The actual command depends on the frontend entry-point file in the repository.

## 8. Evaluation Methodology

The evaluation framework is intended to assess ingredient recognition, additive identification, allergen detection, and text extraction.

### Ingredient and additive evaluation

- Precision
- Recall
- F1-score
- Exact-match accuracy

### Allergen evaluation

- Allergen precision
- Allergen recall
- False-negative rate
- Allergen F1-score

### OCR evaluation

- Character Error Rate (CER)
- Word Error Rate (WER)

### Nutrition evaluation

Nutrient-level precision, recall, and F1-score can be calculated for:

- Energy
- Protein
- Sugar
- Total fat
- Saturated fat
- Sodium

### System comparison

The evaluation framework is designed to compare:

1. PaddleOCR
2. EasyOCR
3. Tesseract OCR
4. Gemini VLM
5. NutriLens merged system

For a valid comparison, each system must be executed independently under clearly defined conditions. The merged system and standalone Gemini results must be generated from their respective actual predictions.

**Note:** Performance metrics should be reported only after running the corresponding experiments and verifying the saved predictions against ground truth. The repository does not claim that all five comparisons have already been independently validated.

## 9. Dataset

The project uses food-label images and associated ingredient information for system development and evaluation.

Dataset records may include:

- Product images
- Ingredient descriptions
- Food additive information
- Allergen information
- Nutritional values

Ground-truth records should be checked for correctness before being used for final research evaluation.

If the dataset is sourced from an external platform, its original source and applicable usage or licensing conditions should be acknowledged.

## 10. Research Applications

NutriLens AI can support research and development in:

- Automated food-label understanding
- Ingredient and additive recognition
- Food allergen identification
- Nutrition information extraction
- OCR and VLM-based document understanding
- Intelligent food information systems

The system is intended as an informational and research tool. Its outputs should not replace professional medical advice or official product allergen declarations.

## 11. Limitations

The accuracy of food-label interpretation may be affected by:

- Low-resolution or blurry images
- Complex packaging layouts
- Unusual fonts and symbols
- Multilingual ingredient descriptions
- Incomplete ingredient information
- OCR recognition errors
- Ambiguous additive names
- Incorrect or incomplete ground-truth annotations
- VLM interpretation errors

Results should be independently validated before being used for safety-critical decisions or research claims.

## 12. Future Enhancements

Potential improvements include:

- Improved OCR and image preprocessing.
- More reliable OCR and VLM integration.
- Expanded food additive and allergen databases.
- Multilingual food-label processing.
- Improved nutrition-field extraction.
- Larger and independently verified evaluation datasets.
- Reproducible benchmarking across all supported systems.

## 13. Author and Acknowledgement

**Project:** NutriLens AI

**Repository:** https://github.com/dhanashrishah1306-svg/NutriLens-AI

This project explores the integration of OCR, vision-language models, and ingredient intelligence for automated food-label analysis.

## 14. Disclaimer

NutriLens AI is intended for educational, research, and informational purposes. Extracted ingredient, allergen, and nutritional information may contain errors. Always verify important food-allergy and dietary information using the original product packaging and manufacturer information.
