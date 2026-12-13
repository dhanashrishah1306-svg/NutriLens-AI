
import json
import requests
import time
from pathlib import Path

INPUT = Path("data/off_india_raw.jsonl")
OUTPUT = Path("data/off_india_enriched.jsonl")

session = requests.Session()
session.headers.update({
    "User-Agent": "NutriLenseResearch/1.0 (academic project)"
})

total = 0
nutrition_found = 0
ingredients_found = 0
failed = 0


def fetch_product(code):
    url = f"https://world.openfoodfacts.org/api/v2/product/{code}.json"

    for attempt in range(5):
        try:
            response = session.get(
                url,
                params={"fields": "code,selected_images"},
                timeout=30
            )

            if response.status_code == 404:
                print(f"Product not found: {code}")
                return {}

            if response.status_code == 429:
                wait = 60 * (attempt + 1)
                print(f"Rate limited. Waiting {wait} seconds...")
                time.sleep(wait)
                continue

            response.raise_for_status()
            return response.json().get("product", {})

        except requests.RequestException as e:
            print(f"Attempt {attempt + 1} failed for {code}: {e}")
            time.sleep(15 * (attempt + 1))

    return None


def get_image_url(selected, image_type):
    image = selected.get(image_type, {})
    display = image.get("display", {})
    small = image.get("small", {})

    return (
        display.get("en")
        or small.get("en")
        or display.get("xx")
        or small.get("xx")
    )


with open(INPUT, encoding="utf-8") as src, \
     open(OUTPUT, "w", encoding="utf-8") as dst:

    for line in src:
        p = json.loads(line)
        code = p.get("code")

        if code:
            product = fetch_product(code)

            if product is not None:
                selected = product.get("selected_images", {})

                p["image_nutrition_url"] = (
                    get_image_url(selected, "nutrition")
                    or p.get("image_nutrition_url")
                )

                p["image_ingredients_url"] = (
                    get_image_url(selected, "ingredients")
                    or p.get("image_ingredients_url")
                )
            else:
                failed += 1

            time.sleep(10)

        nutrition_found += bool(p.get("image_nutrition_url"))
        ingredients_found += bool(p.get("image_ingredients_url"))

        dst.write(json.dumps(p, ensure_ascii=False) + "\n")
        total += 1

        if total % 10 == 0:
            print(f"Processed {total}/199 products")


print("\nEnrichment completed!")
print("Total products:", total)
print("Nutrition images:", nutrition_found)
print("Ingredient images:", ingredients_found)
print("Failed requests:", failed)
print("Output:", OUTPUT)
