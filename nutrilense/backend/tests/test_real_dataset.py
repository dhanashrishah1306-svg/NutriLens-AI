"""Smoke test on REAL photos, only when a dataset has been built (backend/data/eval_set).
It asserts the pipeline runs and returns well-formed output; it sets no accuracy threshold."""
import json
import unittest
from pathlib import Path

from nutrilense import ocr
from nutrilense.pipeline import analyze_image

DS = Path(__file__).resolve().parents[1] / "data" / "eval_set"


@unittest.skipUnless((DS / "ground_truth.json").is_file() and ocr.available_engines(), "no real eval set built / no OCR engine")
class RealDatasetSmoke(unittest.TestCase):
    def test_first_images(self):
        names = sorted(json.loads((DS / "ground_truth.json").read_text(encoding="utf-8")))[:10]
        for n in names:
            a = analyze_image((DS / "images" / n).read_bytes())
            self.assertIn(a["status"], ("ok", "no_label_detected"))
            self.assertIn("meta", a)


if __name__ == "__main__":
    unittest.main()
