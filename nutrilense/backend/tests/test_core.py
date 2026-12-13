"""Core logic tests. Run:  python -m unittest discover -s tests -v   (pytest also works)."""
import unittest

from nutrilense.ingredients import (analyse_ingredients, extract_ins_codes, resolve_ins, split_ingredients)
from nutrilense.nip_parser import finalize_nutrition, parse_nip
from nutrilense.pipeline import analyze_text
from nutrilense.profiles import evaluate_profile
from nutrilense.roi import segment_lines
from nutrilense.scoring import rda_pct, score_nutrition

ING = ("Ingredients: Refined Wheat Flour (Maida) (45%), Sugar, Edible Vegetable Oil (Palmolein), Invert Syrup, "
       "Milk Solids, Emulsifiers (322, 471), Raising Agents (INS 500(ii), 503(i)), Colour (INS 150d), "
       "Flavour Enhancer (E621). Contains permitted natural colour. May contain traces of peanut and soy.")

NIP = ["NUTRITION INFORMATION", "Serving size: 30 g", "Approx. values Per 100 g Per serve (30 g) % RDA",
       "Energy (kcal) 520 156 7.8%", "Protein (g) 6.5 1.9", "Carbohydrate (g) 62.1 18.6",
       "Total Sugars (g) 25.0 7.5", "Added Sugars (g) 22.0 6.6 13.2%", "Total Fat (g) 26.0 7.8",
       "Saturated Fat (g) 12.4 3.7", "Sodium (mg) 400 120"]


class IngredientTests(unittest.TestCase):
    def test_split_stops_at_sentence_tail(self):
        items = split_ingredients(ING)
        self.assertEqual(items[0], "Refined Wheat Flour (Maida) (45%)")
        self.assertEqual(items[-1], "Flavour Enhancer (E621)")

    def test_ins_extraction_forms(self):
        codes = extract_ins_codes(ING)
        for c in ("322", "471", "500(ii)", "503(i)", "150d", "621"):
            self.assertIn(c, codes)

    def test_ins_ocr_digit_repair(self):
        self.assertIn("102", extract_ins_codes("Colour (INS 1O2)"))

    def test_known_and_unknown_ins(self):
        self.assertEqual(resolve_ins("102")["name"], "Tartrazine")
        self.assertEqual(resolve_ins("319")["name"].split()[0], "TBHQ")   # not palm oil
        unk = resolve_ins("999")
        self.assertFalse(unk["known"])

    def test_hidden_sugars_and_fats(self):
        a = analyse_ingredients(ING)
        self.assertIn("invert syrup", a["sugars"]["distinct_terms"])
        self.assertTrue(a["sugars"]["in_first_three"])
        self.assertEqual(a["fats"][0]["group"], "palm_based")

    def test_may_contain_split(self):
        al = analyse_ingredients(ING)["allergens"]
        self.assertIn("milk", al["contains"])
        self.assertIn("peanut", al["may_contain"])
        self.assertNotIn("peanut", al["contains"])

    def test_maltodextrin_not_matched_as_malt(self):
        a = analyse_ingredients("Ingredients: Maltodextrin, Salt")
        self.assertNotIn("gluten", a["allergens"]["contains"])
        self.assertIn("maltodextrin", a["sugars"]["distinct_terms"])


class NipTests(unittest.TestCase):
    def test_columns_and_values(self):
        p = parse_nip(NIP)
        r = p["rows"]
        self.assertEqual(r["energy"]["per_100g"], 520.0)
        self.assertEqual(r["added_sugar"]["per_serve"], 6.6)
        self.assertEqual(r["added_sugar"]["rda_pct"], 13.2)
        self.assertEqual(r["saturated_fat"]["per_100g"], 12.4)
        self.assertEqual(p["serving_size"], {"value": 30.0, "unit": "g"})

    def test_kj_conversion_and_derivation(self):
        f = finalize_nutrition(parse_nip(["Energy 2100 kJ / 502 kcal", "Salt 1.2 g", "Serving size 25 g"]))
        self.assertEqual(f["rows"]["energy"]["per_100g"], 502.0)
        self.assertEqual(f["rows"]["sodium"]["per_100g"], 480.0)
        self.assertTrue(any("derived" in d or "computed" in d for d in f["derived"]))

    def test_ocr_zero_fix(self):
        self.assertEqual(parse_nip(["Sodium (mg) 4O0 120"])["rows"]["sodium"]["per_100g"], 400.0)

    def test_missing_stays_none(self):
        r = parse_nip(["Protein (g) 6.5"])["rows"]["protein"]
        self.assertIsNone(r["per_serve"])

    def test_sanity_warning(self):
        w = parse_nip(["Total Fat 10 g", "Saturated Fat 20 g"])["warnings"]
        self.assertTrue(any("Saturated fat exceeds" in x for x in w))


class ScoringTests(unittest.TestCase):
    def test_formula1(self):
        self.assertAlmostEqual(rda_pct(6.6, 50), 13.2)

    def test_hfss_and_lights(self):
        s = score_nutrition(finalize_nutrition(parse_nip(NIP)))
        prim = s["primary"]
        self.assertEqual(s["primary_basis"], "per_serve")
        self.assertTrue(prim["hfss"])
        lights = {r["key"]: r["light"] for r in prim["rows"]}
        self.assertEqual(lights["added_sugar"], "amber")
        self.assertEqual(lights["sodium"], "green")
        self.assertGreaterEqual(prim["inr"]["score"], 1.0)
        self.assertLessEqual(prim["inr"]["score"], 5.0)

    def test_clean_product_scores_high(self):
        n = finalize_nutrition(parse_nip(["Per 100 g Per serve (30 g)", "Added Sugars 0 0", "Saturated Fat 0.5 0.15",
                                          "Sodium 10 3", "Protein 20 6", "Dietary Fibre 12 3.6"]))
        s = score_nutrition(n)["primary"]
        self.assertFalse(s["hfss"])
        self.assertEqual(s["inr"]["score"], 5.0)

    def test_total_sugar_proxy_is_noted(self):
        n = finalize_nutrition(parse_nip(["Per 100 g Per serve (30 g)", "Total Sugars 20 6", "Saturated Fat 1 0.3", "Sodium 100 30"]))
        s = score_nutrition(n)["primary"]
        self.assertTrue(any("Added sugar is not declared" in x for x in s["notes"]))

    def test_no_data_gives_none(self):
        self.assertIsNone(score_nutrition(finalize_nutrition(parse_nip(["Protein 5 1.5"])))["primary"])


class SegmentationTests(unittest.TestCase):
    def test_segments(self):
        lines = ["BRAND", "Ingredients: Rice, Salt, Sugar.", "Manufactured by X", "NUTRITION INFORMATION",
                 "Energy 400 120", "Protein 5 1.5", "FSSAI Lic 123"]
        seg = segment_lines(lines)
        self.assertIn("Rice", seg["ingredients_text"])
        self.assertNotIn("Manufactured", seg["ingredients_text"])
        self.assertEqual(seg["nip_lines"][0], "NUTRITION INFORMATION")
        self.assertEqual(len(seg["nip_lines"]), 3)


class ProfileAndPipelineTests(unittest.TestCase):
    def setUp(self):
        self.a = analyze_text(ingredients_text=ING, nutrition_text="\n".join(NIP),
                              profiles=["type2_diabetes", "celiac", "vegan", "lactose_intolerance", "allergy:peanut", "allergy:fish"])
        self.v = {p["id"]: p for p in self.a["profiles"]}

    def test_verdicts(self):
        self.assertEqual(self.v["celiac"]["verdict"], "avoid")
        self.assertEqual(self.v["lactose_intolerance"]["verdict"], "avoid")
        self.assertEqual(self.v["vegan"]["verdict"], "avoid")
        self.assertEqual(self.v["allergy:peanut"]["verdict"], "avoid")
        self.assertIn(self.v["type2_diabetes"]["verdict"], ("caution", "avoid"))

    def test_no_flags_never_claims_safety(self):
        fish = self.v["allergy:fish"]
        self.assertEqual(fish["verdict"], "no_flags")
        text = " ".join(fish["reasons"]).lower()
        self.assertNotIn("safe for", text)
        self.assertIn("not an allergy-safety guarantee", text)

    def test_empty_input_is_reported(self):
        a = analyze_text(ingredients_text="", nutrition_text="")
        self.assertEqual(a["status"], "no_label_detected")

    def test_result_shape(self):
        for k in ("ingredients", "nutrition", "scoring", "profiles", "alternatives", "summary", "disclaimer", "meta"):
            self.assertIn(k, self.a)
        self.assertTrue(self.a["alternatives"]["static"] is not None)

    def test_manual_input(self):
        a = analyze_text(ingredients_text="Sugar, Palm Oil", manual={"serving_size_g": 20, "per_100g": {"added_sugar": 40, "saturated_fat": 20, "sodium": 500}})
        self.assertTrue(a["scoring"]["primary"]["hfss"])
        self.assertEqual(a["scoring"]["primary_basis"], "per_serve")


class RecommendTests(unittest.TestCase):
    """Uses an invented in-memory fixture index. These are test fixtures, not real products."""
    def setUp(self):
        import json, tempfile, pathlib
        rows = [
            {"name": "Fixture Cream Biscuit", "brand": "TestCo", "code": "1", "categories": ["biscuits"], "categories_inferred": ["biscuits"],
             "ingredients_text": "Refined wheat flour, sugar, palm oil, milk solids",
             "per_100g": {"added_sugar": 30, "saturated_fat": 14, "sodium_mg": 400, "protein": 5, "fibre": 1}},
            {"name": "Fixture Ragi Biscuit", "brand": "TestCo", "code": "2", "categories": ["biscuits"], "categories_inferred": ["biscuits"],
             "ingredients_text": "Ragi flour, jaggery, sunflower oil",
             "per_100g": {"added_sugar": 8, "saturated_fat": 2, "sodium_mg": 150, "protein": 8, "fibre": 9}},
            {"name": "Fixture Wheat Biscuit", "brand": "TestCo", "code": "3", "categories": ["biscuits"], "categories_inferred": ["biscuits"],
             "ingredients_text": "Whole wheat flour, oil, salt",
             "per_100g": {"added_sugar": 6, "saturated_fat": 3, "sodium_mg": 300, "protein": 9, "fibre": 7}},
        ]
        self.path = pathlib.Path(tempfile.mkdtemp()) / "idx.jsonl"
        self.path.write_text("\n".join(json.dumps(r) for r in rows))

    def test_filters_and_ranks(self):
        from nutrilense.recommend import OffIndex, recommend
        a = analyze_text(ingredients_text="Refined wheat flour, sugar, palm oil, milk solids, cream biscuit",
                         manual={"per_100g": {"added_sugar": 30, "saturated_fat": 14, "sodium": 400, "protein": 5, "fibre": 1}},
                         product_name="Cream biscuit", category="biscuits")
        celiac = recommend(a, ["celiac"], "biscuits", index=OffIndex(self.path))
        names = [p["name"] for p in celiac["products"]]
        self.assertNotIn("Fixture Wheat Biscuit", names)            # gluten filtered out for celiac profile
        self.assertEqual(names[0], "Fixture Ragi Biscuit")           # healthier and gluten-free
        self.assertNotIn("Fixture Cream Biscuit", names)             # not better than the scanned product

    def test_static_fallback(self):
        from nutrilense.recommend import static_swaps
        self.assertTrue(static_swaps("snacks"))
        self.assertEqual(static_swaps("unknown"), [])


if __name__ == "__main__":
    unittest.main()


class DatasetHelperTests(unittest.TestCase):
    def test_ins_tags(self):
        from nutrilense.datasets import ins_from_tag
        self.assertEqual(ins_from_tag("en:e102"), "102")
        self.assertEqual(ins_from_tag("en:e150d"), "150d")
        self.assertEqual(ins_from_tag("en:e500ii"), "500(ii)")
        self.assertIsNone(ins_from_tag("en:palm-oil"))

    def test_truth_records_units_and_gaps(self):
        from nutrilense.datasets import truth_records
        p = {"code": "1", "nutrition_data_per": "100g", "serving_quantity": "30", "lang": "en",
             "ingredients_text": "Sugar, Colour (INS 102)", "additives_tags": ["en:e102"],
             "nutriments": {"energy-kcal_100g": 500, "proteins_100g": 6, "fat_100g": 20, "sodium_100g": 0.4, "sugars_100g": 30}}
        r = truth_records(p, "1_nutrition.jpg", "1_ingredients.jpg")
        n = r["1_nutrition.jpg"]
        self.assertEqual(n["nutrients_per_100g"]["sodium"], 400.0)       # g -> mg
        self.assertNotIn("saturated_fat", n["nutrients_per_100g"])        # missing stays missing
        self.assertEqual(n["serving_size_g"], 30.0)
        self.assertEqual(r["1_ingredients.jpg"]["ins"], ["102"])

    def test_per_serving_only_products_are_skipped(self):
        from nutrilense.datasets import truth_records
        p = {"code": "2", "nutrition_data_per": "serving", "nutriments": {"energy-kcal_100g": 1, "proteins_100g": 1, "fat_100g": 1}}
        self.assertEqual(truth_records(p, "2_nutrition.jpg", None), {})
