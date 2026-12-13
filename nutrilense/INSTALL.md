# NutriLense installation guide

Tested on Linux with Python 3.12 (backend logic and Tesseract OCR path, 42 tests). The FastAPI layer, the React
frontend and the PowerShell scripts could not be run in the build sandbox (no internet access), so expect to fix a
small typo or version issue on first run, and tell me if you hit one.

## 1. Requirements

| Tool | Version | Needed for |
| --- | --- | --- |
| Python | 3.10 - 3.12 (64-bit) | backend |
| Node.js | 18 or newer | frontend |
| Tesseract OCR | 5.x | image OCR (lightweight engine) |
| PaddleOCR (optional) | via pip | better OCR on dense tables, larger download |

CPU only. No GPU is required.

## 2. Windows 11 (PowerShell)

1. Install Python from python.org and tick **Add python.exe to PATH**.
2. Install Node.js LTS from nodejs.org.
3. Install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki. Add `C:\Program Files\Tesseract-OCR` to PATH, then open a **new** PowerShell and check `tesseract --version`.
4. If scripts are blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
5. From the project folder:

```powershell
.\scripts\setup.ps1                 # add -WithPaddle for PaddleOCR
.\scripts\run_tests.ps1             # optional: should end with OK
.\scripts\run_backend.ps1           # terminal 1
.\scripts\run_frontend.ps1          # terminal 2
```

Open http://localhost:5173. API docs: http://127.0.0.1:8000/docs.

If Tesseract is installed but not on PATH, set it in the same terminal before starting the backend:

```powershell
$env:PATH += ";C:\Program Files\Tesseract-OCR"
```

## 3. macOS / Linux

```bash
sudo apt install tesseract-ocr        # macOS: brew install tesseract
bash scripts/setup.sh                 # add --paddle for PaddleOCR
bash scripts/run_tests.sh
bash scripts/run_backend.sh           # terminal 1
bash scripts/run_frontend.sh          # terminal 2
```

## 4. Manual install (any OS)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
uvicorn nutrilense.api:app --reload --port 8000

cd ../frontend
npm install
npm run dev
```

## 5. Single-process mode (no second terminal)

```bash
cd frontend && npm install && npm run build
cd ../backend && uvicorn nutrilense.api:app --port 8000
```

The API serves `frontend/dist` at http://127.0.0.1:8000.

## 6. Get the real datasets (needs internet)

```bash
cd backend
python scripts/fetch_off_india.py --max-pages 20 --out data/off_india_raw.jsonl
python scripts/build_off_index.py --raw data/off_india_raw.jsonl --out data/off_india_index.jsonl
python scripts/build_eval_set.py  --raw data/off_india_raw.jsonl --limit 200 --out data/eval_set
```

Use the photos in `backend/data/eval_set/images` to try the app, and `python ../evaluation/evaluate.py --dataset data/eval_set` to measure it. Details and licences: `docs/DATASET_GUIDE.md`.

## 7. Optional upgrades

| Goal | Steps |
| --- | --- |
| Better OCR | `pip install -r requirements-ocr.txt`. Engine order is PaddleOCR, EasyOCR, Tesseract. Force one with `NUTRILENSE_OCR=tesseract` (or `paddle`, `easyocr`). First PaddleOCR run downloads models. |
| Real healthier-swap suggestions | Build the Open Food Facts index (see `docs/DATASET_GUIDE.md`), then restart the backend. `/api/health` shows `off_index_found: true`. |
| YOLO ROI detector | `pip install -r requirements-extra.txt`, label images, run `python scripts/train_roi.py`. Weights land in `backend/data/weights/` and are used automatically. |
| BGE-M3 retrieval | Install `requirements-extra.txt`, set `NUTRILENSE_EMBEDDINGS=bge-m3`. |
| Contrast boost for every photo | `NUTRILENSE_CLAHE=on` (or tick the box in the app per photo). |

## 8. Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `NUTRILENSE_OCR` | `auto` | `auto`, `paddle`, `easyocr`, `tesseract` |
| `NUTRILENSE_CLAHE` | `off` | `off`, `on`, `auto` |
| `NUTRILENSE_FLATTEN` | `0` | `1` to flatten perspective by default |
| `NUTRILENSE_ROI_WEIGHTS` | `backend/data/weights/nutrilense_roi.pt` | YOLO weights path |
| `NUTRILENSE_OFF_INDEX` | `backend/data/off_india_index.jsonl` | recommendation index |
| `NUTRILENSE_MAX_UPLOAD_MB` | `12` | upload limit |

## 9. Troubleshooting

| Symptom | Fix |
| --- | --- |
| Header says "No OCR engine installed" | Install Tesseract and restart the backend in a new terminal (PATH refresh), or install PaddleOCR. |
| "Cannot reach the NutriLense backend" | Start the backend first; the frontend proxies `/api` to port 8000. |
| `pip install` fails on `opencv` or `numpy` | Use Python 3.10-3.12 64-bit; upgrade pip. |
| PaddleOCR import or version errors | Try `pip install "paddlepaddle<3" "paddleocr<3"`, or switch to `NUTRILENSE_OCR=easyocr`. |
| Port 8000 or 5173 busy | Change the port (`--port 8001`) and update `target` in `frontend/vite.config.ts`. |
| Garbled numbers | Retake the photo: flat, sharp, no glare, ingredient list and table both in frame. Try "Straighten the label" or "Boost contrast". |
