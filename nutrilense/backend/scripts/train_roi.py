"""Train the 4-class YOLOv8-nano ROI detector (ROI_NIP, ROI_ING, ROI_LOGO, ROI_CODE).

You must supply labelled images (Roboflow / Label Studio export in YOLOv8 format). No weights are shipped.
    pip install -r requirements-extra.txt
    python scripts/train_roi.py --data ../data/roi_dataset --epochs 100
The best weights are copied to data/weights/nutrilense_roi.pt, which the pipeline picks up automatically.
"""
import argparse
import shutil
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True, help="folder with train/ valid/ images+labels")
ap.add_argument("--epochs", type=int, default=100)
ap.add_argument("--imgsz", type=int, default=960)
ap.add_argument("--batch", type=int, default=8)
a = ap.parse_args()

data = Path(a.data).resolve()
yaml = data / "nutrilense.yaml"
yaml.write_text(f"path: {data}\ntrain: train/images\nval: valid/images\nnames:\n  0: ROI_NIP\n  1: ROI_ING\n  2: ROI_LOGO\n  3: ROI_CODE\n")

from ultralytics import YOLO  # noqa: E402
model = YOLO("yolov8n.pt")        # downloads pretrained nano weights on first use
res = model.train(data=str(yaml), epochs=a.epochs, imgsz=a.imgsz, batch=a.batch, project=str(data / "runs"), name="roi")
best = Path(res.save_dir) / "weights" / "best.pt"
dst = Path(__file__).resolve().parents[1] / "data" / "weights" / "nutrilense_roi.pt"
dst.parent.mkdir(parents=True, exist_ok=True)
shutil.copy(best, dst)
print("Copied", best, "->", dst)
