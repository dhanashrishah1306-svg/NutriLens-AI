# Research notes: read before writing the paper

## 1. The results table in the source document is a template

The Section 4 table (CER 24.6% → 5.8%, F1 54.3% → 91.7%, INS recall 28.5% → 94.2%, hallucination 38.7% → 2.1%, etc.) is
labelled "ready for insertion". Those numbers were not measured by this project and should not be published as results.
Run `evaluation/evaluate.py` on your own labelled set and report what it prints.

## 2. Measured results: none yet on real data

Earlier development runs used randomly generated test labels; those numbers are not evidence about real packs and have been removed. The
evaluation now runs on real Open Food Facts India photos (`scripts/build_eval_set.py`, then `evaluation/evaluate.py`). The build sandbox had no internet access,
so **no real-dataset results exist yet**. Run it and report what it prints.

What the development runs did show, qualitatively, and should be re-checked on real photos:

- Section detection is the weak point: when OCR garbles the word "Ingredients" the ingredient block is lost, while the baseline reads the whole page. A YOLO ROI model or fuzzier section detection would address this.
- CLAHE and the bilateral filter did not improve OCR on clean images (CLAHE clearly hurt), so both are opt-in. Glare inpainting was neutral to slightly negative on clean images and is kept for foil packs, where it is untested. Run an upscale-only / +glare / +CLAHE / +bilateral ablation on your real photos before keeping or dropping each step.
- The FSSAI mark detector is a colour/shape heuristic that worked on clean rendered marks; real printed marks are untested. OFF has no mark labels, so you must annotate them.

## 3. Implementation status against the methodology

| Item | Status |
| --- | --- |
| CLAHE, glare inpainting, homography | CLAHE (opt-in), glare inpainting, perspective flatten (opt-in) done |
| TPS cylindrical de-warping | not implemented |
| YOLOv8-nano 4-class ROI | training script and hook; no weights, no dataset |
| PaddleOCR v4 fine-tuned on Indian packs | PaddleOCR integrated, **not fine-tuned**, untested in the build sandbox |
| LayoutLMv3 table parser, NER for ingredients | replaced by rule-based parser and regex; no learned models |
| Hindi / bilingual text | not read |
| INS decoder, class ranges | done; curated 123-entry list, not the full FSSAI schedule |
| 35+ sugar synonyms, palm / hydrogenated / interesterified fats | done (50 sugar terms, 4 fat groups) |
| RDA %, HFSS, INR | done per Formulas 1-3; weights are placeholders |
| Veg logo cross-check | done on top of an experimental colour/shape detector; Blue +F and Jaivik Bharat not detected |
| BGE-M3 / ColPali retrieval | TF-IDF default, optional BGE-M3; no ColPali |
| Qwen2-VL list-wise re-ranker | not included; deterministic INR re-rank instead, with a plug-in interface |
| Hallucination metric | rule-generated text is templated, so the metric matters only for the zero-shot LLM baseline; audit sheet provided |

## 4. Corrections to statements in the source document

- **INS 319 is TBHQ** (tert-butylhydroquinone, an antioxidant), not palm oil. The example dashboard sentence in Stage 6 ("Contains Palm Oil (INS 319)") is wrong; palm oil has no INS number.
- **The FSSAI non-vegetarian mark** is a brown filled circle inside a brown square outline, not a triangle. The detector looks for circle-in-square for both marks.
- **HFSS rule**: "above 10% of the daily limit per serve" is the document's definition. The official FSSAI front-of-pack labelling proposal and its Indian Nutrition Rating are different and have been in draft/consultation; check current status before calling this "FSSAI-compliant". The code calls it "FSSAI-style" and "heuristic".
- **IFCT 2017**: I believe it covers 542 foods (the document says 528). Check the publication.
- **Statistics quoted from papers** (e.g. 63% MAE reduction, 30-45% OCR degradation) were not re-verified here. Check each against the source before citing.
- ICMR-NIN 2020 reference values (50 g added sugar, 22 g saturated fat, 2,000 mg sodium) come from the document; I could not verify them offline. They are in one place, `config.py`.

## 5. Suggested ablations for the paper

1. Upscale only vs + glare inpainting vs + CLAHE vs + bilateral (OCR CER, nutrient F1) on the real Open Food Facts set.
2. Full-frame OCR + text segmentation vs YOLO ROI crops.
3. Rule-based table parser vs a learned table model, if you add one.
4. Static swaps vs index-backed retrieval; TF-IDF vs BGE-M3.
5. Zero-shot LLM with vs without grounding (needs the LLM runner and manual audit).
