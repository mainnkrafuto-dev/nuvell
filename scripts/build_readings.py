import json,re,unicodedata
from pathlib import Path
from sudachipy import dictionary, tokenizer
root=Path('catalog')
def rows(name):
    return json.loads((root/name).read_text())['characters']
data={c['dexNo']:c for name in ('rebuilt-listing.json','branch-additions.json') for c in rows(name)}
categories={c['dexNo']:c for c in rows('gacha-subtypes.json')}
overrides=json.loads((root/'reading-overrides.json').read_text())
tok=dictionary.Dictionary().create()
def kana(s):
    return ''.join(chr(ord(c)-96) if 'ァ'<=c<='ヶ' else c for c in unicodedata.normalize('NFKC',s)).replace('α','あるふぁ')
out={}
review=[]
for n,c in data.items():
    name=categories.get(n,{}).get('displayName') or c['name']
    if not re.search(r'[一-龯々]',name):continue
    if name in overrides:
        reading=overrides[name]
    else:
        reading=kana(''.join(m.reading_form() or m.surface() for m in tok.tokenize(name,tokenizer.Tokenizer.SplitMode.C)))
        review.append({'dexNo':n,'name':name,'reading':reading})
    if reading:out[str(n)]=reading
(root/'readings.json').write_text(json.dumps(out,ensure_ascii=False,sort_keys=True))
(root/'readings-review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2))
print('readings',len(out),'unverified',len(review))
