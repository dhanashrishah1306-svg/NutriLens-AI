"""API tests. Skipped if FastAPI/httpx are not installed."""
import io
import unittest

try:
    from fastapi.testclient import TestClient
    from nutrilense.api import app
    HAVE = True
except Exception:  # pragma: no cover
    HAVE = False


@unittest.skipUnless(HAVE, "fastapi + httpx not installed")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(app)

    def test_health(self):
        r = self.c.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertIn("ocr_engines", r.json())

    def test_profiles(self):
        j = self.c.get("/api/profiles").json()
        self.assertTrue(j["conditions"] and j["allergies"])

    def test_additive(self):
        self.assertEqual(self.c.get("/api/additives/102").json()["name"], "Tartrazine")

    def test_analyze_text(self):
        r = self.c.post("/api/analyze-text", json={
            "ingredients_text": "Ingredients: Sugar, Palm Oil, Colour (INS 102).",
            "manual": {"serving_size_g": 30, "per_100g": {"added_sugar": 40, "saturated_fat": 20, "sodium": 300}},
            "profiles": ["type2_diabetes"]})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["scoring"]["primary"]["hfss"])

    def test_bad_upload(self):
        r = self.c.post("/api/analyze", files={"image": ("x.png", io.BytesIO(b"not an image"), "image/png")})
        self.assertEqual(r.status_code, 400)

    def test_wrong_type(self):
        r = self.c.post("/api/analyze", files={"image": ("x.txt", io.BytesIO(b"hello"), "text/plain")})
        self.assertEqual(r.status_code, 415)


if __name__ == "__main__":
    unittest.main()
