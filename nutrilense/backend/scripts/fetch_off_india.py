"""Download Indian products from Open Food Facts (ODbL licence; credit "Open Food Facts contributors").

Two modes:
  API  (small, polite):  python scripts/fetch_off_india.py --max-pages 20 --out ../data/off_india_raw.jsonl
  Dump (complete):       python scripts/fetch_off_india.py --from-dump openfoodfacts-products.jsonl.gz --out ../data/off_india_raw.jsonl
To turn the result into an evaluation set with photos and ground truth, run scripts/build_eval_set.py next.

NOTE: written against the public API v2 but NOT tested offline in the build sandbox. Open Food Facts asks
clients to send a descriptive User-Agent and limits search requests (~10 per minute); this script sleeps between pages.
Check https://openfoodfacts.github.io/openfoodfacts-server/api/ if a field name has changed.
"""
import argparse
import gzip
import json
import sys
import time
from pathlib import Path

import requests

UA = {"User-Agent": "NutriLense-research/1.0 (student project; contact: set-your-email@example.com)"}
FIELDS = ("code,product_name,brands,categories_tags,countries_tags,ingredients_text,ingredients_text_en,lang,"
          "nutriments,nutrition_data_per,serving_quantity,serving_size,additives_tags,"
          "nutriscore_grade,image_nutrition_url,image_ingredients_url,image_front_url")


def from_api(max_pages: int, page_size: int):
    url = "https://world.openfoodfacts.org/api/v2/search"
    for page in range(3, max_pages + 1):
        params = {"countries_tags_en": "india", "page_size": page_size, "page": page, "fields": FIELDS}
        r = requests.get(url, params=params, headers=UA, timeout=60)
        r.raise_for_status()
        products = r.json().get("products", [])
        if not products:
            return
        yield from products
        print(f"page {page}: {len(products)} products", file=sys.stderr)
        time.sleep(7)          # stay under the search rate limit


def from_dump(path: str):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            if '"en:india"' not in line:        # cheap pre-filter before parsing JSON
                continue
            try:
                p = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "en:india" in (p.get("countries_tags") or []):
                yield {k: p.get(k) for k in FIELDS.split(",")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../data/off_india_raw.jsonl")
    ap.add_argument("--max-pages", type=int, default=10)
    ap.add_argument("--page-size", type=int, default=100)
    ap.add_argument("--from-dump")
    ap.add_argument("--download-images", action="store_true")
    ap.add_argument("--image-dir", default="../data/off_images")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img_dir = Path(a.image_dir)
    n = 0
    with open(out, "a", encoding="utf-8") as f:
        for p in (from_dump(a.from_dump) if a.from_dump else from_api(a.max_pages, a.page_size)):
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
            n += 1
            if a.download_images:
                img_dir.mkdir(parents=True, exist_ok=True)
                for key in ("image_nutrition_url", "image_ingredients_url"):
                    u = p.get(key)
                    if u:
                        try:
                            data = requests.get(u, headers=UA, timeout=60).content
                            (img_dir / f"{p['code']}_{key.split('_')[1]}.jpg").write_bytes(data)
                            time.sleep(0.2)
                        except Exception as e:
                            print("image failed", p.get("code"), e, file=sys.stderr)
    print(f"Saved {n} products to {out}")


if __name__ == "__main__":
    main()
