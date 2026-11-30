import json,re,time,io,subprocess
from pathlib import Path
from urllib.parse import urldefrag,urljoin
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from PIL import Image
base='https://game.technophere.com'
agent='nuvell-catalog/1.0'
s=requests.Session();s.headers['User-Agent']=agent
r=s.get(base+'/robots.txt',timeout=30)
rp=RobotFileParser()
if r.status_code==404: rp.parse([])
else: r.raise_for_status();rp.parse(r.text.splitlines())
def get(url):
    if not rp.can_fetch(agent,url): raise RuntimeError('robots disallows '+url)
    time.sleep(10)
    r=s.get(url,timeout=30)
    r.raise_for_status()
    return r
plan=json.loads(Path('catalog/branch-plan.json').read_text())
rows=json.loads(Path('catalog/rebuilt-listing.json').read_text())['characters']
known={x['dexNo'] for x in rows}
out=Path('catalog/branches');out.mkdir(exist_ok=True)
statepath=out/'progress.json'
state=json.loads(statepath.read_text()) if statepath.exists() else {}
def save():
    statepath.write_text(json.dumps(state,ensure_ascii=False,indent=2))
    subprocess.run(['bash','scripts/publish_branches.sh'],check=True)
def norm(n):
    return re.sub(r'[\s・]','',n).replace('＆','&')
targets={norm(plan['aliases'].get(n,n)):n for n in plan['targets']}
targets.update({norm(n):n for n in plan['targets']})
pages={}
for c in rows:
    name=re.sub(r'[（(].*?[）)]$','',c['name'])
    name=re.sub(r'(SWC|MCG|MV)$','',name)
    target=targets.get(norm(name))
    if not target: continue
    if target in plan['userConfirmedDexNos'] and c['name']==target and c['dexNo'] not in plan['userConfirmedDexNos'][target]: continue
    if c.get('formation') not in ('真獣神化','獣神化・改','獣神化','神化','進化'): continue
    pages[urldefrag(c['source_url'])[0]]={'target':target,'existing':c['dexNo'],'name':c['name'],'formation':c['formation']}
for url,meta in pages.items():
    key=url.rstrip('/').split('/')[-1]
    if state.get(key,{}).get('status')=='captured': continue
    r=get(url);doc=BeautifulSoup(r.text,'html.parser')
    (out/(key+'.html')).write_text(r.text)
    candidates={}
    for im in doc.select('img'):
        src=im.get('data-src') or im.get('src') or ''
        m=re.search(r'/icon/(\d+)\.webp(?:\?|$)',src)
        if not m: continue
        n=int(m[1])
        if n in known: continue
        # Require an explicit form anchor on the same detail page.
        anchor=doc.find(id='f'+str(n))
        if not anchor: continue
        candidates[n]={'dexNo':n,'image_source':urljoin(url,src),'anchor_text':anchor.get_text(' ',strip=True)[:12000]}
    state[key]={**meta,'url':url,'status':'pending_review','candidates':list(candidates.values())}
    save()
    for n,c in candidates.items():
        path=out/f'{n}.webp'
        if not path.exists():
            rr=get(c['image_source'])
            im=Image.open(io.BytesIO(rr.content));im.load();im.save(path,'WEBP',lossless=True)
        c['icon']=str(path)
        save()
    state[key]['status']='captured';save()
print('Pages captured:',sum(x['status']=='captured' for x in state.values()),'of',len(pages))
print('Unmatched targets:',sorted(set(plan['targets'])-{x['target'] for x in pages.values()}))
