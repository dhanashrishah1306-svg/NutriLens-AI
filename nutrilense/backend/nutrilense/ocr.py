"""OCR back-ends behind one interface: PaddleOCR -> EasyOCR -> Tesseract (first available).

PaddleOCR and EasyOCR are optional installs (see INSTALL.md). Tesseract is the lightweight fallback.
Only English/Latin text is read; Hindi text on bilingual packs is not transcribed.
"""
from __future__ import annotations

import shutil
import statistics
from dataclasses import dataclass, field

import numpy as np

_ENGINES: dict = {}


@dataclass
class OcrItem:
    text: str
    conf: float
    box: tuple  # x1, y1, x2, y2


@dataclass
class OcrResult:
    engine: str
    items: list = field(default_factory=list)

    @property
    def lines(self) -> list[str]:
        return group_lines(self.items)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    @property
    def mean_conf(self) -> float | None:
        c = [i.conf for i in self.items if i.conf is not None and i.conf >= 0]
        return round(sum(c) / len(c), 3) if c else None


def group_lines(items: list[OcrItem]) -> list[str]:
    """Cluster word/segment boxes into reading-order text lines."""
    if not items:
        return []
    heights = [max(1, it.box[3] - it.box[1]) for it in items]
    tol = 0.6 * statistics.median(heights)
    items = sorted(items, key=lambda it: ((it.box[1] + it.box[3]) / 2, it.box[0]))
    lines, cur, cur_y = [], [], None
    for it in items:
        yc = (it.box[1] + it.box[3]) / 2
        if cur_y is None or abs(yc - cur_y) <= tol:
            cur.append(it)
            cur_y = yc if cur_y is None else (cur_y * (len(cur) - 1) + yc) / len(cur)
        else:
            lines.append(cur)
            cur, cur_y = [it], yc
    if cur:
        lines.append(cur)
    return [" ".join(i.text for i in sorted(ln, key=lambda i: i.box[0])) for ln in lines]


# --------------------------------------------------------------------------- engines

def available_engines() -> list[str]:
    out = []
    try:
        import paddleocr  # noqa: F401
        out.append("paddle")
    except Exception:
        pass
    try:
        import easyocr  # noqa: F401
        out.append("easyocr")
    except Exception:
        pass
    if shutil.which("tesseract"):
        try:
            import pytesseract  # noqa: F401
            out.append("tesseract")
        except Exception:
            pass
    return out


def _poly_to_box(poly) -> tuple:
    pts = np.array(poly, dtype=float).reshape(-1, 2)
    return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))


def _run_paddle(img: np.ndarray) -> list[OcrItem]:
    if "paddle" not in _ENGINES:
        print("[OCR] Initializing PaddleOCR engine...")
        from paddleocr import PaddleOCR
        try:
            _ENGINES["paddle"] = PaddleOCR(lang="en", use_textline_orientation=True)
        except TypeError:
            _ENGINES["paddle"] = PaddleOCR(lang="en", use_angle_cls=True, show_log=False)
    else:
        print("[OCR] Reusing cached PaddleOCR engine")
    eng = _ENGINES["paddle"]
    items: list[OcrItem] = []
    if hasattr(eng, "predict"):
        for res in eng.predict(img):
            data = res if isinstance(res, dict) else getattr(res, "json", {}).get("res", {})
            texts, scores = data.get("rec_texts", []), data.get("rec_scores", [])
            polys = data.get("rec_polys", data.get("dt_polys", []))
            for t, s, p in zip(texts, scores, polys):
                items.append(OcrItem(str(t), float(s), _poly_to_box(p)))
        return items
    result = eng.ocr(img, cls=True)
    for page in result or []:
        for poly, (text, score) in page or []:
            items.append(OcrItem(text, float(score), _poly_to_box(poly)))
    return items
# Duplicate block removed



def _run_easyocr(img: np.ndarray) -> list[OcrItem]:
    if "easyocr" not in _ENGINES:
        print("[OCR] Initializing EasyOCR engine...")
        import easyocr
        _ENGINES["easyocr"] = easyocr.Reader(["en"], gpu=False, verbose=False)
    else:
        print("[OCR] Reusing cached EasyOCR engine")
    out = []
    for poly, text, conf in _ENGINES["easyocr"].readtext(img):
        out.append(OcrItem(text, float(conf), _poly_to_box(poly)))
    return out


def _run_tesseract(img: np.ndarray, psm: int = 6) -> list[OcrItem]:
    import cv2
    import pytesseract
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    d = pytesseract.image_to_data(rgb, output_type=pytesseract.Output.DICT, config=f"--oem 3 --psm {psm}")
    out = []
    for i, txt in enumerate(d["text"]):
        txt = (txt or "").strip()
        if not txt:
            continue
        conf = float(d["conf"][i])
        x, y, w, h = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
        out.append(OcrItem(txt, conf / 100.0 if conf >= 0 else -1, (x, y, x + w, y + h)))
    return out


_RUNNERS = {"paddle": _run_paddle, "easyocr": _run_easyocr, "tesseract": _run_tesseract}


def _ensemble_merge(results: list[OcrResult]) -> OcrResult:
    """Merge OCR results from multiple engines into one deduplicated line list.

    Keeps the higher-confidence reading when two engines transcribe the same
    line closely (difflib ratio >= 0.85). This captures text that only one
    engine reads well (e.g. Paddle misses a line Tesseract catches).
    """
    import difflib

    all_lines: list[tuple[str, float, str]] = []  # (text, conf, engine)
    for r in results:
        for ln in r.lines:
            if ln.strip():
                all_lines.append((ln, r.mean_conf or 0.0, r.engine))

    # Dedup: for each line, keep best-conf reading; merge near-duplicates
    kept: list[tuple[str, float, str]] = []
    for text, conf, eng in sorted(all_lines, key=lambda x: -x[1]):
        dup = None
        for i, (kt, kc, ke) in enumerate(kept):
            ratio = difflib.SequenceMatcher(None, text.lower(), kt.lower()).ratio()
            if ratio >= 0.85:
                dup = i
                break
        if dup is None:
            kept.append((text, conf, eng))
        elif conf > kept[dup][1]:
            kept[dup] = (text, conf, eng)

    merged_text = "\n".join(t for t, _, _ in kept)
    mean_conf = round(sum(c for _, c, _ in kept) / len(kept), 3) if kept else None
    # Build synthetic items from merged lines so downstream grouping works
    items = [OcrItem(t, c, (0, 0, 0, 0)) for t, c, _ in kept]
    return OcrResult(engine="+".join(sorted({e for _, _, e in kept})), items=items)


def run_ocr_ensemble(img: np.ndarray, engines: list[str] | None = None,
                     psm: int | None = None) -> OcrResult:
    """Run OCR with multiple engines and merge results by confidence voting.

    Returns the union of confident readings across all available engines.
    Falls back to single-engine if only one is available.
    """
    avail = available_engines()
    if engines is None:
        engines = avail
    engines = [e for e in engines if e in avail]
    if not engines:
        raise RuntimeError("No OCR engine available for ensemble.")
    if len(engines) == 1:
        return run_ocr(img, engines[0], psm=psm)

    results: list[OcrResult] = []
    for name in engines:
        try:
            results.append(run_ocr(img, name, psm=psm))
        except Exception:
            continue
    if not results:
        raise RuntimeError(f"OCR ensemble failed on all engines: {engines}")
    if len(results) == 1:
        return results[0]
    return _ensemble_merge(results)


def run_ocr(img: np.ndarray, engine: str = "auto", psm: int | None = None) -> OcrResult:
    avail = available_engines()
    if engine == "auto":
        order = avail
    else:
        order = [engine] if engine in _RUNNERS else []
    if not order:
        raise RuntimeError(
            "No OCR engine is available. Install Tesseract (and `pip install pytesseract`) or "
            "`pip install -r requirements-ocr.txt` for PaddleOCR. See INSTALL.md.")
    last_err: Exception | None = None
    for name in order:
        try:
            if name == "tesseract" and psm is not None:
                import pytesseract  # noqa: F401
                rgb = __import__("cv2").cvtColor(img, __import__("cv2").COLOR_BGR2RGB)
                d = pytesseract.image_to_data(rgb, output_type=pytesseract.Output.DICT, config=f"--oem 3 --psm {psm}")
                items: list[OcrItem] = []
                for i, txt in enumerate(d["text"]):
                    txt = (txt or "").strip()
                    if not txt:
                        continue
                    conf = float(d["conf"][i])
                    x, y, w, h = d["left"][i], d["top"][i], d["width"][i], d["height"][i]
                    items.append(OcrItem(txt, conf / 100.0 if conf >= 0 else -1, (x, y, x + w, y + h)))
                return OcrResult(engine=name, items=items)
            return OcrResult(engine=name, items=_RUNNERS[name](img))
        except Exception as e:  # try the next engine
            last_err = e
    raise RuntimeError(f"OCR failed with engines {order}: {last_err}")
