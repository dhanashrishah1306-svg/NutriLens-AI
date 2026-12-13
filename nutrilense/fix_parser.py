"""Fix _clean_line() OCR substitution bugs in nip_parser.py and improve _find_serving()."""
import re

fp = "backend/nutrilense/nip_parser.py"
with open(fp, encoding="utf-8") as f:
    src = f.read()

# ---- Show the actual lines around the bug ----
lines = src.split("\n")
for i, l in enumerate(lines[47:70], start=48):
    print(f"{i}: {repr(l)}")
print("---")

# ---- Replacement 1: fix _clean_line() OCR substitutions ----
# The three buggy lines (58-60 in file, 10-12 in snippet starting line 48)
old_clean = (
    "    # Fix common OCR misreads where 'g' was read as '9':\n"
    "    # e.g., '09' -> '0g'\n"
    "    line = re.sub(r\"(?<=\\s)09(?=\\s|$)\", \"0g\", line)\n"
    "    # e.g., '9 9' or '0 9' -> '9g', '0g'\n"
    "    line = re.sub(r\"(\\d)\\s+([9g])(?=\\s|\\b|$)\", r\"\\1g\", line)\n"
    "    # e.g., single '9' after a single digit when it represents 'g', like '99' for '9g'\n"
    "    line = re.sub(r\"\\b(\\d)9(?=\\s|$)\", r\"\\1g\", line)"
)

new_clean = (
    "    # Fix common OCR misreads where 'g' was read as '9':\n"
    "    # Case 1: standalone '0 9' or '09' at word boundary -> '0g' (zero-gram)\n"
    "    line = re.sub(r\"(?<!\\d)0\\s*9(?=\\s|$)\", \"0g\", line)\n"
    "    # Case 2: digit SPACE 9 where 9 is isolated (unit misread) -> e.g. '36 9' -> '36g'\n"
    "    # Only when the 9 is surrounded by whitespace/end, not part of a longer number\n"
    "    line = re.sub(r\"(\\d)\\s+9(?=\\s|$)\", r\"\\1g\", line)\n"
    "    # Case 3: 3-4 digit numbers ending in 9 where 9 is OCR misread of 'g':\n"
    "    # '1179' -> '117g', '5679' -> '567g'. Avoids '49' (valid 2-digit number).\n"
    "    line = re.sub(r\"\\b(\\d{3,4})9\\b(?!\\s*%)\", r\"\\1g\", line)"
)

if old_clean in src:
    src = src.replace(old_clean, new_clean, 1)
    print("OK: replaced _clean_line() OCR substitutions")
else:
    print("ERROR: could not find old _clean_line() block!")
    print("Searching for partial match...")
    # Try to find each line
    for line in old_clean.split("\n"):
        if line and line not in src:
            print(f"  MISSING: {repr(line)}")
        elif line:
            print(f"  FOUND: {repr(line[:60])}")

# ---- Replacement 2: fix _find_serving() to handle '200.mLE5' format ----
old_serving = (
    "def _find_serving(lines: list[str]) -> dict | None:\n"
    "    for ln in lines:\n"
    "        m = _SERVING.search(ln) or _SERVING_HDR.search(ln) or _SERVING_BARE.search(ln)\n"
    "        if m:\n"
    "            return {\"value\": float(m.group(1)), \"unit\": m.group(2).lower()}\n"
    "        m_pack = _SERVING_PACK.search(ln)\n"
    "        if m_pack:\n"
    "            return {\"value\": float(m_pack.group(2)), \"unit\": m_pack.group(3).lower()}\n"
    "    return None"
)

new_serving = (
    "# More tolerant pattern: handles '200.mLE5' -> '200 ml' (letters/digits after unit)\n"
    "_SERVING_TOLERANT = re.compile(\n"
    "    r\"(?:serv(?:e|ing)?|portion)\\s*\\S*\\s+(\\d+(?:\\.\\d+)?)\\s*\\.?\\s*(g|ml)(?=[A-Z0-9\\s]|$)\",\n"
    "    re.I,\n"
    ")\n"
    "\n"
    "\n"
    "def _find_serving(lines: list[str]) -> dict | None:\n"
    "    for ln in lines:\n"
    "        m = _SERVING.search(ln) or _SERVING_HDR.search(ln) or _SERVING_BARE.search(ln)\n"
    "        if m:\n"
    "            return {\"value\": float(m.group(1)), \"unit\": m.group(2).lower()}\n"
    "        m_pack = _SERVING_PACK.search(ln)\n"
    "        if m_pack:\n"
    "            return {\"value\": float(m_pack.group(2)), \"unit\": m_pack.group(3).lower()}\n"
    "        m_tol = _SERVING_TOLERANT.search(ln)\n"
    "        if m_tol:\n"
    "            return {\"value\": float(m_tol.group(1)), \"unit\": m_tol.group(2).lower()}\n"
    "    return None"
)

if old_serving in src:
    src = src.replace(old_serving, new_serving, 1)
    print("OK: replaced _find_serving() with tolerant pattern")
else:
    print("ERROR: could not find old _find_serving() block!")
    for line in old_serving.split("\n"):
        if line and line not in src:
            print(f"  MISSING: {repr(line)}")

with open(fp, "w", encoding="utf-8") as f:
    f.write(src)
print("Written.")
