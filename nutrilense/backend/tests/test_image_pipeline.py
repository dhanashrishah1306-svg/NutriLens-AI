"""Image tests on synthetic labels. Skipped automatically when no OCR engine is installed.
Synthetic labels are randomly generated: passing here proves the plumbing works, not real-world accuracy."""
import unittest

import cv2

from nutrilense import ocr, preprocess, roi
from nutrilense.pipeline import analyze_image
try:
    from synthetic_fixture import render_label
except ImportError:  # pytest package mode
    from tests.synthetic_fixture import render_label

HAVE_OCR = bool(ocr.available_engines())


class PreprocessTests(unittest.TestCase):
    def test_glare_does_not_damage_plain_label(self):
        img, _ = render_label(1)
        out, frac = preprocess.inpaint_glare(img)
        self.assertEqual(frac, 0.0)

    def test_glare_blobs_are_removed(self):
        import numpy as np
        foil = np.full((900, 1100, 3), (90, 70, 60), dtype="uint8")      # dark foil-like pack
        cv2.circle(foil, (300, 300), 25, (255, 255, 255), -1)
        cv2.circle(foil, (700, 500), 20, (255, 255, 255), -1)
        out, frac = preprocess.inpaint_glare(foil)
        self.assertGreater(frac, 0.0)
        self.assertLess(int(out[300, 300].mean()), 200)                  # highlight was filled in

    def test_preprocess_runs(self):
        img, _ = render_label(2, augment="hard")
        out, steps = preprocess.preprocess(img, flatten=True)
        self.assertGreater(out.shape[1], 1000)
        self.assertTrue(steps)


class LogoTests(unittest.TestCase):
    def test_veg_and_non_veg(self):
        for kind in ("veg", "non_veg"):
            img, _ = render_label(4, logo_kind=kind)
            self.assertEqual(roi.detect_fssai_mark(img)["detected"], kind)

    def test_no_logo(self):
        img, _ = render_label(4)
        h = img.shape[0]
        img[h - 170:h, :260] = (250, 248, 240)
        self.assertIsNone(roi.detect_fssai_mark(img)["detected"])


@unittest.skipUnless(HAVE_OCR, "no OCR engine installed")
class EndToEndTests(unittest.TestCase):
    def test_synthetic_label_roundtrip(self):
        img, truth = render_label(1)
        ok, buf = cv2.imencode(".png", img)
        a = analyze_image(buf.tobytes(), profiles=["type2_diabetes"])
        self.assertEqual(a["status"], "ok")
        got = {c["code"] for c in a["ingredients"]["additives"]}
        self.assertTrue(set(truth["ins"]) <= got, (truth["ins"], got))
        rows = a["nutrition"]["rows"]
        for k, v in truth["nutrients_per_100g"].items():
            self.assertAlmostEqual(rows[k]["per_100g"], v, delta=0.51, msg=k)
        self.assertEqual(a["logo"]["detected"], truth["veg_logo"])

    def test_blank_image_reports_no_label(self):
        import numpy as np
        blank = np.full((600, 800, 3), 255, dtype="uint8")
        ok, buf = cv2.imencode(".png", blank)
        a = analyze_image(buf.tobytes())
        self.assertEqual(a["status"], "no_label_detected")
        self.assertIn("message", a)


if __name__ == "__main__":
    unittest.main()
