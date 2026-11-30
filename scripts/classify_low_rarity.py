import json,re,unicodedata
from pathlib import Path
import requests
from bs4 import BeautifulSoup
def norm(s):
    return re.sub(r'[\s・.。]','',unicodedata.normalize('NFKC',s or ''))
def battle(s):
    return norm(s).replace('型','').replace('超','')
url='https://game8.jp/monst/55876'
r=requests.get(url,timeout=45,headers={'User-Agent':'Mozilla/5.0'})
r.raise_for_status()
soup=BeautifulSoup(r.text,'html.parser')
rows=[]
element=None
active=False
for node in soup.find_all(['h2','h3','table']):
    if node.name=='h2':
        m=re.search(r'([火水木光闇])属性の星5キャラ',node.get_text(strip=True))
        element=m.group(1) if m else None
        active=False
    elif node.name=='h3':
        active=bool(element and node.get_text(strip=True)=='ガチャキャラ')
    elif active:
        for tr in node.select('tr'):
            cells=tr.find_all('td')
            if len(cells)<2: continue
            name=cells[0].get_text(strip=True)
            m=re.search(r'〖([^/／]+)/([^/／]+)/([^〗]+)〗',cells[1].get_text(' ',strip=True))
            if name and m: rows.append(dict(name=name,element=element,shot=m[1],battleType=m[2],race=m[3]))
if len(rows)<100 or len(set(x['element'] for x in rows))!=5:
    raise RuntimeError(f'Unexpected source structure: {len(rows)} rows')
data=json.loads(Path('catalog/structured-metadata.json').read_text())
chars=data if isinstance(data,list) else data['characters']
matches=[]; unresolved=[]
for row in rows:
    candidates=[c for c in chars if norm(c['name'])==norm(row['name']) and c['element']==row['element']]
    exact=[c for c in candidates if norm(c.get('shot'))==norm(row['shot']) and battle(c.get('battleType'))==battle(row['battleType']) and norm(c.get('race'))==norm(row['race'])]
    if len(exact)==1: matches.append(dict(**row,dexNo=exact[0]['dexNo'],rarity=5))
    else: unresolved.append(dict(**row,candidates=[c['dexNo'] for c in candidates]))
out=dict(source=url,sourceCount=len(rows),matches=matches,unresolved=unresolved)
Path('catalog/low-rarity-audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(f'Source {len(rows)}, matched {len(matches)}, unresolved {len(unresolved)}')
