import json,time,io,subprocess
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
items=sorted(data,key=lambda c:('火水木光闇'.index(c['element']),-c['dexNo']))
out=Path('catalog/icons')
out.mkdir(exist_ok=True)
report_path=Path('catalog/icon-test.json')
report=json.loads(report_path.read_text())['characters'] if report_path.exists() else []
done={c['dexNo'] for c in report if Path(c['icon']).is_file()}
items=[c for c in items if c['dexNo'] not in done][:400]
for i,c in enumerate(items,1):
    u=c['image_source']
    if not rp.can_fetch(s.headers['User-Agent'],u): raise RuntimeError('robots disallows image')
    time.sleep(5)
    r=s.get(u,timeout=30)
    print(c['dexNo'],r.status_code,r.headers.get('Content-Type'),len(r.content),flush=True)
    r.raise_for_status()
    im=Image.open(io.BytesIO(r.content))
    im.load()
    path=out/f"{c['dexNo']}.webp"
    if im.format=='WEBP': path.write_bytes(r.content)
    else: im.save(path,'WEBP',lossless=True)
    report.append({'dexNo':c['dexNo'],'icon':str(path),'width':im.width,'height':im.height})
    Path('catalog/icon-test.json').write_text(json.dumps({'characters':report},ensure_ascii=False))
    if i % 100 == 0:
        subprocess.run(['bash','scripts/publish_icons.sh'],check=True)
