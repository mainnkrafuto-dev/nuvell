import json,re,time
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
rp.read()
def get(url):
    if not rp.can_fetch(agent,url): raise RuntimeError('robots disallows '+url)
    time.sleep(1)
    r=s.get(url,timeout=30);r.raise_for_status();return r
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
        out[n]={'dexNo':n,'name':name,'element':f[2],'formation':f[1],'source_url':urljoin(url,a['href'])}
    return out
first=soup(LIST)
m=re.search(r'(\d+)\s*/\s*(\d+)\s*ページ',first.get_text(' ',strip=True))
if not m: raise RuntimeError('Cannot verify pagination')
total=int(m[2]);data={}
for p in range(1,total+1):
    u=LIST if p==1 else LIST+f'page/{p}/'
    batch=cards(first if p==1 else soup(u),u)
    if not batch:raise RuntimeError(f'Empty page {p}')
    data.update(batch);print('page',p,total,len(data),flush=True)
Path('catalog').mkdir(exist_ok=True)
Path('catalog/rebuilt-listing.json').write_text(json.dumps({'pages':total,'characters':list(data.values())},ensure_ascii=False))
# Preserve every listing record until evolution relationships are verified.
profiles={}
for c in data.values():
    u=urldefrag(c['source_url'])[0]
    if u not in profiles:
        try:
            doc=soup(u);lines=list(doc.stripped_strings)
            acq=next((lines[i+1] for i,x in enumerate(lines[:-1]) if x=='入手方法'),'')
            imgs={}
            for im in doc.select('img'):
                src=im.get('data-src') or im.get('src') or ''
                match=re.search(r'/icon/(\d+)\.(?:webp|png|jpg)',src)
                if match:imgs[int(match[1])]=urljoin(u,src)
            profiles[u]=(acq,imgs)
        except Exception as e:print('profile error',u,e,flush=True);profiles[u]=('',{})
    acq,imgs=profiles[u];c['acquisition']=acq
    n=c['dexNo'];url=imgs.get(n,BASE+f'/monst/wp-content/uploads/monst-lab/icon/{n}.webp')
    try:
        r=get(url)
        if not r.headers.get('Content-Type','').startswith('image/'):raise ValueError('not image')
        ext={'image/webp':'webp','image/png':'png','image/jpeg':'jpg'}.get(r.headers['Content-Type'].split(';')[0])
        if not ext:raise ValueError('unsupported image')
        path=Path(f'catalog/icons/{n}.{ext}');path.parent.mkdir(exist_ok=True);path.write_bytes(r.content);c['icon']=str(path)
    except Exception as e: c['image_error']=str(e);print('image error',n,e,flush=True)
Path('catalog/rebuilt.json').write_text(json.dumps({'pages':total,'characters':list(data.values())},ensure_ascii=False))
print('records',len(data),'images',sum('icon' in c for c in data.values()))
