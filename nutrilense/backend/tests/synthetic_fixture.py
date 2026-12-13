"""TEST-ONLY label renderer used by unit tests (no real data is needed to run the test suite).

Products and numbers are randomly generated. Real evaluation uses Open Food Facts India photos
(see scripts/build_eval_set.py and docs/DATASET_GUIDE.md)."""
from __future__ import annotations

import random
import textwrap

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf",
              "/System/Library/Fonts/Supplemental/Arial.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]
FONT_BOLD_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]

TEMPLATES = [
    {"name": "Masala Crunch Sticks", "cat": "snacks",
     "ing": ["Rice Meal", "Edible Vegetable Oil (Palmolein)", "Corn Meal", "Salt", "Sugar", "Spices and Condiments",
             "Flavour Enhancer (INS 621)", "Acidity Regulator (INS 330)", "Colour (INS 160c)"]},
    {"name": "Cream Sandwich Biscuits", "cat": "biscuits",
     "ing": ["Refined Wheat Flour (Maida)", "Sugar", "Hydrogenated Vegetable Fat", "Invert Syrup", "Milk Solids",
             "Raising Agents (INS 500(ii), INS 503(i))", "Emulsifiers (INS 322, INS 471)", "Iodised Salt", "Colour (INS 102)"]},
    {"name": "Fruit Cola Drink", "cat": "beverages",
     "ing": ["Carbonated Water", "Sugar", "Acidity Regulator (INS 338)", "Colour (INS 150d)", "Preservative (INS 211)", "Caffeine"]},
    {"name": "Instant Masala Noodles", "cat": "noodles",
     "ing": ["Refined Wheat Flour (Maida)", "Palm Oil", "Salt", "Wheat Gluten", "Thickener (INS 412)", "Mixed Spices",
             "Flavour Enhancer (INS 627, INS 631)", "Sugar", "Antioxidant (INS 319)"]},
    {"name": "Roasted Oat Muesli", "cat": "cereals",
     "ing": ["Oats", "Wheat Flakes", "Jaggery", "Almonds", "Raisins", "Honey", "Salt"]},
]

PROFILES = [
    # fat, carb, protein, sugar, added, sat, sodium(mg per 100g), fibre
    (28.0, 55.0, 6.5, 6.0, 4.0, 13.0, 780, 2.5),
    (22.0, 66.0, 6.0, 28.0, 25.0, 11.5, 410, 1.8),
    (0.0, 10.6, 0.0, 10.6, 10.6, 0.0, 12, 0.0),
    (17.5, 62.0, 9.0, 3.0, 1.0, 8.5, 1650, 2.2),
    (7.5, 70.0, 10.0, 18.0, 12.0, 1.3, 120, 8.0),
]


def _font(paths, size):
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default(size)


def _logo(draw: ImageDraw.ImageDraw, x: int, y: int, size: int, kind: str):
    colour = (20, 140, 40) if kind == "veg" else (120, 60, 20)
    draw.rectangle([x, y, x + size, y + size], outline=colour, width=max(3, size // 14))
    pad = size // 4
    draw.ellipse([x + pad, y + pad, x + size - pad, y + size - pad], fill=colour)


def render_label(seed: int = 0, font_px: int = 28, logo_kind: str | None = None, augment: str = "none") -> tuple[np.ndarray, dict]:
    """Return (BGR image, ground truth dict). augment: none | glare | blur | tilt | noisy | hard."""
    rng = random.Random(seed)
    tpl = rng.choice(TEMPLATES)
    prof = PROFILES[TEMPLATES.index(tpl)]
    fat, carb, protein, sugar, added, sat, sodium, fibre = prof
    serve = rng.choice([15, 20, 25, 30, 40])
    energy = round(4 * (carb + protein) + 9 * fat)
    logo_kind = logo_kind or rng.choice(["veg", "veg", "veg"])
    ingredients = "Ingredients: " + ", ".join(tpl["ing"]) + "."
    if tpl["cat"] in ("snacks", "biscuits"):
        ingredients += " May contain traces of peanut and soy."

    W = 1100
    f_body, f_bold, f_title = _font(FONT_PATHS, font_px), _font(FONT_BOLD_PATHS, font_px), _font(FONT_BOLD_PATHS, int(font_px * 1.5))
    img = Image.new("RGB", (W, 1500), (250, 248, 240))
    d = ImageDraw.Draw(img)
    y = 30
    d.text((40, y), tpl["name"].upper(), font=f_title, fill=(30, 30, 30)); y += int(font_px * 2.2)
    wrap = max(30, int(W / (font_px * 0.62)))
    for line in textwrap.wrap(ingredients, wrap):
        d.text((40, y), line, font=f_body, fill=(20, 20, 20)); y += int(font_px * 1.35)
    y += 30
    d.text((40, y), "NUTRITION INFORMATION", font=f_bold, fill=(0, 0, 0)); y += int(font_px * 1.5)
    d.text((40, y), f"Serving size: {serve} g", font=f_body, fill=(0, 0, 0)); y += int(font_px * 1.5)
    cols = [40, 520, 700, 900]
    d.text((cols[0], y), "Approx. values", font=f_bold, fill=(0, 0, 0))
    d.text((cols[1], y), "Per 100 g", font=f_bold, fill=(0, 0, 0))
    d.text((cols[2], y), f"Per serve ({serve} g)", font=f_bold, fill=(0, 0, 0))
    y += int(font_px * 1.6)
    f = serve / 100.0
    rows = [("Energy (kcal)", energy), ("Protein (g)", protein), ("Carbohydrate (g)", carb), ("Total Sugars (g)", sugar),
            ("Added Sugars (g)", added), ("Dietary Fibre (g)", fibre), ("Total Fat (g)", fat), ("Saturated Fat (g)", sat),
            ("Trans Fat (g)", 0.0), ("Sodium (mg)", sodium)]
    d.line([(40, y - 6), (W - 60, y - 6)], fill=(0, 0, 0), width=2)
    for label, v in rows:
        d.text((cols[0], y), label, font=f_body, fill=(0, 0, 0))
        d.text((cols[1], y), f"{v:g}", font=f_body, fill=(0, 0, 0))
        d.text((cols[2], y), f"{round(v * f, 2):g}", font=f_body, fill=(0, 0, 0))
        y += int(font_px * 1.5)
    y += 30
    _logo(d, 60, y, int(font_px * 2), logo_kind)
    d.text((60 + int(font_px * 2.6), y + 6), "Lic. No. 10015021000123", font=f_body, fill=(0, 0, 0))
    y += int(font_px * 3.5)
    img = img.crop((0, 0, W, min(1500, y + 20)))
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

    if augment in ("glare", "hard"):
        h, w = arr.shape[:2]
        for _ in range(3):
            cx, cy, r = rng.randint(100, w - 100), rng.randint(100, h - 100), rng.randint(14, 30)
            cv2.circle(arr, (cx, cy), r, (255, 255, 255), -1)
            arr = cv2.GaussianBlur(arr, (3, 3), 0)
    if augment in ("blur", "hard"):
        arr = cv2.GaussianBlur(arr, (0, 0), 1.2)
    if augment in ("tilt", "hard"):
        h, w = arr.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-3, 3), 1.0)
        arr = cv2.warpAffine(arr, M, (w, h), borderValue=(250, 248, 240))
    if augment in ("noisy", "hard"):
        noise = np.random.default_rng(seed).normal(0, 10, arr.shape)
        arr = np.clip(arr.astype(float) + noise, 0, 255).astype("uint8")
    if augment in ("hard",):  # uneven lighting
        h, w = arr.shape[:2]
        grad = np.linspace(0.75, 1.05, w)[None, :, None]
        arr = np.clip(arr * grad, 0, 255).astype("uint8")

    truth = {
        "product_name": tpl["name"], "category": tpl["cat"], "ingredients_text": ingredients,
        "serving_size_g": serve, "veg_logo": logo_kind,
        "nutrients_per_100g": {"energy": energy, "protein": protein, "total_sugar": sugar, "added_sugar": added,
                               "total_fat": fat, "saturated_fat": sat, "sodium": sodium},
        "ins": sorted({c.lower() for c in __import__("re").findall(r"INS\s*(\d{3,4}[a-z]?(?:\([ivx]+\))?)", ingredients)}),
        "synthetic": True,
    }
    return arr, truth
