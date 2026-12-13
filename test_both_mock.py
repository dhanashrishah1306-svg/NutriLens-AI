import sys
sys.path.insert(0, "nutrilense/backend")
from nutrilense import nip_parser

lines_084 = [
    "Nutritional information",
    "About 9 servings per pack 3 Bakarwadi (28 g)",
    'Serving Size "Per 100g _ Sorda"=',
    "Energy 544 kcal 890",
    "Total Fat 36 1590",
    "Saturated Fat 8 0 10so",
    "Monounsaturated Fatty Acid 19",
    "Polyunsaturated Fatty Acid 8 0",
    "Trans Fat 0 9 090",
    "Cholesterol 0 m9.",
    "Carbobydrates 49 9",
    "Dietary Fiber 59",
    "Total Sugar",
    "IncL of Added Suqar 99 510",
    "Protein 9 9 11x",
    "Sodium 813 mg",
    '"An ("Approximate Value) (Per= requires  Seni" 2 o00 kal Kary'
]

lines_394 = [
    "WNGREdIents: (330, CARBONATEd Water, Sugar; 331liii] PRESERVATIVE (210}, AcIdin",
    "MUTRITION TINFORMATION APPROXIMATE VALUES)",
    "SERVING 200.mLE5 SERVINGS INTHIS PacK %ORDA",
    "PER 1OOml PER SERVE",
    "eNeRGY 49 kcal 49% 1",
    "carbohvdrate 122g",
    "TOTAL Sugars 11.7g 8",
    "ADDED SUGARS  1179 46.8% 3",
    "TOTALFat PROTEIN 09 0g 0% 0"
]

print("=== 084 ===")
r1 = nip_parser.parse_nip(lines_084)
f1 = nip_parser.finalize_nutrition(r1)
print("Cols:", f1["columns"])
print("Serving:", f1["serving_size"])
for k, v in f1["rows"].items():
    print(k, "per_100g:", v.get("per_100g"), "per_serve:", v.get("per_serve"))

print("\n=== 394 ===")
r2 = nip_parser.parse_nip(lines_394)
f2 = nip_parser.finalize_nutrition(r2)
print("Cols:", f2["columns"])
print("Serving:", f2["serving_size"])
for k, v in f2["rows"].items():
    print(k, "per_100g:", v.get("per_100g"), "per_serve:", v.get("per_serve"))
