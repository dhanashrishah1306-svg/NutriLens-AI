from pathlib import Path
import sys
sys.path.insert(0, r'C:\Users\dhana\Downloads\NutriLense (1)\nutrilense\backend')
from nutrilense.nutrilense import preprocess, ocr

DS = Path(r'C:\Users\dhana\Downloads\NutriLense (1)\nutrilense\backend\data\eval_set')

for img_name in ['8901030831690_ingredients.jpg', '8901063014411_ingredients.jpg']:
    data = (DS / img_name).read_bytes()
    original = preprocess.decode_image(data)
    print(f'=== {img_name} shape={original.shape} ===')
