"""Create ROI annotations for ingredient panel detection.

Uses OpenCV contour-based text block detection (no OCR needed) to find
ingredient list regions in ingredient-focused images, and saves
YOLO-format annotations.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import json
import random
import shutil
from nutrilense.preprocess import decode_image

DATA = Path("data/eval_set")
IMAGES = DATA / "images"
GT = json.loads((DATA / "ground_truth.json").read_text(encoding="utf-8"))

# Output YOLO dataset
YOLO_ROOT = Path("data/roi_dataset")
YOLO_IMG_TRAIN = YOLO_ROOT / "train" / "images"
YOLO_IMG_VAL = YOLO_ROOT / "valid" / "images"
YOLO_LBL_TRAIN = YOLO_ROOT / "train" / "labels"
YOLO_LBL_VAL = YOLO_ROOT / "valid" / "labels"

for d in [YOLO_IMG_TRAIN, YOLO_IMG_VAL, YOLO_LBL_TRAIN, YOLO_LBL_VAL]:
    d.mkdir(parents=True, exist_ok=True)

# Select ingredient images that have ground truth
ingredient_names = sorted(
    n for n in GT
    if n.endswith("_ingredients.jpg") and (IMAGES / n).exists()
)

print(f"Found {len(ingredient_names)} ingredient images in ground truth")

random.seed(42)
sample = random.sample(ingredient_names, min(30, len(ingredient_names)))
sample.sort()

print(f"Annotating {len(sample)} images...")


def yolo_bbox(x1, y1, x2, y2, img_w, img_h):
    xc = (x1 + x2) / 2 / img_w
    yc = (y1 + y2) / 2 / img_h
    w = (x2 - x1) / img_w
    h = (y2 - y1) / img_h
    return xc, yc, w, h


def find_text_blocks(gray):
    """Find text blocks using threshold + contour detection."""
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3))
    dilated = cv2.dilate(th, kernel, iterations=1)
    cnts, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w < 30 or h < 15:
            continue
        if w > gray.shape[1] * 0.95 or h > gray.shape[0] * 0.95:
            continue
        boxes.append((x, y, w, h))
    return boxes


def merge_boxes(boxes, gap=8):
    if not boxes:
        return []
    boxes = sorted(boxes, key=lambda b: (b[1], b[0]))
    merged = [list(boxes[0])]
    for bx, by, bw, bh in boxes[1:]:
        last = merged[-1]
        lx, ly, lw, lh = last
        if (bx <= lx + lw + gap and bx + bw + gap >= lx and
                by <= ly + lh + gap and by + bh + gap >= ly):
            nx = min(lx, bx)
            ny = min(ly, by)
            nx2 = max(lx + lw, bx + bw)
            ny2 = max(ly + lh, by + bh)
            merged[-1] = [nx, ny, nx2 - nx, ny2 - ny]
        else:
            merged.append([bx, by, bw, bh])
    return [tuple(m) for m in merged]


train_count = 0
val_count = 0
skipped = 0

for i, name in enumerate(sample):
    img_path = IMAGES / name
    img = decode_image(img_path.read_bytes())
    h, w = img.shape[:2]

    # Downscale for faster processing (annotations scaled back up)
    scale = 1.0
    if max(h, w) > 1200:
        scale = 1200 / max(h, w)
        proc = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    else:
        proc = img

    ph, pw = proc.shape[:2]
    gray = cv2.cvtColor(proc, cv2.COLOR_BGR2GRAY)

    blocks = find_text_blocks(gray)
    blocks = merge_boxes(blocks)

    if not blocks:
        # Fallback: full image
        blocks = [(0, 0, pw, ph)]
        skipped += 1

    # Take the largest block as the ingredient panel
    blocks.sort(key=lambda b: -b[2] * b[3])
    bx, by, bw, bh = blocks[0]

    # Scale back to original resolution
    x1 = int(bx / scale)
    y1 = int(by / scale)
    x2 = int((bx + bw) / scale)
    y2 = int((by + bh) / scale)

    # Clip
    x1 = max(0, min(x1, w))
    y1 = max(0, min(y1, h))
    x2 = max(x1 + 1, min(x2, w))
    y2 = max(y1 + 1, min(y2, h))

    is_val = (i % 5 == 0)
    img_dst = YOLO_IMG_VAL if is_val else YOLO_IMG_TRAIN
    lbl_dst = YOLO_LBL_VAL if is_val else YOLO_LBL_TRAIN

    dst_img = img_dst / name
    if not dst_img.exists():
        shutil.copy2(img_path, dst_img)

    label_name = name.rsplit(".", 1)[0] + ".txt"
    xc, yc, wb, hb = yolo_bbox(x1, y1, x2, y2, w, h)
    # Class 1 = ROI_ING
    (lbl_dst / label_name).write_text(f"1 {xc:.6f} {yc:.6f} {wb:.6f} {hb:.6f}", encoding="utf-8")

    if is_val:
        val_count += 1
    else:
        train_count += 1

    print(f"  {name}: box=({x1},{y1},{x2},{y2}), {'val' if is_val else 'train'}")

yaml_content = f"""path: {YOLO_ROOT.resolve()}
train: train/images
val: valid/images
names:
  0: ROI_NIP
  1: ROI_ING
  2: ROI_LOGO
  3: ROI_CODE
"""
(YOLO_ROOT / "nutrilense.yaml").write_text(yaml_content, encoding="utf-8")

print(f"\nDone: {train_count} train, {val_count} val, {skipped} full-image fallback")
print(f"Dataset YAML: {YOLO_ROOT / 'nutrilense.yaml'}")
