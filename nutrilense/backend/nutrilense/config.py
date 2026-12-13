"""Central, editable configuration.

Every threshold below is a *tunable assumption*. The values for daily limits follow the
NutriLense methodology document (ICMR-NIN 2020, 2,000 kcal reference diet). Verify them against
the current ICMR-NIN / FSSAI publications before using results for anything official.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

PACKAGE_DIR = Path(__file__).resolve().parent
KNOWLEDGE_DIR = PACKAGE_DIR / "knowledge"
BACKEND_DIR = PACKAGE_DIR.parent
DATA_DIR = Path(os.environ.get("NUTRILENSE_DATA_DIR", BACKEND_DIR / "data"))


@dataclass
class Settings:
    # Daily reference values per the methodology document (units: g/day, sodium mg/day)
    daily_limit: dict = field(default_factory=lambda: {
        "added_sugar": 50.0,     # g
        "saturated_fat": 22.0,   # g
        "sodium": 2000.0,        # mg  (~5 g salt)
    })
    # Reference values used only for the *positive* INR terms (assumptions, not from the document)
    daily_reference_positive: dict = field(default_factory=lambda: {
        "protein": 50.0,   # g
        "fibre": 30.0,     # g
    })
    # Traffic-light cut-offs as % of the daily limit contained in one serve (or per 100 g)
    amber_from_pct: float = 10.0
    red_from_pct: float = 25.0
    # HFSS rule from the document: any nutrient above 10% of its daily limit
    hfss_pct: float = 10.0
    # INR weights (document leaves w1..w5 unspecified; these are heuristic placeholders)
    w_sugar: float = 1.2
    w_satfat: float = 1.2
    w_sodium: float = 1.2
    w_protein: float = 0.6
    w_fibre: float = 0.6
    # % of daily value at which a penalty / reward reaches its maximum
    penalty_saturation_pct: float = 25.0
    reward_saturation_pct: float = 20.0

    # OCR
    ocr_engine: str = os.environ.get("NUTRILENSE_OCR", "auto")  # auto|paddle|easyocr|tesseract
    roi_weights: Path = Path(os.environ.get("NUTRILENSE_ROI_WEIGHTS", DATA_DIR / "weights" / "nutrilense_roi.pt"))
    clahe_default: str = os.environ.get("NUTRILENSE_CLAHE", "auto")  # off | on | auto
    flatten_default: bool = os.environ.get("NUTRILENSE_FLATTEN", "0") == "1"

    # Recommendation index (built by scripts/build_off_index.py)
    off_index_path: Path = Path(os.environ.get("NUTRILENSE_OFF_INDEX", DATA_DIR / "off_india_index.jsonl"))
    ingredients_variants_path: Path = Path(os.environ.get(
        "NUTRILENSE_INGREDIENTS_CSV",
        r"C:\Users\dhana\Downloads\archive (3)\ingredients.csv",
    ))

    max_upload_mb: int = int(os.environ.get("NUTRILENSE_MAX_UPLOAD_MB", "12"))

    # Gemini VLM (vision-language model) - optional accuracy supplement / fallback
    gemini_api_key: str = os.environ.get("GEMINI_API_KEY", "")
    gemini_model: str = os.environ.get("NUTRILENSE_GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_enabled: bool = os.environ.get("NUTRILENSE_GEMINI_ENABLED", "0") == "1"
    vlm_fallback: bool = os.environ.get("NUTRILENSE_VLM_FALLBACK", "1") == "1"  # use VLM when OCR yields no ingredients
    vlm_always: bool = os.environ.get("NUTRILENSE_VLM_ALWAYS", "1") == "1"  # use VLM on all images for best accuracy


settings = Settings()
