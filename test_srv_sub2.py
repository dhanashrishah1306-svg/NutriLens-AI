import sys
sys.path.insert(0, 'nutrilense/backend')
from nutrilense import nip_parser

raw_lines = [
    "Nutritional information",
    "About 9 servings per pack 3 Bakarwadi (28 g)",
    'Serving Size "Per 100g _ Sorda"=',
    "Energy 544 kcal 890",
]

for idx, ln in enumerate(raw_lines):
    low = ln.lower()
    m_srv = nip_parser._HEADER_SERVE.search(low)
    m100 = nip_parser._HEADER_100.search(low)
    print(f"Line {idx}: {ln}")
    print(f"  m100: {m100}, m_srv: {m_srv}")
