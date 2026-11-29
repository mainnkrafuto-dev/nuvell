import json,re,time,sys
from pathlib import Path
from urllib.parse import urljoin,urldefrag
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
BASE='https://game.technophere.com'
LIST=BASE+'/monst/characters/'
s=requests.Session()
agent='nuvell-catalog/1.0'
s.headers['User-Agent']=agent
rp=RobotFileParser(BASE+'/robots.txt')
robots=s.get(BASE+'/robots.txt',timeout=30)
if robots.status_code == 404:
    rp.parse([])
else:
    robots.raise_for_status()
    rp.parse(robots.text.splitlines())
def get(url):
    if not rp.can_fetch(agent,url): raise RuntimeError('robots disallows '+url)
    time.sleep(10)
    r=s.get(url,timeout=30)
    if r.status_code==429:
        print('Rate limited; Retry-After:',r.headers.get('Retry-After','unspecified'),flush=True)
        raise SystemExit(75)
    r.raise_for_status();return r
def soup(url): return BeautifulSoup(get(url).text,'html.parser')
def cards(doc,url):
    out={}
    for a in doc.select('a[href*="/monst/char/"]'):
        t=' '.join(a.stripped_strings)
        m=re.search(r'No\.\s*(\d+)',t)
        f=re.search(r'\s+(真獣神化|獣神化・改|獣神化改|獣神化|神化|進化|進化前|獣神化前|未進化)\s+([火水木光闇])',t)
        if not m or not f: continue
        n=int(m[1]);name=t[:f.start()].strip()
        if re.match(r'^\S\s+\S',name):name=name.split(' ',1)[1]
        out[n]={'dexNo':n,'name':name,'element':f[2],'formation':f[1],'source_url':urljoin(url,a['href']),'listing_text':t}
        im=a.select_one('img')
        if im:
            src=im.get('data-src') or im.get('src') or ''
            if src and not src.startswith('data:'):out[n]['image_source']=urljoin(url,src)
    return out
first=soup(LIST)
m=re.search(r'(\d+)\s*/\s*(\d+)\s*ページ',first.get_text(' ',strip=True))
if not m: raise RuntimeError('Cannot verify pagination')
total=int(m[2]);data={}
Path('catalog').mkdir(exist_ok=True)
checkpoint=Path('catalog/rebuilt-listing.json')
state=json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
data={c['dexNo']:c for c in state.get('characters',[])}
start=state.get('next_page',1)
for p in range(start,total+1):
    u=LIST if p==1 else LIST+f'page/{p}/'
    batch=cards(first if p==1 else soup(u),u)
    if not batch:raise RuntimeError(f'Empty page {p}')
    data.update(batch)
    checkpoint.write_text(json.dumps({'pages':total,'next_page':p+1,'characters':list(data.values())},ensure_ascii=False))
    print('page',p,total,len(data),flush=True)
Path('catalog').mkdir(exist_ok=True)

# Preserve every listing record until evolution relationships are verified.
if '--listing-only' in sys.argv: raise SystemExit(0)
profiles={}
progress=Path('catalog/rebuilt.json')
finished={c['dexNo']:c for c in json.loads(progress.read_text()).get('characters',[]) } if progress.exists() else {}
for c in data.values():
    if c['dexNo'] in finished and finished[c['dexNo']].get('icon'): continue
    n=c['dexNo'];url=c.get('image_source') or BASE+f'/monst/wp-content/uploads/monst-lab/icon/{n}.webp'
    try:
        r=get(url)
        if not r.headers.get('Content-Type','').startswith('image/'):raise ValueError('not image')
        ext={'image/webp':'webp','image/png':'png','image/jpeg':'jpg'}.get(r.headers['Content-Type'].split(';')[0])
        if not ext:raise ValueError('unsupported image')
        path=Path(f'catalog/icons/{n}.{ext}');path.parent.mkdir(exist_ok=True);path.write_bytes(r.content);c['icon']=str(path)
    except Exception as e: c['image_error']=str(e);print('image error',n,e,flush=True)
    finished[n]=c
    progress.write_text(json.dumps({'pages':total,'characters':list(finished.values())},ensure_ascii=False))
print('records',len(data),'images',sum('icon' in c for c in finished.values()))
