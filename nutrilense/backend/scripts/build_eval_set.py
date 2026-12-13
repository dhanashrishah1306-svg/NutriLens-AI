"""Build a REAL evaluation set (photos + ground truth) from the raw Open Food Facts India file.

    python scripts/fetch_off_india.py --max-pages 20 --out data/off_india_raw.jsonl
    python scripts/build_eval_set.py --raw data/off_india_raw.jsonl --limit 200 --out data/eval_set

Output:  <out>/images/<code>_nutrition.jpg, <code>_ingredients.jpg  and  <out>/ground_truth.json
Ground truth = contributor-entered OFF values (ingredient text, per-100 g nutrients, INS tags). It can contain
typos; spot-check a sample by hand and say so when reporting results. Images are contributor photos under the
Open Food Facts image licence (CC BY-SA): credit "Open Food Facts contributors" and do not use them as if you owned them.
URLs beginning with file:// are accepted (used by the offline self-test).
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import requests  # noqa: E402

from nutrilense.datasets import truth_records  # noqa: E402

UA = {"User-Agent": "NutriLense-research/1.0 (student project; contact: set-your-email@example.com)"}


def download(url: str, dest: Path) -> bool:
    try:
        if url.startswith("file://"):
            dest.write_bytes(Path(url[7:]).read_bytes())
        else:
            r = requests.get(url, headers=UA, timeout=60)
            r.raise_for_status()
            dest.write_bytes(r.content)
            time.sleep(0.3)
        return dest.stat().st_size > 2000
    except Exception as e:
        print("skip image:", url, e, file=sys.stderr)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/off_india_raw.jsonl")
    ap.add_argument("--out", default="data/eval_set")
    ap.add_argument("--limit", type=int, default=200, help="max products to use")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    gt, used = {}, 0
    for line in open(a.raw, encoding="utf-8"):
        if used >= a.limit:
            break
        p = json.loads(line)
        code = p.get("code")
        if not code:
            continue
        names = {}
        for key, suffix in (("image_nutrition_url", "nutrition"), ("image_ingredients_url", "ingredients")):
            url = p.get(key)
            if url and download(url, out / "images" / f"{code}_{suffix}.jpg"):
                names[suffix] = f"{code}_{suffix}.jpg"
        recs = truth_records(p, names.get("nutrition"), names.get("ingredients"))
        # remove downloaded images that ended up without usable ground truth
        for suffix, fname in names.items():
            if fname not in recs:
                (out / "images" / fname).unlink(missing_ok=True)
        if recs:
            gt.update(recs)
            used += 1
    (out / "ground_truth.json").write_text(json.dumps(gt, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(gt)} labelled images from {used} products -> {out}")


if __name__ == "__main__":
    main()
