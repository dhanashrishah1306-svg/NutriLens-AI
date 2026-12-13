"""Stage 1: optical enhancement for photographed packaging (OpenCV).

Implemented: upscale, bilateral denoise, CLAHE on LAB L-channel (clip 3.0, tiles 8x8),
specular-glare inpainting (Telea / fast marching) and optional perspective flattening.
Not implemented: Thin-Plate-Spline cylindrical de-warping (see docs/RESEARCH_NOTES.md).
"""
from __future__ import annotations

import cv2
import numpy as np


def decode_image(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not decode the image. Use a JPEG, PNG or WebP file.")
    return img


def is_likely_sideways(img: np.ndarray) -> bool:
    """Fast gradient-projection check for 90-degree rotated text labels."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if max(h, w) > 800:
        scale = 800 / max(h, w)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    # Horizontal text lines have strong horizontal edges (gy) and row-wise energy variance;
    # 90-degree rotated text has strong vertical edges (gx) and column-wise variance.
    row_energy = np.abs(gy).mean(axis=1)
    col_energy = np.abs(gx).mean(axis=0)
    return float(col_energy.std()) > 1.25 * float(row_energy.std())


def rotate_image(img: np.ndarray, angle: int) -> np.ndarray:
    """Rotate image by 90, 180, or 270 degrees clockwise."""
    if angle == 90:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    if angle == 180:
        return cv2.rotate(img, cv2.ROTATE_180)
    if angle == 270:
        return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return img


def _order_quad(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype("float32")
    s, d = pts.sum(axis=1), np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype="float32")


def flatten_perspective(img: np.ndarray) -> tuple[np.ndarray, bool]:
    """Warp the largest 4-corner contour to a rectangle. Skips if the result looks implausible."""
    h, w = img.shape[:2]
    gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 50, 150), None, iterations=1)
    cnts, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    best = None
    for c in sorted(cnts, key=cv2.contourArea, reverse=True)[:5]:
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        area = cv2.contourArea(approx)
        if len(approx) == 4 and 0.40 * w * h < area < 0.92 * w * h:
            best = approx
            break
    if best is None:
        return img, False
    quad = _order_quad(best)
    tl, tr, br, bl = quad
    out_w = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
    out_h = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
    if out_w < 200 or out_h < 200 or not (0.3 < out_w / out_h < 3.5):
        return img, False
    dst = np.array([[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]], dtype="float32")
    H = cv2.getPerspectiveTransform(quad, dst)
    return cv2.warpPerspective(img, H, (out_w, out_h)), True


def inpaint_glare(img: np.ndarray) -> tuple[np.ndarray, float]:
    """Inpaint small, bright, unsaturated blobs that stand out from their surroundings (specular glare).

    Guards against damaging normal labels: white paper is also bright, so a pixel only counts as glare if
    it is saturated-white AND clearly brighter than its local background; blobs larger than 1.5% of the
    frame are ignored, and nothing is touched if candidates cover more than 8% of the image.
    """
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    v = hsv[..., 2]
    bg = cv2.GaussianBlur(v, (0, 0), sigmaX=max(15, min(img.shape[:2]) // 25))
    mask = ((v > 245) & (hsv[..., 1] < 50) & (v.astype(np.int16) - bg.astype(np.int16) > 30)).astype("uint8") * 255
    total = mask.size
    if mask.sum() / 255 > 0.08 * total:
        return img, 0.0
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = np.zeros_like(mask)
    for i in range(1, n):
        a = stats[i, cv2.CC_STAT_AREA]
        if 40 <= a <= 0.015 * total:
            keep[labels == i] = 255
    frac = float((keep > 0).sum() / total)
    if frac == 0:
        return img, 0.0
    keep = cv2.dilate(keep, np.ones((5, 5), np.uint8), iterations=1)
    return cv2.inpaint(img, keep, 3, cv2.INPAINT_TELEA), frac


def clahe_lab(img: np.ndarray, clip: float = 3.0, tiles: int = 8) -> np.ndarray:
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = cv2.createCLAHE(clipLimit=clip, tileGridSize=(tiles, tiles)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def needs_contrast_fix(img: np.ndarray) -> tuple[bool, dict]:
    """Decide whether CLAHE is likely to help: uneven lighting or low overall contrast.

    In development tests CLAHE and bilateral filtering did not improve OCR on clean images (docs/RESEARCH_NOTES.md), so both
    are opt-in. This heuristic is kept for experiments on real photos.
    """
    l = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
    small = cv2.resize(l, (64, 64), interpolation=cv2.INTER_AREA)
    # illumination unevenness: spread of the large-scale brightness after removing text (use a high percentile per tile)
    tiles = l[: l.shape[0] // 8 * 8, : l.shape[1] // 8 * 8].reshape(8, l.shape[0] // 8, 8, l.shape[1] // 8)
    bg = np.percentile(tiles, 90, axis=(1, 3))
    unevenness = float(bg.std())
    contrast = float(np.percentile(small, 95) - np.percentile(small, 5))
    return (unevenness > 12.0 or contrast < 70.0), {"unevenness": round(unevenness, 1), "contrast": round(contrast, 1)}


def preprocess(img: np.ndarray, *, flatten: bool = False, glare: bool = True, clahe: bool | str = False,
               denoise: bool = False, min_width: int = 1400) -> tuple[np.ndarray, list[str]]:
    """clahe: True | False (default) | "auto" (only when lighting is uneven or contrast is low).
    denoise: bilateral filter, off by default (opt-in for noisy photos)."""
    steps: list[str] = []
    h, w = img.shape[:2]
    if w < min_width:
        scale = min_width / w
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        steps.append(f"upscaled x{scale:.2f}")
        if scale >= 1.5:
            gaussian = cv2.GaussianBlur(img, (0, 0), 1.0)
            img = cv2.addWeighted(img, 1.3, gaussian, -0.3, 0)
            steps.append("edge sharpen")
    if max(img.shape[:2]) > 3200:
        scale = 3200 / max(img.shape[:2])
        img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        steps.append(f"downscaled x{scale:.2f}")
    if flatten:
        img, ok = flatten_perspective(img)
        steps.append("perspective flattened" if ok else "perspective flatten skipped (no clear label quadrilateral)")
    if denoise:
        img = cv2.bilateralFilter(img, d=5, sigmaColor=40, sigmaSpace=40)
        steps.append("bilateral filter")
    if glare:
        img, frac = inpaint_glare(img)
        steps.append(f"glare inpainted ({frac * 100:.2f}% of pixels)" if frac else "no glare found")
    if clahe == "auto":
        do, stats = needs_contrast_fix(img)
        steps.append(f"lighting check {stats}: " + ("CLAHE applied" if do else "CLAHE skipped"))
    else:
        do = bool(clahe)
    if do:
        img = clahe_lab(img)
        if clahe != "auto":
            steps.append("CLAHE (clip 3.0, 8x8)")
    return img, steps
