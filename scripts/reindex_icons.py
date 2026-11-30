import json
from pathlib import Path
from PIL import Image
rows=[]
for p in sorted(Path('catalog/icons').glob('*.webp')):
    with Image.open(p) as im:
        im.load()
        rows.append({'dexNo':int(p.stem),'icon':str(p),'width':im.width,'height':im.height})
Path('catalog/icon-test.json').write_text(json.dumps({'characters':rows},ensure_ascii=False))
