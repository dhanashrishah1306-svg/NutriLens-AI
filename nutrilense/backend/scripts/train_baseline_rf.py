"""Train the FoodX-style baseline: Random Forest (100 trees, Gini) on TF-IDF of ingredient text.

LABELS ARE A PROXY: Nutri-Score grade from Open Food Facts (a-b -> safe, c -> moderate, d-e -> harmful).
The FoodX paper's own labels are not public. Report this honestly in any paper.
"""
import argparse
import json
import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nutrilense.baseline import train_rf  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index", default="../data/off_india_index.jsonl")
ap.add_argument("--out", default="../data/baseline_rf.pkl")
a = ap.parse_args()
X, y = [], []
for line in open(a.index, encoding="utf-8"):
    r = json.loads(line)
    g = (r.get("nutriscore") or "").lower()
    if r.get("ingredients_text") and g in "abcde" and g:
        X.append(r["ingredients_text"])
        y.append("safe" if g in "ab" else "moderate" if g == "c" else "harmful")
print(f"{len(X)} labelled products")
if len(X) < 50:
    sys.exit("Need at least ~50 labelled products; fetch more data first.")
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.metrics import classification_report  # noqa: E402
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
model = train_rf(Xtr, ytr)
print(classification_report(yte, model.predict(Xte)))
pickle.dump(model, open(a.out, "wb"))
print("saved", a.out)
