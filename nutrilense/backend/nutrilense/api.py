"""FastAPI service.  Run:  uvicorn nutrilense.api:app --reload --port 8000"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, ocr
from .config import settings
from .ingredients import resolve_ins
from .pipeline import analyze_image, analyze_text
from .profiles import all_profile_options

app = FastAPI(title="NutriLense API", version=__version__,
              description="Indian packaged-food label analysis. Not medical advice.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"],
)


class ManualNutrition(BaseModel):
    serving_size_g: float | None = Field(default=None, gt=0)
    per_100g: dict[str, float] = Field(default_factory=dict)
    per_serve: dict[str, float] = Field(default_factory=dict)


class TextRequest(BaseModel):
    ingredients_text: str = ""
    nutrition_text: str = ""
    manual: ManualNutrition | None = None
    profiles: list[str] = Field(default_factory=list)
    product_name: str = ""
    category: str | None = None


@app.get("/api/health")
def health():
    from .roi import load_yolo
    from pathlib import Path as _P
    return {
        "status": "ok", "version": __version__,
        "ocr_engines": ocr.available_engines(),
        "roi_weights_found": _P(settings.roi_weights).is_file(),
        "off_index_found": _P(settings.off_index_path).is_file(),
    }


@app.get("/api/profiles")
def profiles():
    return all_profile_options()


@app.get("/api/additives/{code}")
def additive(code: str):
    return resolve_ins(code)


def _parse_profiles(raw: str) -> list[str]:
    raw = (raw or "").strip()
    if not raw:
        return []
    try:
        val = json.loads(raw)
        if isinstance(val, list):
            return [str(v) for v in val]
    except json.JSONDecodeError:
        pass
    return [p.strip() for p in raw.split(",") if p.strip()]


@app.post("/api/analyze")
async def analyze(
    image: UploadFile = File(...),
    profiles: str = Form(""),
    flatten: bool = Form(False),
    enhance_contrast: bool = Form(False),
    product_name: str = Form(""),
    category: str = Form(""),
):
    if image.content_type and not image.content_type.startswith("image/"):
        raise HTTPException(415, "Please upload an image file (JPEG, PNG or WebP).")
    data = await image.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"Image is larger than {settings.max_upload_mb} MB. Resize it and try again.")
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    try:
        return analyze_image(data, profiles=_parse_profiles(profiles), flatten=flatten, enhance_contrast=enhance_contrast,
                             product_name=product_name, category=category or None)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))


@app.post("/api/analyze-text")
def analyze_from_text(req: TextRequest):
    return analyze_text(
        ingredients_text=req.ingredients_text, nutrition_text=req.nutrition_text,
        manual=req.manual.model_dump() if req.manual else None, profiles=req.profiles,
        product_name=req.product_name, category=req.category,
    )


# Optional: serve the built frontend (npm run build) from the same process.
_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="frontend")
