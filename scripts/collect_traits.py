import json,re,time,random,subprocess
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urldefrag,urlsplit
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
root=Path('catalog')
def rows(path):
    x=json.loads(path.read_text())
    return x.get('characters',[]) if isinstance(x,dict) else x
targets={int(c['dexNo']):c for p in ['rebuilt-listing.json','branch-additions.json'] for c in rows(root/p)}
out=root/'traits-collected.json'
state=json.loads(out.read_text()) if out.exists() else {'characters':[],'visited':[]}
found={c['dexNo']:c for c in state['characters']}
visited=set(state['visited'])
def save():
    tmp=out.with_suffix('.tmp')
    tmp.write_text(json.dumps({'characters':list(found.values()),'visited':sorted(visited)},ensure_ascii=False))
    tmp.replace(out)
def parse(html,url):
    doc=BeautifulSoup(html,'html.parser')
    for h in doc.select('h3[id^=f]'):
        if not re.fullmatch(r'f\d+',h['id']):continue
        n=int(h['id'][1:])
        if n not in targets:continue
        form=h.find_next_sibling()
        if not form or 'msl-form' not in form.get('class',[]):continue
        tags=[x.get_text(strip=True) for x in form.select('.msl-form__basic .msl-tag')]
        if len(tags)!=6 or tags[0]!=f'No.{n}' or tags[1] not in '火水木光闇' or tags[3] not in ('反射','貫通') or tags[4] not in ('バランス','パワー','スピード','砲撃'):continue
        a={}
        for tr in form.select('.msl-table--abil tr'):
            th=tr.find('th');td=tr.find('td')
            if not th or not td:continue
            label=th.get_text(strip=True)
            if 'アビリティ' in label or 'ゲージ' in label or 'コネクト' in label:
                a[label]=[x.get_text(strip=True) for x in td.select('.msl-abil')] or [td.get_text(' ',strip=True)]
        found[n]={'dexNo':n,'race':tags[2],'shot':tags[3],'battleType':tags[4],'abilityRows':a,'source_url':url+'#f'+str(n)}
for p in (root/'branches').glob('*.html'):
    parse(p.read_text(), 'https://game.technophere.com/monst/char/'+p.stem+'/')
save()
pages={}
for n,c in targets.items():
    u=urldefrag(c.get('source_url',''))[0]
    if re.fullmatch(r'https://game\.technophere\.com/monst/char/\d+/',u):pages.setdefault(u,[]).append(n)
s=requests.Session();agent='nuvell-catalog/1.0';s.headers['User-Agent']=agent
base='https://game.technophere.com'
r=s.get(base+'/robots.txt',timeout=30);rp=RobotFileParser()
if r.status_code==404:rp.parse([])
else:r.raise_for_status();rp.parse(r.text.splitlines())
def publish():
    subprocess.run(['git','add',str(out)],check=True)
    if subprocess.run(['git','diff','--cached','--quiet']).returncode==0:return
    subprocess.run(['git','commit','-m','Checkpoint character traits'],check=True)
    subprocess.run(['git','pull','--rebase'],check=True)
    subprocess.run(['git','push'],check=True)

batch=0
for u,ns in pages.items():
    if u in visited or all(n in found and found[n]['abilityRows'] for n in ns):continue
    if not rp.can_fetch(agent,u):print('robots disallows',u,flush=True);continue
    time.sleep(random.uniform(30,60))
    r=s.get(u,timeout=30)
    if r.status_code==429:
        retry=r.headers.get('Retry-After','')
        try:
            delay=int(retry)
        except ValueError:
            try:delay=(parsedate_to_datetime(retry)-datetime.now(timezone.utc)).total_seconds()
            except (ValueError,TypeError,OverflowError):delay=3600
        delay=max(3600,delay)
        print('Rate limited; waiting at least',delay,'seconds before a future run',flush=True)
        save()
        publish()
        time.sleep(delay)
        print('Cooldown finished; stopping this run safely',flush=True)
        break
    r.raise_for_status()
    parse(r.text,u);visited.add(u);save()
    batch+=1
    if batch%10==0:publish()
    print('coverage',len(found),'/',len(targets),flush=True)
publish()
print('Missing',len(set(targets)-set(found)),flush=True)
