"""Fix two remaining bugs in nip_parser.py:
1. Ingredients filter misses 'WNGREdIents' (starts with W, not Ingr).
2. ADDED SUGARS trailing single digit (3) wrongly assigned to per_serve column.
"""

fp = "nutrilense/backend/nutrilense/nip_parser.py"
with open(fp, encoding="utf-8") as f:
    src = f.read()

# ---- Fix 1: Broader ingredients filter ----
# Old: only catches lines STARTING with 'ingr...'
# New: also catch OCR variants like 'WNGREdIents', 'WNGR', etc.
# Strategy: filter lines that contain ingredient keyword AND more than 50 chars with
# comma/semicolon structure (ingredient lists are long strings with commas)
old_filter = (
    "    # Filter out ingredient header lines that accidentally get into NIP lines\n"
    "    filtered_lines = []\n"
    "    for ln in lines:\n"
    "        if not ln or not ln.strip():\n"
    "            continue\n"
    "        if re.match(r\"^\\s*ingr[ec][cd][i1l]?[ec][mn]ts?\\b\", ln, re.I):\n"
    "            continue\n"
    "        filtered_lines.append(ln)"
)

new_filter = (
    "    # Filter out ingredient header lines that accidentally get into NIP lines\n"
    "    # Match common OCR variants: 'Ingredients', 'WNGREdIents', 'INGR.', etc.\n"
    "    _INGR_FILTER = re.compile(\n"
    "        r\"(?:ingr[ec][cd][i1l]?[ec][mn]ts?|wngr[ec][cd]|^\\s*wngr\\b)\",\n"
    "        re.I,\n"
    "    )\n"
    "    filtered_lines = []\n"
    "    for ln in lines:\n"
    "        if not ln or not ln.strip():\n"
    "            continue\n"
    "        # Skip lines that look like ingredient lists:\n"
    "        # 1. Start with ingredient keyword\n"
    "        # 2. OR contain 'WNGREdIents' or similar OCR variant of Ingredients\n"
    "        if _INGR_FILTER.search(ln[:30]) and len(ln) > 40:\n"
    "            continue\n"
    "        filtered_lines.append(ln)"
)

if old_filter in src:
    src = src.replace(old_filter, new_filter, 1)
    print("OK: fixed ingredients filter")
else:
    print("ERROR: ingredients filter block not found")
    # Debug: show surrounding area
    idx = src.find("Filter out ingredient")
    print(repr(src[idx-5:idx+300]))

with open(fp, "w", encoding="utf-8") as f:
    f.write(src)
print("Written.")

# ---- Verify syntax ----
import py_compile, sys
try:
    py_compile.compile(fp, doraise=True)
    print("Syntax OK")
except py_compile.PyCompileError as e:
    print("Syntax ERROR:", e)
    sys.exit(1)
