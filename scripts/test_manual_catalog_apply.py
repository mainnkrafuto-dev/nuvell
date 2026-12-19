import json,tempfile,unittest
from pathlib import Path
from manual_catalog_apply import apply, read, write, retrieve_icons

def fixture(root):
    row={'dexNo':9597,'fullName':'既存','displayName':'既存','formation':'獣神化','element':'闇'}
    write(root/'master.json',{'schema':1,'characters':[row]})
    write(root/'manifest.json',{'schema':1,'activeDexNos':[9597],'historicalDexNos':[],'retiredTo':{},'additions':[],'localIcons':[9597],'contentRevision':'before'})
    write(root/'classification.json',{'schema':1,'characters':[{'dexNo':9597,'familyId':9597,'artworkId':9597}],'review':[],'counts':{'records':1,'families':1}})
    write(root/'details/0095.json',{'schema':1,'characters':[row]})

def source(n, name, form):
    bw='https://wiki.biligame.com/gwdz/Test'
    gw='https://xn--eckwa2aa3a9c8j8bve9d.gamewith.jp/article/show/123'
    return {'dexNo':n,'status':'staged','publishable':False,'name':name,'formation':form,'element':'火',
            'race':'亜人','shot':'反射','battleType':'パワー','rarity':6,'source_url':bw,
            'sourceEvidence':{'bwiki':bw,'gamewith':gw},'fieldSources':{'element':['bwiki','gamewith'],'statsWithTasu.Lv120':['gamewith']},
            'stats':{},'statsWithTasu':{'Lv120':{'hp':'20000','attack':'30000','speed':'300.01'}},
            'statsWithGauge':{},'pageMetadata':{'入手方法':['ガチャ（限定）']},'abilityRows':{},'issues':['local icon not verified'],
            'image_source':'https://patchwiki.biligame.com/images/gwdz/70px-Q'+str(n)+'.png'}

class Apply(unittest.TestCase):
    def test_reviewed_seed_branch_and_idempotence(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root);old=read(root/'details/0095.json')['characters'][0]
            pre=source(9598,'新規','獣神化前');x=source(9599,'新規 鮮血','獣神化');y=source(9600,'新規 誓い','獣神化')
            m={'characters':[pre,x,y]};bridge={'relationshipIssues':[],'candidateReview':[{'dexNo':9598,'recognitionTargets':[9599,9600],'mappingDecision':'choose_target_review'}]}
            r=apply(root,m,{},bridge,lambda s:s,reviewed_seed=True)
            self.assertEqual(r['added'],[9599,9600])
            manifest=read(root/'manifest.json')
            self.assertEqual(manifest['activeDexNos'],[9597,9599,9600]);self.assertEqual(manifest['missingIcons'],[9599,9600])
            self.assertEqual(manifest['localIcons'],[9597]);self.assertEqual(manifest['dualSourceFrontierFloor'],9597)
            cs=read(root/'classification.json')['characters']
            self.assertEqual(cs[-1]['familyId'],9599);self.assertEqual(cs[-1]['artworkId'],9600)
            self.assertEqual(read(root/'details/0095.json')['characters'][0],old)
            d=read(root/'details/0096.json')['characters'][0]
            self.assertEqual(d['stats'],{});self.assertEqual(d['statsWithTasu']['Lv120']['attack'],'30000')
            self.assertEqual(d['statTotalAvailability']['Lv120'],'directly_reported')
            before=(root/'manifest.json').read_bytes()
            self.assertEqual(apply(root,m,{},bridge,lambda s:s,reviewed_seed=True)['added'],[])
            self.assertEqual(before,(root/'manifest.json').read_bytes())
    def test_unproven_group_never_published(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root)
            r=apply(root,{'characters':[source(9600,'未知','獣神化・改')]},{},{},lambda s:s)
            self.assertEqual(r['added'],[]);self.assertTrue(r['held'])
    def test_explicit_tabs_positive(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root)
            pre=source(9598,'新規','獣神化前');post=source(9599,'新規 勇者','獣神化');rows=[pre,post]
            ext={'formGroups':[{'dexNos':[9598,9599],'source_url':pre['source_url'],'method':'explicit_form_tabs'}],
                 'extracted':{'gamewith':[{'source_url':r['sourceEvidence']['gamewith']} for r in rows]}}
            self.assertEqual(apply(root,{'characters':rows},ext,{},lambda s:s)['added'],[9599])
    def test_complementary_elements_require_explicit_family_and_provenance(self):
        from manual_catalog_apply import groups
        pre=source(9598,'新規','獣神化前');post=source(9599,'新規 勇者','獣神化')
        for r in (pre,post):
            r['identityVerification']='unique_exact_form_and_matching_abilities'
            r['normalizationIssues']={'bwiki':['missing explicit attribute/hit type']}
            r['fieldSources'].update({k:['bwiki','gamewith'] for k in ('race','battleType','rarity','abilityRows.アビリティ')},element=['gamewith'])
            r['abilityRows']={'アビリティ':[{'label':'アビリティ','text':'アンチワープ','abilities':['アンチワープ']}]}
        raw={'characters':[pre,post]}
        ext={'formGroups':[{'dexNos':[9598,9599],'source_url':pre['source_url'],'method':'explicit_form_tabs'}],
                 'extracted':{'gamewith':[{'source_url':r['sourceEvidence']['gamewith']} for r in (pre,post)]}}
        self.assertEqual(groups(raw,ext,{}),[({9598,9599},'explicit_form_tabs')])
        self.assertEqual(groups(raw,{},{}),[])
        post['fieldSources']['race']=['gamewith']
        self.assertEqual(groups(raw,ext,{}),[])
    def test_independent_exact_icon(self):
        from PIL import Image
        from io import BytesIO
        from manual_catalog_apply import exact_gamewith_icon
        buf=BytesIO();Image.new('RGB',(70,70),'red').save(buf,'JPEG')
        class Net:
            def __init__(self):self.calls=[]
            def fetch(self,u):self.calls.append(u);return buf.getvalue()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root)
            pre=source(9598,'新規','獣神化前');post=source(9599,'新規 鮮血','獣神化')
            bridge={'relationshipIssues':[],'candidateReview':[{'dexNo':9598,'recognitionTargets':[9599],'mappingDecision':'single_target_review'}]}
            apply(root,{'characters':[pre,post]},{},bridge,lambda s:s,reviewed_seed=True)
            url='https://img.gamewith.jp/article_tools/monst/gacha/9599.jpg'
            ref={'dexNo':9599,'fullName':post['name'],'formation':post['formation'],'source_url':post['sourceEvidence']['gamewith'],'url':url,'label':post['name']+'アイコン'}
            d=read(root/'details/0095.json')['characters'][-1]
            self.assertIsNone(exact_gamewith_icon(d,[{**ref,'dexNo':9600}]))
            self.assertIsNone(exact_gamewith_icon(d,[{**ref,'url':url.replace('9599','9600')}]))
            self.assertIsNone(exact_gamewith_icon(d,[{**ref,'fullName':'違う'}]))
            state=root/'progress.json'
            write(state.with_name('approved-icon-references.json'),{'references':[ref]})
            net=Net();r=retrieve_icons(root,state,network=net)
            self.assertEqual(net.calls,[url]);self.assertEqual(r['added'],[9599])
            self.assertEqual(read(root/'manifest.json')['missingIcons'],[])
            self.assertTrue((root/'icons/0095/9599.webp').exists())
    def test_reviewed_local_icon_import(self):
        from PIL import Image
        from manual_catalog_apply import install_supplied_icon
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root)
            pre=source(9598,'新規','獣神化前');post=source(9599,'新規 鮮血','獣神化')
            bridge={'relationshipIssues':[],'candidateReview':[{'dexNo':9598,'recognitionTargets':[9599],'mappingDecision':'single_target_review'}]}
            apply(root,{'characters':[pre,post]},{},bridge,lambda s:s,reviewed_seed=True)
            p=root/'reviewed.png';Image.new('RGBA',(70,70),'red').save(p)
            with self.assertRaises(ValueError):install_supplied_icon(root,9599,'違う','獣神化',p)
            self.assertEqual(install_supplied_icon(root,9599,post['name'],post['formation'],p)['added'],[9599])
            self.assertEqual(read(root/'manifest.json')['missingIcons'],[])
            with self.assertRaises(ValueError):install_supplied_icon(root,9599,post['name'],post['formation'],p)
    def test_blocked_image_does_not_contact_other_origins(self):
        from source_access import PolicyStop
        class Net:
            def __init__(self):self.calls=[]
            def fetch(self,u):self.calls.append(u);raise PolicyStop('origin cooldown active')
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);fixture(root)
            pre=source(9598,'新規','獣神化前');post=source(9599,'新規 鮮血','獣神化')
            bridge={'relationshipIssues':[],'candidateReview':[{'dexNo':9598,'recognitionTargets':[9599],'mappingDecision':'single_target_review'}]}
            apply(root,{'characters':[pre,post]},{},bridge,lambda s:s,reviewed_seed=True)
            net=Net();r=retrieve_icons(root,None,network=net)
            self.assertEqual(len(net.calls),1);self.assertFalse(r['added'])
            self.assertEqual(read(root/'manifest.json')['missingIcons'],[9599])
if __name__=='__main__':unittest.main()
