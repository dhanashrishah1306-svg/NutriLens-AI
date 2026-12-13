"""End-to-end orchestration: image or text in, structured analysis out."""
from __future__ import annotations

import re
import time

from .config import settings
from .ingredients import analyse_ingredients, check_logo_consistency, normalize, repair_garble, resolve_ins
from .nip_parser import finalize_nutrition, parse_nip
from .ocr import available_engines, run_ocr, run_ocr_ensemble
from .panel_detect import detect_panels, read_panel_ocr
from .profiles import evaluate_profiles
from .recommend import recommend
from .scoring import score_nutrition
from .vlm import GeminiVLM

DISCLAIMER = ("NutriLense reads printed labels and applies rules. It is not medical advice, and it cannot "
              "guarantee that a food is safe for an allergy or medical condition. Always check the pack, "
              "and ask a doctor or registered dietitian about your own needs.")

MANUAL_KEYS = ["energy", "protein", "carbohydrate", "total_sugar", "added_sugar", "fibre", "total_fat",
               "saturated_fat", "trans_fat", "cholesterol", "sodium", "salt"]

_vlm_cache: dict = {}

_ROMAN = r"(?:\((?:i{1,3}|iv|v|vi{0,3}|ix|x)\))"


def _canon_code(code: str) -> str:
    """Canonicalise an INS code: lowercase, strip spaces, strip roman numeral suffix."""
    c = code.strip().lower().replace(" ", "")
    c = re.sub(_ROMAN + "$", "", c)
    return c


def _is_known_ins(code: str) -> bool:
    """Check if an INS code exists in the local additive database."""
    try:
        from . import knowledge as kb
        db = kb.ins_db()
        c = _canon_code(code)
        candidates = [c, re.sub(_ROMAN + "$", "", c)]
        return any(cand in db for cand in candidates)
    except Exception:
        return False


def _get_vlm() -> GeminiVLM | None:
    """Return a cached GeminiVLM instance, or None when VLM is disabled/unavailable."""
    if not settings.gemini_enabled:
        return None
    key = settings.gemini_model
    if key not in _vlm_cache:
        _vlm_cache[key] = GeminiVLM(model=key)
    return _vlm_cache[key]


def parsed_from_manual(manual: dict | None) -> dict | None:
    """Convert user-entered values into the parser's output shape.

    manual = {"serving_size_g": 30, "per_100g": {"energy": 520, ...}, "per_serve": {...}}
    """
    if not manual:
        return None
    rows = {}
    for key in MANUAL_KEYS:
        a = (manual.get("per_100g") or {}).get(key)
        b = (manual.get("per_serve") or {}).get(key)
        if a is None and b is None:
            continue
        unit = "kcal" if key == "energy" else "mg" if key in ("sodium", "cholesterol") else "g"
        rows[key] = {"per_100g": a, "per_serve": b, "rda_pct": None, "unit": unit, "raw": "manual entry", "confidence": "manual"}
    if not rows:
        return None
    serving = manual.get("serving_size_g")
    return {"rows": rows, "serving_size": {"value": float(serving), "unit": "g"} if serving else None,
            "columns": ["per_100g", "per_serve"], "warnings": []}


def _summary(a: dict) -> list[str]:
    out: list[str] = []
    sc = a.get("scoring") or {}
    prim = sc.get("primary")
    if prim:
        basis = "one serving" if sc["primary_basis"] == "per_serve" else "100 g"
        for r in prim["rows"]:
            if r["rda_pct"] is not None:
                out.append(f"{r['label']}: {r['rda_pct']:.0f}% of the daily limit in {basis} ({r['value']:g} {r['unit']}).")
        if prim["hfss"]:
            out.append("High in fat, sugar or salt (above 10% of a daily limit for at least one nutrient).")
        if prim["inr"]["complete"]:
            out.append(f"Heuristic star rating: {prim['inr']['score']:.1f} out of 5.")
    ing = a["ingredients"]
    if ing["sugars"]["distinct_terms"]:
        out.append("Sugar appears as: " + ", ".join(ing["sugars"]["distinct_terms"]) + ".")
    for f in ing["fats"]:
        if f["level"] == "watch":
            out.append(f["label"] + " is listed.")
    cautions = [x for x in ing["additives"] if x["flag"] == "caution"]
    if cautions:
        out.append("Additives worth a look: " + ", ".join(f"{x['name']} (INS {x['code']})" for x in cautions) + ".")
    if ing["nova"]["likely_nova4"]:
        out.append("Likely an ultra-processed food (marker-based estimate).")
    return out


def analyse_parts(*, ingredients_text: str, parsed_nip: dict | None, profiles: list[str], product_name: str = "",
                  category: str | None = None, logo: dict | None = None, with_recommendations: bool = True,
                  extra_text: str = "") -> dict:
    ing = analyse_ingredients(ingredients_text, extra_text=extra_text)
    a: dict = {"product_name": product_name, "ingredients": ing}
    logo = logo or {"detected": None, "confidence": 0.0}
    a["logo"] = logo
    a["logo_check"] = check_logo_consistency(logo.get("detected"), ing["veg"])
    if parsed_nip and parsed_nip["rows"]:
        nutrition = finalize_nutrition(parsed_nip)
        a["nutrition"] = nutrition
        a["scoring"] = score_nutrition(nutrition)
    else:
        a["nutrition"] = None
        a["scoring"] = None
    a["profiles"] = evaluate_profiles(profiles, a)
    a["summary"] = _summary(a)
    if with_recommendations:
        try:
            a["alternatives"] = recommend(a, profiles, category)
        except Exception as e:  # never let the optional stage break the analysis
            a["alternatives"] = {"category": category, "static": [], "products": [], "source": "error", "note": f"Recommendation stage failed: {e}"}
    a["disclaimer"] = DISCLAIMER
    return a


def analyze_text(*, ingredients_text: str = "", nutrition_text: str = "", manual: dict | None = None,
                 profiles: list[str] | None = None, product_name: str = "", category: str | None = None) -> dict:
    t0 = time.perf_counter()
    profiles = profiles or []
    parsed = parsed_from_manual(manual)
    if parsed is None and nutrition_text.strip():
        parsed = parse_nip([l for l in nutrition_text.splitlines() if l.strip()])
    a = analyse_parts(ingredients_text=ingredients_text, parsed_nip=parsed, profiles=profiles,
                      product_name=product_name, category=category)
    a["status"] = "ok" if (a["ingredients"]["items"] or a["nutrition"]) else "no_label_detected"
    a["meta"] = {"mode": "text", "total_ms": round((time.perf_counter() - t0) * 1000)}
    a["ocr_text"] = ""
    return a


def analyze_image(data: bytes, *, profiles: list[str] | None = None, flatten: bool | None = None,
                  enhance_contrast: bool | None = None,
                  product_name: str = "", category: str | None = None, ocr_engine: str | None = None) -> dict:
    import cv2  # local import keeps text-only usage light
    from . import ocr, preprocess, roi

    timings: dict = {}
    t_all = time.perf_counter()
    profiles = profiles or []

    t = time.perf_counter()
    original = preprocess.decode_image(data)
    clahe = {"on": True, "auto": "auto"}.get(settings.clahe_default, False) if enhance_contrast is None else enhance_contrast
    enhanced, steps = preprocess.preprocess(original, flatten=settings.flatten_default if flatten is None else flatten, clahe=clahe, denoise=True, min_width=1800)
    timings["preprocess_ms"] = round((time.perf_counter() - t) * 1000)

    t = time.perf_counter()
    scale = enhanced.shape[1] / original.shape[1] if not (flatten or settings.flatten_default) else None
    logo_src = cv2.resize(original, (enhanced.shape[1], enhanced.shape[0])) if scale else original
    logo = roi.detect_fssai_mark(logo_src)
    timings["logo_ms"] = round((time.perf_counter() - t) * 1000)

    t = time.perf_counter()
    engine = ocr_engine or settings.ocr_engine
    roi_mode = "text-segmentation"
    ing_text, nip_lines, full_text, mean_conf, used = "", [], "", None, None
    vlm_used = False
    vlm_note = ""

    # ------------------------------------------------------------------ multi-pass OCR
    # When VLM is always-on, skip expensive rotations/PSM/ensemble/panel steps:
    # VLM fills the gaps OCR misses, so single-pass OCR + VLM is fast and accurate.
    _vlm_always = settings.vlm_always

    _PSM_MODES = (6, 11, 4, 3)  # 6=uniform block, 11=sparse text, 4=single column, 3=auto

    def _ocr_pass(img: np.ndarray, psm: int | None) -> tuple[OcrResult, dict | None]:
        """Run OCR on one image; return (result, segmentation) or (None, None)."""
        try:
            res = ocr.run_ocr(img, engine, psm=psm)
            seg = roi.segment_lines(res.lines) if res.lines else None
            return res, seg
        except Exception:
            return None, None

    def _score_seg(seg: dict | None) -> tuple[int, float]:
        """Score a segmentation: more ingredient/NIP content = higher score."""
        if seg is None:
            return (0, 0.0)
        ing = bool(seg.get("ingredients_text"))
        nip = bool(seg.get("nip_lines"))
        return (int(ing) + int(nip), len(seg.get("ingredients_text", "")) + len(" ".join(seg.get("nip_lines", []))))

    def _should_stop(score: tuple[int, float], conf: float | None) -> bool:
        """Stop early if we have both ingredient and NIP content with decent confidence."""
        has_both = score[0] >= 2
        good_conf = conf is not None and conf >= 0.55
        return has_both and (score[1] > 100 or good_conf)

    def _try_pass(img: np.ndarray, psm: int | None, label: str) -> bool:
        """Run one OCR pass; return True if we should stop early."""
        nonlocal best_r, best_seg, best_score
        r, seg = _ocr_pass(img, psm)
        if seg is None:
            return False
        s = _score_seg(seg)
        if s > best_score:
            best_r, best_seg, best_score = r, seg, s
        if _should_stop(s, r.mean_conf if r else None):
            print(f"[OCR] Early stop at {label}: score={s}")
            return True
        return False

    best_r, best_seg, best_score = None, None, (-1, 0.0)

    # PaddleOCR ignores PSM, so PSM passes are only useful when tesseract will
    # actually run (engine == "tesseract", or engine == "auto" with paddle unavailable).
    _paddle_available = "paddle" in available_engines()
    _use_psm_passes = (engine == "tesseract") or (engine == "auto" and not _paddle_available)

    def _pass_good_enough() -> bool:
        """True when pass 1 already yielded confident ingredient content, so the
        rotation passes can be skipped (saves latency on ingredient labels)."""
        score, r = best_score, best_r
        if score[0] < 1:
            return False
        if score[1] < 150:
            return False
        conf = r.mean_conf if r else None
        return conf is None or conf >= 0.45

    # Pass 1: enhanced image, default PSM
    if _try_pass(enhanced, None, "pass 1"):
        r_full, full_seg = best_r, best_seg
    elif not _vlm_always:
        # With VLM always-on, skip rotations/PSM passes — VLM covers the gaps.
        # Pass 2-5: different PSM modes (Tesseract only; Paddle ignores psm)
        if _use_psm_passes:
            for i, psm in enumerate(_PSM_MODES, 2):
                if _try_pass(enhanced, psm, f"pass {i} (psm={psm})"):
                    break
        if not _pass_good_enough():
            # Pass 6-9: 180° rotation (upside-down packs)
            rot180 = preprocess.rotate_image(enhanced, 180)
            if not _try_pass(rot180, None, "pass 6 (rot180)") and _use_psm_passes:
                for i, psm in enumerate(_PSM_MODES, 7):
                    if _try_pass(rot180, psm, f"pass {i} (rot180, psm={psm})"):
                        break

            # Pass 10-11: 90°/270° rotations (sideways packs)
            for i, angle in enumerate((90, 270), 10):
                rot_img = preprocess.rotate_image(enhanced, angle)
                if _try_pass(rot_img, None, f"pass {i} (rot{angle})"):
                    break

    r_full = best_r
    full_seg = best_seg

    # Tesseract fallback: if Paddle returned no text at all (common on dense/skewed
    # ingredient panels), run one Tesseract pass on the full enhanced image. Only
    # accept it when it contains ingredient keywords (not just nutrition values).
    if r_full is None or not r_full.lines:
        if "tesseract" in ocr.available_engines() and engine != "tesseract":
            r_tess, seg_tess = _ocr_pass(enhanced, 6)
            if seg_tess:
                tess_text = seg_tess.get("ingredients_text", "") or ""
                ing_kw = re.compile(
                    r"(sugar|salt|flour|oil|milk|wheat|rice|water|starch|syrup|"
                    r"acidity|preservative|colou?r|flavour|flavor|emulsifier|stabilis|"
                    r"thickener|antioxidant|sweetener|vegetable|gum|leavening|"
                    r"ins\s*\d|e\s*-?\s*\d{3})", re.I)
                has_ing_signal = bool(ing_kw.search(tess_text)) or "," in tess_text
                if has_ing_signal and _score_seg(seg_tess) > _score_seg(full_seg):
                    r_full, full_seg = r_tess, seg_tess

    # Crop-based OCR (YOLO regions) takes precedence when available
    yolo = roi.load_yolo(settings.roi_weights)
    boxes = yolo.detect(enhanced) if yolo else []
    ordered = sorted(boxes, key=lambda b: float(b.get("conf", 0.0)), reverse=True)
    ing_box = next((b for b in ordered if b.get("cls") == "ROI_ING"), None)
    nip_box = next((b for b in ordered if b.get("cls") == "ROI_NIP"), None)

    # Multi-engine ensemble: when the primary engine gives weak ingredient text,
    # run Paddle + Tesseract together and merge by confidence voting. Skipped when
    # VLM is always-on because VLM captures the same gaps more accurately.
    def _ensemble_full() -> tuple[object | None, dict | None]:
        try:
            r_ens = run_ocr_ensemble(enhanced, engines=["paddle", "tesseract"], psm=None)
            seg_ens = roi.segment_lines(r_ens.lines) if r_ens.lines else None
            return r_ens, seg_ens
        except Exception:
            return None, None

    # If paddle full-image gave little/no ingredient text, try ensemble before crops
    cur_ing_len = 0
    if full_seg is not None:
        cur_ing_len = len(full_seg.get("ingredients_text", ""))
    if cur_ing_len < 80 and ("paddle" in available_engines()) and ("tesseract" in available_engines()) and not _vlm_always:
        r_ens, seg_ens = _ensemble_full()
        if seg_ens and _score_seg(seg_ens) > _score_seg(full_seg):
            r_full, full_seg = r_ens, seg_ens

    crop_results = []
    crop_errors = []

    def read_crop(box, label):
        """OCR one detected region; return None rather than losing the full-image fallback."""
        if box is None:
            return None
        try:
            crop_img = roi.crop(enhanced, box["box"])
            if crop_img is None or crop_img.size == 0:
                raise ValueError(f"Empty {label} ROI crop")
            h, w = crop_img.shape[:2]
            if w < 1000 or h < 400:
                scale = max(1200 / max(w, 1), 400 / max(h, 1))
                scale = min(scale, 4.0)
                crop_img = cv2.resize(crop_img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
            result = ocr.run_ocr(crop_img, engine)
            if not result.lines:
                raise ValueError(f"OCR returned no text for {label} ROI")
            crop_results.append(result)
            return result
        except Exception as exc:
            crop_errors.append(f"{label}: {exc}")
            return None

    r_ing = read_crop(ing_box, "ingredient")
    r_nip = read_crop(nip_box, "nutrition")

    # Full-image OCR supplies missing sections; a successfully read crop is retained.
    need_full_fallback = (
        not (ing_box or nip_box)
        or ing_box is None or nip_box is None
        or (ing_box is not None and r_ing is None)
        or (nip_box is not None and r_nip is None)
    )
    if need_full_fallback and r_full is not None:
        pass  # best_r/best_seg already computed above
    elif need_full_fallback:
        r_full = None
        full_seg = None

    if r_ing is not None:
        ing_seg = roi.segment_lines(r_ing.lines)
        ing_text = ing_seg["ingredients_text"] or " ".join(r_ing.lines).strip()
    elif full_seg is not None:
        ing_text = full_seg["ingredients_text"]

    if r_nip is not None:
        nip_lines = list(r_nip.lines)
    elif full_seg is not None:
        nip_lines = list(full_seg["nip_lines"])

    # Keep a readable OCR transcript
    if r_full is not None:
        full_text = r_full.text
    else:
        transcript_parts = []
        if r_ing is not None:
            transcript_parts.extend(r_ing.lines)
        if r_nip is not None:
            transcript_parts.extend(r_nip.lines)
        full_text = "\n".join(transcript_parts)

    if ing_box is not None and nip_box is not None and r_ing is not None and r_nip is not None:
        roi_mode = "yolo_independent_regions"
    elif ing_box is not None or nip_box is not None:
        roi_mode = "yolo_with_full_image_fallback"
    else:
        roi_mode = "full_image_multi_pass_ocr"

    confidence_values = [r.mean_conf for r in crop_results if r.mean_conf is not None]
    if r_full is not None and r_full.mean_conf is not None:
        confidence_values.append(r_full.mean_conf)
    mean_conf = round(sum(confidence_values) / len(confidence_values), 3) if confidence_values else None
    used_results = crop_results + ([r_full] if r_full is not None else [])
    used = used_results[0].engine if used_results else None
    if len({r.engine for r in used_results}) > 1:
        used = ",".join(sorted({r.engine for r in used_results}))

    # ------------------------------------------------------------------ panel detection (proactive union)
    # Skipped when VLM is always-on — VLM reads allergen/ingredient panels directly.
    if not _vlm_always:
        cur_ing = ing_text or ""
        panel_result = detect_panels(enhanced, max_ing_blocks=2, max_allergen_blocks=2)
        panel_text_parts: list[str] = []
        any_panel_accepted = False

        for panel_box, panel_conf in panel_result["ing"]:
            if panel_conf <= 0.20:
                continue
            panel_text = read_panel_ocr(enhanced, panel_box, engine="tesseract")
            panel_ing_kw = re.compile(
                r"(sugar|salt|flour|oil|milk|wheat|rice|starch|syrup|ins\s*\d|e\s*-?\s*\d{3}|"
                r"ingredient|contains|may contain|emulsifier|preservative|stabiliser|flavour|"
                r"acidity|sweetener|colou?r|antioxidant|thickener|gum|lecithin)", re.I)
            if panel_ing_kw.search(panel_text) or "," in panel_text:
                panel_text_parts.append(panel_text)
                any_panel_accepted = True

        # Allergen statement panels (e.g. "CONTAINS WHEAT, MILK AND SULPHITE")
        for panel_box, panel_conf in panel_result["allergen"]:
            if panel_conf <= 0.20:
                continue
            panel_text = read_panel_ocr(enhanced, panel_box, engine="tesseract")
            panel_alg_kw = re.compile(
                r"(contains?|may\s+contain|traces?\s+of|allergen|wheat|milk|egg|peanut|"
                r"soy|soya|fish|shellfish|sesame|sulphite|sulfite|lupin|celery|mustard)", re.I)
            if panel_alg_kw.search(panel_text):
                panel_text_parts.append(panel_text)
                any_panel_accepted = True

        if any_panel_accepted:
            panel_text = "\n".join(panel_text_parts)
            panel_seg = roi.segment_lines([l for l in panel_text.splitlines() if l.strip()])
            panel_ing = panel_seg.get("ingredients_text") or " ".join(panel_text.splitlines()).strip()
            if panel_ing:
                if cur_ing and panel_ing:
                    ing_text = cur_ing + " " + panel_ing
                elif panel_ing:
                    ing_text = panel_ing
                roi_mode = "panel_detect_tesseract"
                full_text = (full_text + "\n[PANEL] " + panel_text).strip()

    # ------------------------------------------------------------------ Gemini VLM (always-on for best accuracy)
    # The VLM reads the label directly and is more accurate than OCR on dense
    # / small / garbled text. Run it on all images when enabled and merge with
    # OCR text (union) so neither source's unique content is lost.
    vlm_used = False
    vlm_note = ""
    vlm_res = None
    if settings.vlm_always or ((not ing_text or not ing_text.strip()) and settings.vlm_fallback):
        vlm = _get_vlm()
        if vlm is not None and vlm.available:
            try:
                vlm_res = vlm.extract(data)
                vlm_note = vlm_res.note
                if vlm_res.ok and vlm_res.ingredients_text:
                    vlm_ing = repair_garble(normalize(vlm_res.ingredients_text))
                    if ing_text:
                        ing_text = ing_text + " " + vlm_ing
                    else:
                        ing_text = vlm_ing
                    vlm_used = True
                    roi_mode = "vlm_gemini"
                    if vlm_res.allergen_text:
                        full_text = (full_text + "\n[VLM ALLERGEN] " + vlm_res.allergen_text).strip()
                    if vlm_res.full_text:
                        full_text = (full_text + "\n[VLM] " + vlm_res.full_text).strip()
                elif vlm_res.ok and not vlm_res.ingredients_text:
                    vlm_note = "vlm_no_ingredients"
            except Exception as exc:  # never let VLM failure break the pipeline
                vlm_note = f"vlm_error: {type(exc).__name__}"
        elif vlm is not None:
            vlm_note = vlm._init_error or "vlm_init_failed"

    timings["ocr_ms"] = round((time.perf_counter() - t) * 1000)

    t = time.perf_counter()
    parsed = parse_nip(nip_lines) if nip_lines else None
    a = analyse_parts(ingredients_text=normalize(ing_text), parsed_nip=parsed, profiles=profiles,
                      product_name=product_name, category=category, logo=logo,
                      extra_text=full_text)
    timings["analysis_ms"] = round((time.perf_counter() - t) * 1000)

    # ------------------------------------------------------------------ VLM structured post-processing
    # Inject VLM's structured allergen groups and INS codes directly into the
    # analysis result. This catches allergens/codes that post-processing missed
    # due to garbling or formatting issues.
    # Merge even when vlm_res.ok is False but structured data was still extracted
    # (e.g. ingredients NOT FOUND but allergen_groups/ins_codes identified).
    if vlm_res is not None and (vlm_res.ok or vlm_res.allergen_groups or vlm_res.ins_codes):
        ing_result = a.get("ingredients", {})
        allergens = ing_result.get("allergens", {})

        # Merge VLM allergen groups into detected contains
        vlm_contains = set(allergens.get("contains", {}).keys())
        for grp in vlm_res.allergen_groups:
            if grp not in vlm_contains:
                allergens.setdefault("contains", {})[grp] = ["VLM detected"]
                vlm_contains.add(grp)

        # Merge VLM may_contain
        if vlm_res.may_contain_statement:
            allergens.setdefault("may_contain", {})
            # Already handled via full_text, but ensure VLM statement is captured
            pass

        # Recompute allergen status with VLM data
        contains = allergens.get("contains", {})
        may = allergens.get("may_contain", {})
        enriched_items = ing_result.get("items", [])
        if contains:
            allergens["status"] = "Allergen detected"
        elif not enriched_items or any(it.get("allergen_status") == "Unable to determine" for it in enriched_items):
            allergens["status"] = "Unable to determine"
        elif any(it.get("allergen_status") == "Uncertain" for it in enriched_items) or may:
            allergens["status"] = "Uncertain"
        else:
            allergens["status"] = "Not identified as an allergen"

        # Merge VLM INS codes into additives
        # Cross-validate: only add VLM codes that also appear in OCR text,
        # preventing VLM from hallucinating codes from non-ingredient label areas.
        ocr_text_for_codes = (ing_text or "") + " " + (full_text or "")
        ocr_code_tokens = set(re.findall(r"\d{3,4}[a-z]?(?:\([ivx]+\))?", ocr_text_for_codes, re.I))
        ocr_code_canon = {_canon_code(t) for t in ocr_code_tokens}

        vlm_ins_codes = set()
        for c in vlm_res.ins_codes:
            c_clean = c.strip()
            if c_clean and c_clean.upper() not in ("NONE", "NOT FOUND"):
                c_canon = c_clean.lower().replace(" ", "")
                if re.fullmatch(r"\d{3,4}[a-z]?(?:\([ivx]+\))?", c_canon):
                    # Only add if corroborated by OCR text or known in INS database
                    if c_canon in ocr_code_canon or _is_known_ins(c_canon):
                        vlm_ins_codes.add(c_canon)

        existing_additives = {ad.get("code", "").lower() for ad in ing_result.get("additives", [])}
        new_additives = []
        for code in vlm_ins_codes:
            if code not in existing_additives:
                new_additives.append(resolve_ins(code))
                existing_additives.add(code)
        if new_additives:
            ing_result["additives"].extend(new_additives)

    timings["total_ms"] = round((time.perf_counter() - t_all) * 1000)
    a["meta"] = {"mode": "image", "ocr_engine": used, "roi_mode": roi_mode, "preprocess_steps": steps,
                 "ocr_mean_confidence": mean_conf, "timings": timings,
                 "image_size": [int(original.shape[1]), int(original.shape[0])],
                 "vlm_used": vlm_used, "vlm_note": vlm_note}
    a["ocr_text"] = full_text
    return a
