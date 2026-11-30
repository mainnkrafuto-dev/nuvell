import json,re,unicodedata
from pathlib import Path
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
import requests
from bs4 import BeautifulSoup
url='https://xn--eckwa2aa3a9c8j8bve9d.gamewith.jp/article/show/56720'
s=requests.Session()
s.headers['User-Agent']='nuvell-catalog/1.0'
base='https://'+urlsplit(url).netloc
r=s.get(base+'/robots.txt',timeout=30)
rp=RobotFileParser()
if r.status_code==404: rp.parse([])
else:
    r.raise_for_status()
    rp.parse(r.text.splitlines())
if not rp.can_fetch(s.headers['User-Agent'],url): raise RuntimeError('robots disallows source')
r=s.get(url,timeout=30);r.raise_for_status()
doc=BeautifulSoup(r.text,'html.parser')
def norm(x): return re.sub(r'[\s・]','',unicodedata.normalize('NFKC',x)).casefold()
names=set()
diagnostic=[]
for im in doc.select('img[alt]'):
    for parent in list(im.parents)[:4]:
        if parent.select_one('input[type=checkbox]'):
            if im['alt'].strip():
                heads=[]
                for ancestor in list(im.parents)[:9]:
                    h=ancestor.find_previous(['h2','h3','h4','h5'])
                    heads.append({'tag':ancestor.name,'class':ancestor.get('class',[]),'heading':h.get_text(' ',strip=True) if h else ''})
                diagnostic.append({'name':im['alt'],'headings':heads})
            break
Path('catalog/gacha-structure.json').write_text(json.dumps(diagnostic,ensure_ascii=False))

for im in doc.select('img[alt]'):
    for parent in list(im.parents)[:4]:
        if parent.select_one('input[type=checkbox]'):
            if im['alt'].strip(): names.add(norm(im['alt']))
            break
if len(names)<500: raise RuntimeError(f'Checker extraction incomplete: {len(names)}')
data=json.loads(Path('catalog/rebuilt-listing.json').read_text())['characters']
rows=[]
for c in data:
    n=norm(c['name'])
    if n in names:
        rows.append({'dexNo':c['dexNo'],'name':c['name'],'classification_candidate':'gacha','match':'exact_name'})
report={'source':url,'checker_names':len(names),'matched':len(rows),'unresolved':len(data)-len(rows),'characters':rows}
Path('catalog/gacha-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print({k:v for k,v in report.items() if k!='characters'},flush=True)
