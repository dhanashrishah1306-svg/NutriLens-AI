"""Investigate why the allergen statement is not captured for
7622202225512_ingredients.jpg.

Dumps: full-image OCR text, YOLO ROI boxes, crop OCR text, and final
segmented ingredients_text -- to locate where "Contains Wheat, Sulphite, Soy"
is lost (OCR miss vs outside crop vs segmentation drop)."""
import sys, re
from pathlib import Path

PROJ = Path(r"C:\Users\dhana\Downloads\NutriLense (1)\nutrilense")
sys.path.insert(0, str(PROJ / "backend"))
sys.path.insert(0, str(PROJ / "evaluation"))

import cv2
import numpy as np
from nutrilense import ocr, preprocess, roi
from nutrilense.config import settings
from nutrilense.pipeline import analyze_image

IMG = PROJ / "backend" / "data" / "eval_set" / "images" / "7622202225512_ingredients.jpg"
data = IMG.read_bytes()
original = preprocess.decode_image(data)
clahe = settings.clahe_default
enhanced, steps = preprocess.preprocess(original, flatten=settings.flatten_default,
                                        clahe=(clahe if clahe != "auto" else False),
                                        denoise=True, min_width=1800)
print("PREPROCESS STEPS:", steps)
print("ORIGINAL SHAPE:", original.shape, "ENHANCED SHAPE:", enhanced.shape)

# Full-image OCR: run paddle directly on enhanced and rotations, collect ALL text
def run_paddle_on(img):
    res = ocr.run_ocr(img, "paddle")
    return "\n".join(res.lines), res

print("\n========== FULL-IMAGE OCR (enhanced, default) ==========")
full_text, full_res = run_paddle_on(enhanced)
print(full_text)
print("CONTAINS 'sulphite'?", "sulphite" in full_text.lower(), "| 'soy'?", "soy" in full_text.lower())

for ang in (180, 90, 270):
    rot = preprocess.rotate_image(enhanced, ang)
    t, _ = run_paddle_on(rot)
    print(f"\n========== FULL-IMAGE OCR rot{ang} ==========")
    print(t[:1500])
    print("CONTAINS 'sulphite'?", "sulphite" in t.lower(), "| 'soy'?", "soy" in t.lower())

# YOLO boxes
print("\n========== YOLO ROI BOXES ==========")
yolo = roi.load_yolo(settings.roi_weights)
boxes = yolo.detect(enhanced) if yolo else []
for b in sorted(boxes, key=lambda b: float(b.get("conf", 0)), reverse=True):
    print(b)

# Crop OCR for ROI_ING
print("\n========== CROP OCR (ROI_ING) ==========")
ing_box = next((b for b in boxes if b.get("cls") == "ROI_ING"), None)
if ing_box:
    crop_img = roi.crop(enhanced, ing_box["box"])
    h, w = crop_img.shape[:2]
    if w < 1000 or h < 400:
        scale = max(1200 / max(w, 1), 400 / max(h, 1)); scale = min(scale, 4.0)
        crop_img = cv2.resize(crop_img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    ct, _ = run_paddle_on(crop_img)
    print(ct)
    print("CROP CONTAINS 'sulphite'?", "sulphite" in ct.lower(), "| 'soy'?", "soy" in ct.lower())
else:
    print("No ROI_ING box detected.")

# Final pipeline result
print("\n========== FINAL PIPELINE ingredients ==========")
res = analyze_image(data)
ing = res["ingredients"]
print("RAW:", ing.get("raw", ""))
print("SEGMENTED items:", [it["text"] for it in ing.get("items", [])])
print("ALLERGENS contains:", ing.get("allergens", {}).get("contains", {}))
print("ALLERGENS may_contain:", ing.get("allergens", {}).get("may_contain", {}))
print("STATUS:", ing.get("allergens", {}).get("status"))
print("META:", res.get("meta", {}))
