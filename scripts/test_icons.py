import json,time,io
from pathlib import Path
from urllib.robotparser import RobotFileParser
import requests
from PIL import Image
base='https://game.technophere.com'
s=requests.Session()
s.headers['User-Agent']='nuvell-catalog/1.0'
r=s.get(base+'/robots.txt',timeout=30)
rp=RobotFileParser()
if r.status_code==404: rp.parse([])
else:
    r.raise_for_status()
    rp.parse(r.text.splitlines())
data=json.loads(Path('catalog/rebuilt-listing.json').read_text())['characters']
items=sorted((c for c in data if c['element']=='火'),key=lambda c:-c['dexNo'])[:10]
out=Path('catalog/icons')
out.mkdir(exist_ok=True)
report=[]
for c in items:
    u=c['image_source']
    if not rp.can_fetch(s.headers['User-Agent'],u): raise RuntimeError('robots disallows image')
    time.sleep(10)
    r=s.get(u,timeout=30)
    print(c['dexNo'],r.status_code,r.headers.get('Content-Type'),len(r.content),flush=True)
    r.raise_for_status()
    im=Image.open(io.BytesIO(r.content))
    im.load()
    path=out/f"{c['dexNo']}.webp"
    im.save(path,'WEBP',lossless=True)
    report.append({'dexNo':c['dexNo'],'icon':str(path),'width':im.width,'height':im.height})
    Path('catalog/icon-test.json').write_text(json.dumps({'characters':report},ensure_ascii=False))
