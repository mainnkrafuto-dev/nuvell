"""Apply a validated dual-source delta to a COPY of the terminal catalog.

Never invent base stats, fill icons with another character, or replace a
published identity based on name proximity. No network except the separately
authorized image gate. Existing detail and artwork bytes are preserved.
"""
import argparse, copy, hashlib, json, re, time, unicodedata
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urlsplit

RANK={'進化前':0,'未進化':0,'獣神化前':0,'真獣神化前':0,'進化':1,'神化':1,
      '獣神化':2,'獣神化・改':3,'真獣神化':4}
ELEMENTS={'火','水','木','光','闇'}
ACQ={'ガチャ（恒常）','ガチャ（限定）','ガチャ（期間限定）','ドロップ（恒常）','ドロップ（期間限定）','パック（期間限定）','イベント報酬（期間限定）'}
KEYS={'アビリティ':'base','ゲージショット':'gauge','コネクトスキル':'connect','ショットスキル':'shot','アシストスキル':'assist'}


def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,v):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
def indexed(rows):
    out={r['dexNo']:r for r in rows}
    if len(out)!=len(rows):raise ValueError('duplicate dex')
    return out
def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s))
def valid_source(r):
    from source_access import BWIKI,GAMEWITH,scope_url,PolicyStop
    e=r.get('sourceEvidence',{})
    try:return set(e)=={'bwiki','gamewith'} and scope_url(e['bwiki'])[0]==BWIKI and scope_url(e['gamewith'])[0]==GAMEWITH and e['bwiki']==r['source_url']
    except (KeyError,TypeError,ValueError,PolicyStop):return False
def acq(r):return tuple(r.get('pageMetadata',{}).get('入手方法',[]))
def verified_element(r):
    f=r.get('fieldSources',{})
    if set(f.get('element',[]))=={'bwiki','gamewith'}:return True
    if r.get('identityVerification') in ('reviewed_january_form','reviewed_year_end_form'):
        evidence=r.get('reviewedSourceFields',{}).get('identity')
        return (f.get('element')==['gamewith'] and set(f.get('name',[]))=={'bwiki','gamewith'} and
                ((evidence=='number_and_name' and set(f.get('dexNo',[]))=={'bwiki','gamewith'}) or
                 (evidence=='explicit_pre_form' and RANK.get(r.get('formation'))==0) or
                 (evidence=='bwiki_number_and_exact_form' and r.get('identityVerification')=='reviewed_year_end_form'
                  and f.get('dexNo')==['bwiki'] and set(f.get('formation',[]))=={'bwiki','gamewith'})))
    return (r.get('identityVerification')=='unique_exact_form_and_matching_abilities'
            and f.get('element')==['gamewith']
            and all(set(f.get(k,[]))=={'bwiki','gamewith'} for k in
                    ('race','battleType','rarity','abilityRows.アビリティ'))
            and bool(r.get('abilityRows',{}).get('アビリティ'))
            and r.get('normalizationIssues',{}).get('bwiki') is not None
            and 'missing explicit attribute/hit type' in r['normalizationIssues']['bwiki'])


def eligible(r):
    return (r.get('status')=='staged' and r.get('publishable') is False and valid_source(r)
            and type(r.get('dexNo')) is int and r['dexNo']>0
            and r.get('element') in ELEMENTS and r.get('formation') in RANK
            and verified_element(r)
            and isinstance(r.get('name'),str) and r['name'].strip()
            and isinstance(r.get('race'),str) and r['race'] not in ('','不明')
            and r.get('shot') in ('反射','貫通') and r.get('battleType') in ('パワー','バランス','スピード','砲撃','超パワー','超バランス','超スピード','超砲撃')
            and type(r.get('rarity')) is int and 1<=r['rarity']<=6
            and bool(acq(r)) and set(acq(r))<=ACQ and
            len({v.startswith('ガチャ') for v in acq(r)})==1
            and not any(x.startswith('conflict:') for x in r.get('issues',[])))


def validated_group(ids, rows):
    if len(ids)<2 or not ids<=set(rows):return False
    forms=[rows[n] for n in ids]
    return (all(eligible(r) for r in forms)
            and len({r['sourceEvidence']['gamewith'] for r in forms})==1
            and len({r['element'] for r in forms})==1
            and len({acq(r) for r in forms})==1)


def groups(merged, extraction, bridge, reviewed_seed=False):
    """Explicit BWIKI form tabs + exact independently matched GameWith records,
    or the separately reviewed sample branch edges. No guessed family links.
    A singleton terminal is permitted only when both pages contain exactly one
    form; upper evolutions without a proven older identity stay on review.
    """
    rows=indexed(merged['characters']); result=[]; used=set()
    for g in extraction.get('formGroups',[]):
        ids=set(g['dexNos'])
        if g.get('method')!='explicit_form_tabs' or not validated_group(ids,rows):continue
        if any(rows[n]['sourceEvidence']['bwiki']!=g['source_url'] for n in ids):continue
        if ids&used:continue
        # Same GameWith article must be completely accounted for, not hide a branch.
        url=rows[min(ids)]['sourceEvidence']['gamewith']
        key=lambda r:(norm(r['name']),r['formation'])
        linked={n for n,r in rows.items() if r['sourceEvidence']['gamewith']==url}
        raw=[r for r in extraction.get('extracted',{}).get('gamewith',[]) if r['source_url']==url]
        if linked!=ids or len(raw)!=len(ids):continue
        result.append((ids,'explicit_form_tabs'));used|=ids
    if reviewed_seed:
        if bridge.get('relationshipIssues'):raise ValueError('reviewed relationship issues')
        for c in bridge['candidateReview']:
            ids={c['dexNo'],*c.get('recognitionTargets',[])}
            if c.get('mappingDecision') not in ('single_target_review','choose_target_review') or not validated_group(ids,rows) or ids&used:continue
            result.append((ids,'reviewed_branch_evidence'));used|=ids
    for n,r in rows.items():
        if n in used or not eligible(r) or RANK[r['formation']] not in (1,2):continue
        if r.get('identityVerification') and not (reviewed_seed and r['identityVerification']=='reviewed_january_form'):continue
        e=r['sourceEvidence'];raw=extraction.get('extracted',{})
        if all(sum(x.get('source_url')==e[s] for x in raw.get(s,[]))==1 for s in ('bwiki','gamewith')):
            result.append(({n},'single_form_both_sources'));used.add(n)
    return result


def detail(r, image=False):
    from source_detail_projection import project
    p=project(r)
    if p['issues']:raise ValueError('conflicting stat values')
    n=r['dexNo']; abilities=copy.deepcopy(r.get('abilityRows',{}))
    facts=r.get('skillFacts',{})
    if 'ss' in facts and 'ストライクショット' not in abilities:
        a=facts['ss']; turns=a['turns']+'ターン'
        abilities['ストライクショット']=[{'label':'ストライクショット','text':a['name']+' '+turns,'abilities':[],'subtexts':[turns],'lines':[]}]
    if 'friendships' in facts and '友情コンボ' not in abilities:
        lines=[{'text':(('副友情 ' if a['slot']=='サブ' else '')+a['name']),'annotations':['副友情'] if a['slot']=='サブ' else []} for a in facts['friendships']]
        abilities['友情コンボ']=[{'label':'友情コンボ','text':' / '.join(x['text'] for x in lines),'abilities':[],'subtexts':[],'lines':lines}]
    issues=list(r.get('issues',[]))
    if facts.get('ss'):issues.append('SS効果説明未取得')
    if facts.get('friendships'):issues.append('友情属性・効果説明未取得')
    if not image:issues.append('画像未取得')
    result={'dexNo':n,'fullName':r['name'],**{k:r[k] for k in ('element','formation','race','shot','battleType','rarity','source_url')},
            'stats':copy.deepcopy(r.get('stats',{})),'statsWithTasu':{},'statsWithGauge':{},'statAvailability':{},
            'statTotalAvailability':{},'abilityRows':abilities,'pageMetadata':copy.deepcopy(r['pageMetadata']),
            'image_source':r.get('image_source'),'abilities':{v:[a for z in abilities.get(k,[]) for a in z['abilities']] for k,v in KEYS.items()},
            'skillFacts':copy.deepcopy(facts),'provenance':{'type':'dual_source','sources':r['sourceEvidence'],'fields':r['fieldSources'],'reviewedSourceFields':r.get('reviewedSourceFields',{})}}
    if r.get('identityVerification'):result['provenance']['identityVerification']=r['identityVerification']
    for level,x in p['levels'].items():
        result['statAvailability'][level]='present' if x['raw'] else 'required_missing' if x['withTasu'] else 'not_listed'
        result['statTotalAvailability'][level]=x['totalAvailability']
        if x['withTasu']:result['statsWithTasu'][level]=x['withTasu']
        if x['withGauge']:result['statsWithGauge'][level]=x['withGauge']
    result['statAvailability']['タス最大値']='present' if 'タス最大値' in result['stats'] else 'required_missing'
    if not result['statsWithTasu']:issues.append('タス後ステータス未取得')
    if issues:result['missingFields']=list(dict.fromkeys(issues))
    return result


def apply(root, merged, extraction, bridge, reading, *, reviewed_seed=False):
    m=read(root/'manifest.json');master=read(root/'master.json');cls=read(root/'classification.json')
    rows=indexed(master['characters']); classes=indexed(cls['characters'])
    paths={n:root/'details'/f'{n//100:04d}.json' for n in rows}
    details={}
    for p in set(paths.values()):details.update(indexed(read(p)['characters']))
    known=set(rows);active=set(m['activeDexNos']);history=set(m['historicalDexNos'])
    if known!=active|history or active&history or set(classes)!=known or set(details)!=known or cls['review']:raise ValueError('invalid published bundle')
    prior_rows=copy.deepcopy(rows);prior_classes=copy.deepcopy(classes);prior_details=copy.deepcopy(details)
    proposed=indexed(merged['characters'])
    additions=indexed(m['additions']);retired={int(k):v for k,v in m['retiredTo'].items()}
    local=set(m['localIcons']);missing=set(m.get('missingIcons',[]));prov=set(m.get('provisionalDexNos',[]))
    floor=m.get('dualSourceFrontierFloor',max(known,default=0))
    added=[];held=[];replaced=[];touch=set()
    names={norm(r.get('displayName') or r['fullName']) for r in rows.values()}|{norm(r['fullName']) for r in rows.values()}
    linked={}
    if reviewed_seed:
        linked={r['dexNo']:r for r in bridge.get('reviewedCatalogEntries',[])}
    ordinary=groups(merged,extraction,bridge,reviewed_seed)
    for n in linked:
        if n not in proposed or not eligible(proposed[n]) or proposed[n].get('identityVerification')!='reviewed_year_end_form':
            raise ValueError(f'Invalid reviewed catalog record {n}')
        if any(n in ids for ids,_ in ordinary):raise ValueError(f'Duplicate reviewed group {n}')
    batch_groups=ordinary+[({n},'reviewed_catalog_entry') for n in linked]
    for ids,method in batch_groups:
        vals=[proposed[n] for n in ids];highest=max(RANK[r['formation']] for r in vals)
        terminal={r['dexNo'] for r in vals if RANK[r['formation']]==highest}
        # All terminal forms must be known or newer. Exclude lower forms from active list.
        new=terminal-known
        if not new or highest==0:continue
        if any(n<=floor for n in new):
            held.append({'dexNos':sorted(new),'reason':'older unmapped dex'});continue
        reviewed=linked.get(next(iter(ids))) if method=='reviewed_catalog_entry' else None
        old=ids&active
        art=None
        if reviewed:
            old=set()
            for identity in reviewed.get('prior',[]):
                previous=identity['dexNo'];r=rows.get(previous)
                if previous not in active or r['fullName']!=identity['fullName'] or r['element']!=vals[0]['element']:
                    raise ValueError(f'Unverified predecessor {previous}')
                old.add(previous)
            art=reviewed.get('artOf')
            if art is not None and (old or art not in active or
                rows[art]['element']!=vals[0]['element'] or RANK[rows[art]['formation']]!=highest):
                raise ValueError(f'Unverified artwork relation {art}')
        earlier=[r for r in vals if RANK[r['formation']]==0]
        base=earlier[0]['name'] if len(earlier)==1 else None
        # Existing exact-name/short-name match without explicit identity = review,
        # never silently create a duplicate family or retire the wrong character.
        new_true_family=highest==4 and base and method=='reviewed_branch_evidence' and all(r.get('identityVerification')=='reviewed_january_form' for r in vals)
        if not old and ((highest>=3 and not new_true_family and not reviewed) or not base and len(ids)>1 or any(norm(r['name']) in names for r in vals) or (base and norm(base) in names)):
            held.append({'dexNos':sorted(new),'reason':'existing family or no proven earlier form'});continue
        if old:
            from source_review_bridge import same_identity
            if ((not reviewed and len(old)!=1) or len({classes[n]['familyId'] for n in old})!=1 or len(new)!=1 or len(terminal)!=1 or any((n in proposed and same_identity(details[n],proposed[n])) or RANK[details[n]['formation']]>=highest for n in old)):
                held.append({'dexNos':sorted(new),'reason':'ambiguous successor'});continue
            family=classes[next(iter(old))]['familyId']
        elif terminal&known:
            # Never extend an already-published branch without explicit reviewed
            # existing group mapping (avoid different family IDs).
            held.append({'dexNos':sorted(new),'reason':'partial prior group'});continue
        else:family=classes[art]['familyId'] if art is not None else min(terminal)
        for n in sorted(new):
            r=proposed[n];d=detail(r)
            label=reviewed['displayName'] if reviewed else base if base and len(terminal)==1 else r['name']
            reading_label=reading(label);full_reading=reading(r['name'])
            if not reading_label or not full_reading:raise ValueError('empty reading')
            rows[n]={'dexNo':n,'fullName':r['name'],**{k:r[k] for k in ('element','formation','race','shot','battleType','rarity')},
                     'fullNameReading':full_reading,'fullNameReadingStatus':'automatic','displayName':label,'displayNameReading':reading_label,'displayNameStatus':'dual_source','provisional':True}
            details[n]=d;classes[n]={'dexNo':n,'familyId':family,'artworkId':n,'displayNameOverride':None,'rarity':r['rarity'],
                                  'sourceAcquisition':list(acq(r)),'actualAcquisition':None,'legacyAcquisition':None,'series':None}
            additions[n]={'dexNo':n,'fullName':r['name'],'formation':r['formation'],'sourcePage':r['source_url'],
                          'sourceEvidence':r['sourceEvidence'],'provenance':'dual_source','familyEvidence':method,'existingDexNos':sorted(old|({art} if art is not None else set())),
                          'kind':'dual_source_character','artOf':art,'successorOf':sorted(old),'review':None,'acquisition':list(acq(r)),
                          'correction':None,'displayName':label,'displayNameStatus':'dual_source','existingNames':[]}
            active.add(n);prov.add(n);missing.add(n);added.append(n);touch.add(n//100)
        if old:
            b=next(iter(new))
            for a in sorted(old):
                active.remove(a);history.add(a);retired={k:b if v==a else v for k,v in retired.items()};retired[a]=b;replaced.append([a,b])
    for n in sorted(set(proposed)-set(added)-known):
        if RANK.get(proposed[n].get('formation'),0)>0 and not any(n in v['dexNos'] for v in held):
            held.append({'dexNos':[n],'reason':'family, acquisition or source identity not fully verified'})
    if not added:return {'added':[], 'held':held,'retired':[]}
    assert set(rows)==set(details)==set(classes)==active|history and not active&history
    assert known<=set(rows) and set(retired)==history and set(retired.values())<=active
    assert all(rows[n]==v for n,v in prior_rows.items()) and all(classes[n]==v for n,v in prior_classes.items()) and all(details[n]==v for n,v in prior_details.items())
    m.update(activeDexNos=sorted(active),historicalDexNos=sorted(history),retiredTo={str(k):v for k,v in sorted(retired.items())},
             additions=[additions[n] for n in sorted(additions)],localIcons=sorted(local),missingIcons=sorted(missing),
             provisionalDexNos=sorted(prov),dualSourceFrontierFloor=floor)
    cls['characters']=[classes[n] for n in sorted(classes)]
    counts=cls.setdefault('counts',{});counts['records']=len(classes)
    # Preserve unrelated legacy classification fields; recompute counts used by audit.
    if 'families' in counts:counts['families']=len({r['familyId'] for r in classes.values()})
    if 'artworks' in counts:counts['artworks']=len({r['artworkId'] for r in classes.values()})
    master['characters']=[rows[n] for n in sorted(rows)]
    write(root/'master.json',master);write(root/'classification.json',cls)
    for bucket in touch:write(root/'details'/f'{bucket:04d}.json',{'schema':1,'characters':[details[n] for n in sorted(details) if n//100==bucket]})
    revision(root,m)
    return {'added':added,'held':held,'retired':replaced}


def revision(root,m):
    h=hashlib.sha256()
    for p in [root/'master.json',*sorted((root/'details').glob('*.json'))]:
        h.update(p.name.encode());h.update(p.read_bytes())
    m['contentRevision']=h.hexdigest()
    write(root/'manifest.json',m)


def exact_gamewith_icon(d,references):
    from source_access import GAMEWITH_IMAGE,GAMEWITH,scope_url,PolicyStop
    source=d.get('provenance',{}).get('sources',{}).get('gamewith')
    candidates=set()
    for r in references:
        if (r.get('dexNo')!=d['dexNo'] or r.get('source_url')!=source or
            norm(r.get('fullName',''))!=norm(d['fullName']) or r.get('formation')!=d['formation'] or
            norm(r.get('label',''))!=norm(d['fullName']+'アイコン')):continue
        try:
            host,url=scope_url(r['url'])
            if scope_url(source)[0]!=GAMEWITH or host!=GAMEWITH_IMAGE or urlsplit(url).path!=f"/article_tools/monst/gacha/{d['dexNo']}.jpg":continue
            candidates.add(url)
        except (KeyError,TypeError,PolicyStop):continue
    return next(iter(candidates)) if len(candidates)==1 else None


def retrieve_icons(root,state,network=None,extraction=None):
    """Only explicitly observed, exact-number icons; preserve existing art
    and every origin's independent policy, including cooldowns."""
    from source_access import Network,scope_url,BWIKI_IMAGE,GAMEWITH_IMAGE,PolicyStop
    from PIL import Image
    references=[]
    if state is not None:
        f=state.with_name('approved-icon-references.json')
        if f.is_file():references.extend(read(f)['references'])
        if extraction is None:
            f=state.parent/'manual-review/extraction.json'
            if f.is_file():extraction=read(f)
    for r in (extraction or {}).get('extracted',{}).get('gamewith',[]):
        if r.get('iconEvidence'):
            references.append({**r['iconEvidence'],'fullName':r.get('name_ja'),
                               'formation':r.get('formation'),'source_url':r.get('source_url')})
    m=read(root/'manifest.json');local=set(m['localIcons']);missing=set(m.get('missingIcons',[]))
    additions=indexed(m['additions']);net=network or Network(('bwiki','gamewith'),state,deadline=time.time()+1500)
    result={'added':[],'held':[]}
    for n in sorted(missing):
        if additions.get(n,{}).get('kind')!='dual_source_character':continue
        p=root/'details'/f'{n//100:04d}.json';shard=read(p);d=next(x for x in shard['characters'] if x['dexNo']==n)
        alternative=exact_gamewith_icon(d,references)
        u=alternative or d.get('image_source')
        try:
            host,url=scope_url(u)
            gw=alternative is not None
            if gw:
                if host!=GAMEWITH_IMAGE:raise ValueError('invalid independent icon reference')
            elif host!=BWIKI_IMAGE or not re.fullmatch(r'(?:\d+px-)?Q'+str(n)+r'\.png',unquote(urlsplit(url).path.rsplit('/',1)[-1]),re.I):raise ValueError('no exact Q icon reference')
            body=net.fetch(url)
            with Image.open(BytesIO(body)) as im:
                if im.format not in (('JPEG',) if gw else ('PNG','WEBP')) or im.width!=im.height or not 48<=im.width<=512:raise ValueError('invalid square icon')
                im.load();dest=root/'icons'/f'{n//100:04d}'/f'{n}.webp'
                if dest.exists():raise ValueError('refusing to overwrite existing icon')
                dest.parent.mkdir(parents=True,exist_ok=True);im.convert('RGBA').save(dest,'WEBP',lossless=True)
            d['missingFields']=[x for x in d.get('missingFields',[]) if x not in ('local icon not verified','画像未取得')]
            d['provenance']['icon']={'source':url,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
            if gw:d['provenance']['icon']['sourcePage']=d['provenance']['sources']['gamewith']
            write(p,shard);local.add(n);missing.remove(n);result['added'].append(n)
        except PolicyStop as exc:
            result['held'].append({'dexNo':n,'reason':str(exc)});break
        except (OSError,ValueError,TypeError) as exc:result['held'].append({'dexNo':n,'reason':str(exc)})
    if result['added']:
        m['localIcons']=sorted(local);m['missingIcons']=sorted(missing)
        revision(root,m)
    return result


def install_supplied_icon(root,n,full_name,formation,image_path):
    """Offline only: accept a reviewed, permission-cleared supplied square
    icon for an already published exact form. The operator must verify
    the depicted character; the filename alone is never identity evidence."""
    from PIL import Image
    m=read(root/'manifest.json')
    if n not in m.get('missingIcons',[]) or n in m['localIcons']:
        raise ValueError('not a missing published icon')
    if indexed(m['additions']).get(n,{}).get('kind')!='dual_source_character':
        raise ValueError('not a dual-source addition')
    p=root/'details'/f'{n//100:04d}.json';shard=read(p)
    d=next(x for x in shard['characters'] if x['dexNo']==n)
    if norm(full_name)!=norm(d['fullName']) or formation!=d['formation']:
        raise ValueError('supplied identity does not match catalog')
    dest=root/'icons'/f'{n//100:04d}'/f'{n}.webp'
    if dest.exists():raise ValueError('refusing to overwrite existing icon')
    body=image_path.read_bytes()
    if len(body)>2*1024*1024:raise ValueError('supplied image too large')
    with Image.open(BytesIO(body)) as im:
        if im.format not in ('JPEG','PNG','WEBP') or im.width!=im.height or not 48<=im.width<=512:
            raise ValueError('invalid square icon')
        im.load()
        out=BytesIO();im.convert('RGBA').save(out,'WEBP',lossless=True)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(out.getvalue())
    d['missingFields']=[x for x in d.get('missingFields',[]) if x not in ('local icon not verified','画像未取得')]
    d['provenance']['icon']={'source':'operator_supplied_reviewed_icon',
        'inputSha256':hashlib.sha256(body).hexdigest(),'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}
    write(p,shard)
    m['missingIcons']=sorted(set(m['missingIcons'])-{n})
    m['localIcons']=sorted(set(m['localIcons'])|{n})
    revision(root,m)
    return {'added':[n],'held':[]}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--review',type=Path,required=True)
    p.add_argument('--extraction',type=Path,required=True);p.add_argument('--bridge',type=Path,required=True)
    p.add_argument('--reviewed-seed',action='store_true');p.add_argument('--result',type=Path,required=True)
    p.add_argument('--state',type=Path);p.add_argument('--icons',action='store_true')
    a=p.parse_args()
    from sudachipy import dictionary,tokenizer
    tok=dictionary.Dictionary().create()
    def reading(s):
        v=''.join(x.reading_form() if x.reading_form() not in ('','*') else x.surface() for x in tok.tokenize(s,tokenizer.Tokenizer.SplitMode.C))
        return ''.join(chr(ord(c)-96) if 'ァ'<=c<='ヶ' else c for c in unicodedata.normalize('NFKC',v)).replace('α','あるふぁ')
    result=apply(a.catalog,read(a.review),read(a.extraction),read(a.bridge),reading,reviewed_seed=a.reviewed_seed)
    if a.icons:
        if not a.state or not a.state.is_file():raise ValueError('persistent source state required')
        result['icons']=retrieve_icons(a.catalog,a.state,extraction=read(a.extraction))
    write(a.result,result);print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
