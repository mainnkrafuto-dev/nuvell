// Production module regression tests. No real user storage or network.
import {readFileSync} from 'node:fs';
import {runInThisContext} from 'node:vm';
async function run(read,load,log){
load(read("storage-idb.js"),"storage-idb.js");globalThis.NuvellProductionStorage=NuvellStorageAdapter.create("nuvell-storage-v1");
for(const n of ["search.js","individuals.js","storage-migration.js","storage-queue.js","storage-startup.js","storage-box-delta.js","storage-fruit-delta.js","storage-undo-delta.js","storage-recovery.js","team-attack.js"])load(read(n),n);
const {NuvellIndividuals:I,NuvellProductionMigration:M,NuvellProductionStartup:S,NuvellWriteQueue:Q,NuvellBoxDelta:B,NuvellFruitDelta:F,NuvellUndoDelta:U,NuvellStorageRecovery:R,NuvellTeamAttack:T}=globalThis;
const clone=x=>JSON.parse(JSON.stringify(x)),eq=M.equal,A=(v,m="assertion failed")=>{if(!v)throw Error(m)};
async function reject(fn){let failed=false;try{await fn()}catch(e){failed=true}A(failed,"expected rejection")}
const legacy=()=>({schema:2,accounts:["全アカ","A","B"],ids:["all","a","b"],colors:["","red","blue"],owned:{"a:100":2,"b:100":1,"a:101":1}}),fresh=()=>I.migrate(legacy());
const withFruit=()=>{let s=fresh();Object.assign(s.individuals["legacy:a:100:1"],{slotCount:3,fruits:[{fruitId:"same_atk",grade:"L"},null,null],goals:[null,null,null],tags:["keep"]});return s};
const storage=raw=>{let m=new Map();if(raw!==undefined)m.set("nuvell-state-v2",raw);return{getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,String(v))}};
// In-memory test double for coordinator contracts, not a browser IndexedDB test.
function db(initial=null){let row=clone(initial);return{read:async()=>clone(row),replace:async(s,rev=null)=>{A((row?.revision??null)===rev,"revision");row={...clone(s),revision:(rev??0)+1};return row.revision},patch:async({expectedRevision,put=[],remove=[],metadata={}})=>{A(row?.revision===expectedRevision,"revision");row={...apply(row,{put,remove,metadata}),revision:expectedRevision+1};return row.revision}}}
function apply(s,p){let n=clone(s);for(const id of p.remove||[])delete n.individuals[id];for(const x of p.put||[])n.individuals[x.id]=clone(x);return{...n,...clone(p.metadata||{})}}
const tests=[
["shared search: kanji, kana, readings, alpha and dex numbers",()=>{const h=read("index.html"),{normalize:searchNorm,matches:searchName}=NuvellSearch;const c={name:"伊能忠敬",reading:"いのうただたか",dexNo:1234},a={name:"テストα",dexNo:5678};for(const q of ["伊能","いのう","イノウ","ｲﾉｳ","1234"])A(searchName(c,searchNorm(q)),q);for(const q of ["テストα","てすとアルファ","ﾃｽﾄα"])A(searchName(a,searchNorm(q)),q);A(!searchName(c,searchNorm("無関係")));const f=read("fruit-workspace-c9.js");A(h.includes("matchesCharacter(x,q)")&&f.includes("bridge.matchesCharacter(x,q)")&&!f.includes("x.name.toLowerCase().includes(query.toLowerCase())"))}],
["production JavaScript syntax and script references",()=>{let h=read("index.html");for(const m of h.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)){let s=m[1].match(/\bsrc=["']\.\/([^"'?]+)(?:\?[^"']*)?["']/);if(s)new Function(read(s[1]));else if(!/\bsrc=/.test(m[1]))new Function(m[2])}new Function(read("team-attack-worker.js"));A(h.includes("nuvell-storage-v1")&&!h.includes("nuvell-preview-state-v2"))}],
["schema 2 migration and account isolation",()=>{let old=legacy(),s=I.migrate(old);A(s.schema===3&&eq(s.owned,old.owned)&&Object.keys(s.individuals).length===4&&old.schema===2&&I.assertState(s))}],
["invalid inventory rejected",async()=>{let s=legacy();s.owned["all:100"]=1;await reject(()=>I.migrate(s));s=fresh();s.owned["a:100"]=99;await reject(()=>I.assertState(s))}],
["slot defaults",()=>A(I.defaultSlots("進化","gacha")===1&&I.defaultSlots("神化","other")===0&&I.defaultSlots("真獣神化","other")===2)],
["BOX add and undo",()=>{let s=fresh(),o=B.build({...s,accountId:"a",dexNo:100,delta:1,newId:"new"}),n=apply(s,o.patch);A(n.owned["a:100"]===3&&n.owned["b:100"]===1&&eq(apply(n,U.undo({...n,entry:o.undo}).patch),s))}],
["explicit removal protects fruit data and undo restores it",async()=>{let s=withFruit();await reject(()=>B.build({...s,accountId:"a",dexNo:100,delta:-1}));let o=B.build({...s,accountId:"a",dexNo:100,delta:-1,removeId:"legacy:a:100:1"}),n=apply(s,o.patch);A(eq(apply(n,U.undo({...n,entry:o.undo}).patch),s))}],
["account reset and undo preserve other accounts",()=>{let s=withFruit(),o=U.reset({...s,accountId:"a"}),n=apply(s,o.patch);A(Object.keys(n.individuals).length===1&&n.owned["b:100"]===1&&eq(apply(n,U.undo({...n,entry:o.undo}).patch),s))}],
["fruit identity, slot validation and stale draft",async()=>{let s=withFruit(),original=s.individuals["legacy:a:100:1"],draft=clone(original);draft.fruits[0].grade="EL";let o=F.build({...s,original,draft});A(o.next.fruits[0].grade==="EL"&&original.fruits[0].grade==="L");await reject(()=>F.build({...s,original:clone(original),draft}));await reject(()=>F.build({...s,original,draft:{...draft,slotCount:1}}));await reject(()=>F.build({...s,original,draft:{...draft,accountId:"b"}}))}],
["four-member goals preserve fruit and tags",()=>{let s=withFruit(),entries=Object.values(s.individuals).map(original=>({original,capacity:3,goals:[null,null,null]})),o=F.buildGoals({...s,entries});A(o.patch.put.length===4&&o.patch.put.every(x=>x.goalCompleteLayout)&&eq(o.patch.put[0].fruits,entries[0].original.fruits)&&eq(o.patch.put[0].tags,entries[0].original.tags))}],
["migration preserves source and refuses differing database",async()=>{let raw=JSON.stringify(withFruit()),st=storage(raw),d=db();A((await M.migrate({storage:st,db:d})).status==="verified"&&st.getItem("nuvell-state-v2")===raw);A((await M.migrate({storage:st,db:d})).status==="already-migrated");st.setItem("nuvell-state-v2",JSON.stringify(fresh()));await reject(()=>M.migrate({storage:st,db:d}));A((await d.read()).individuals["legacy:a:100:1"].tags[0]==="keep")}],
["missing and broken migration sources rejected",async()=>{let d=db();await reject(()=>M.migrate({storage:storage(),db:d}));await reject(()=>M.migrate({storage:storage("{broken"),db:d}));A(await d.read()===null)}],
["migration source change detected; both copies retained",async()=>{let raw=JSON.stringify(fresh()),st=storage(raw),d=db(),wrapped={read:d.read,replace:async(...args)=>{let rev=await d.replace(...args);st.setItem("nuvell-state-v2","changed");return rev}};await reject(()=>M.migrate({storage:st,db:wrapped}));A(st.getItem("nuvell-state-v2")==="changed"&&await d.read())}],
["startup activation and missing database refusal",async()=>{let st=storage(JSON.stringify(legacy())),d=db(),x=await S.start({storage:st,db:d});A(x.queue.status().revision===1&&eq(x.state,fresh())&&st.getItem("nuvell-idb-active-v1")==="1");await reject(()=>S.start({storage:st,db:db()}));A((await S.start({storage:st,db:d})).queue.status().revision===1)}],
["queue serializes revisions and snapshots input",async()=>{let d=db({...fresh(),revision:1}),q=Q.create(d,1),c={metadata:{teamPresets:[{name:"A"}]}};let p=q.patch(c);c.metadata.teamPresets[0].name="B";await Promise.all([p,q.patch({metadata:{marker:"second"}})]);A(await q.flush()===3);let row=await d.read();A(row.teamPresets[0].name==="A"&&row.marker==="second"&&q.status().pending===0)}],
["failed queue stops writes and recovery restores committed state",async()=>{let d=db({...withFruit(),revision:2}),q=Q.create(d,1);await reject(()=>q.patch({metadata:{marker:"bad"}}));await reject(()=>q.patch({metadata:{marker:"later"}}));let freeze=0,restore=0,r=R.create({db:d,queue:q,onFreeze:()=>freeze++,onRestore:async()=>restore++}),p=r.recover();A(p===r.recover());let x=await p;A(freeze===1&&restore===1&&x.revision===2&&!x.state.marker);await x.queue.patch({metadata:{marker:"good"}});A((await d.read()).marker==="good")}],
["attack calculation, EL upgrade and arrangement",()=>{let master=JSON.parse(read("catalog/fruits.json")),team=Object.values(withFruit().individuals).map(x=>({...x,capacity:3,race:"妖精",shot:"反射",battleType:"バランス"})),meta=master.fruits.find(f=>f.id==="same_atk"),l=meta.effects.L.atk,el=meta.effects.EL.atk,z=[0,0,0,0];A(T.calculate(team,master).every(v=>v.total===l&&!v.warnings.length));let o=T.optimize(team,master,Array(4).fill(el),z);A(o.status==="ok"&&o.changes.length===1&&T.rearrange(team,master,Array(4).fill(l),z).status==="ok")}]
];
let failures=0;for(const [name,fn] of tests){try{await fn();log("PASS "+name)}catch(e){failures++;log("FAIL "+name+": "+e.message)}}log((tests.length-failures)+"/"+tests.length+" passed");if(failures)throw Error(failures+" regression tests failed");
}
await run(name=>readFileSync(new URL('../'+name,import.meta.url),'utf8'),(source,name)=>runInThisContext(source,{filename:name}),console.log);

// The real production adapter runs in an isolated browser, not a copied implementation.
async function browserRegression(){
 const {chromium}=await import('playwright');
 const browser=await chromium.launch({channel:'chrome',headless:true});
 const read=name=>readFileSync(new URL('../'+name,import.meta.url),'utf8');
 try{
  const context=await browser.newContext({serviceWorkers:'block'});
  try{
   await context.route('**/*',r=>r.request().url()==='http://nuvell-test.invalid/'?r.fulfill({contentType:'text/html',body:'<!doctype html><title>Isolated tests</title>'}):r.abort());
   const page=await context.newPage();
   await page.goto('http://nuvell-test.invalid/');
   await page.addScriptTag({content:read('individuals.js')});
   await page.addScriptTag({content:read('storage-idb.js')});
   await page.addScriptTag({content:"globalThis.NuvellProductionStorage=NuvellStorageAdapter.create('nuvell-storage-v1');globalThis.NuvellPreviewStorage=NuvellStorageAdapter.create('nuvell-preview-storage-v1');"});
   for(const name of ['storage-migration.js','storage-queue.js','storage-startup.js','storage-box-delta.js','storage-fruit-delta.js','storage-undo-delta.js','storage-recovery.js'])await page.addScriptTag({content:read(name)});
   const result=await page.evaluate(async()=>{
    const {NuvellIndividuals:I,NuvellProductionStorage:D,NuvellProductionMigration:M,NuvellProductionStartup:S,NuvellWriteQueue:Q,NuvellStorageRecovery:R}=globalThis;
    const A=(v,m='assertion failed')=>{if(!v)throw Error(m)},eq=M.equal,results=[];
    async function test(name,fn){try{const detail=await fn();results.push({name,ok:true,detail})}catch(e){results.push({name,ok:false,error:String(e.message||e)})}}
    async function rejects(fn){let failed=false;try{await fn()}catch(e){failed=true}A(failed,'expected rejection')}
    const legacy=n=>({schema:2,accounts:['全アカ','A','B'],ids:['all','a','b'],colors:['','red','blue'],owned:Object.fromEntries(Array.from({length:n},(_,i)=>[(i%2?'a':'b')+':'+(100+i),1]))});
    const source=I.migrate(legacy(4)),first=Object.values(source.individuals)[0];Object.assign(first,{slotCount:3,fruits:[{fruitId:'same_atk',grade:'L'},null,null],goals:[{fruitId:'same_atk',grade:'EL'},null,null],tags:['keep']});
    const raw=JSON.stringify(source),key='nuvell-state-v2',mark='nuvell-idb-active-v1',payload=({revision,...state})=>state;
    await test('IndexedDB empty state and activation',async()=>{A(await D.read()===null);localStorage.setItem(key,raw);const x=await S.start();A(x.queue.status().revision===1&&eq(x.state,source));A(localStorage.getItem(mark)==='1'&&localStorage.getItem(key)===raw)});
    await test('production and preview database isolation',async()=>{const P=globalThis.NuvellPreviewStorage,PS=globalThis.NuvellPreviewStartup;A(await P.read()===null);const p=I.migrate(legacy(2));localStorage.setItem('nuvell-preview-state-v2',JSON.stringify(p));const x=await PS.start();A(eq(x.state,p)&&eq(payload(await D.read()),source)&&localStorage.getItem('nuvell-preview-idb-active-v1')==='1');await P.patch({expectedRevision:1,metadata:{previewOnly:true}});A(!(await D.read()).previewOnly&&eq(payload(await D.read()),source))});
    await test('IndexedDB committed payload and repeated startup',async()=>{const row=await D.read();A(row.revision===1&&eq(payload(row),source));const x=await S.start();A(eq(x.state,source));A((await M.migrate()).status==='already-migrated')});
    await test('IndexedDB stale revision and transaction rollback',async()=>{const before=await D.read();await rejects(()=>D.patch({expectedRevision:0,remove:[first.id]}));A(eq(await D.read(),before));await rejects(()=>D.patch({expectedRevision:before.revision,remove:[first.id],put:[{id:'invalid',value:()=>{}}]}));A(eq(await D.read(),before))});
    await test('IndexedDB competing writes accept exactly one revision',async()=>{const before=await D.read(),race=await Promise.allSettled([D.patch({expectedRevision:before.revision,metadata:{marker:'a'}}),D.patch({expectedRevision:before.revision,metadata:{marker:'b'}})]);A(race.filter(x=>x.status==='fulfilled').length===1);const after=await D.read();A(after.revision===before.revision+1&&eq(after.individuals,before.individuals))});
    await test('IndexedDB queue failure and committed-state recovery',async()=>{const before=await D.read(),q=Q.create(D,before.revision-1);await rejects(()=>q.patch({metadata:{marker:'stale'}}));await rejects(()=>q.patch({metadata:{marker:'later'}}));let freeze=0,restore=0;const r=R.create({db:D,queue:q,onFreeze:()=>freeze++,onRestore:()=>restore++});const recovered=await r.recover();A(freeze===1&&restore===1&&eq(recovered.state,payload(before)));await recovered.queue.patch({metadata:{marker:'recovered'}});A((await D.read()).marker==='recovered')});
    for(const n of [1000,5000,10000])await test('IndexedDB '+n+' individuals: full and delta save',async()=>{const before=await D.read(),state=I.migrate(legacy(n)),t=performance.now(),rev=await D.replace(state,before.revision),write=performance.now()-t;const t2=performance.now(),row=await D.read(),readMs=performance.now()-t2;A(row.revision===rev&&eq(payload(row),state));const x=Object.values(state.individuals)[0],next={...x,tags:['updated']},t3=performance.now();const nextRev=await D.patch({expectedRevision:rev,put:[next]}),delta=performance.now()-t3;const after=await D.read();A(after.revision===nextRev&&after.individuals[x.id].tags[0]==='updated'&&Object.keys(after.individuals).length===n&&I.assertState(payload(after)));return [write,readMs,delta].map(v=>v.toFixed(1)).join(' / ')+' ms (write / read / delta)'});
    return results;
   });
   for(const x of result)console.log((x.ok?'PASS ':'FAIL ')+x.name+(x.detail?' '+x.detail:'')+(x.error?': '+x.error:''));
   console.log(result.filter(x=>x.ok).length+'/'+result.length+' browser tests passed');
   if(result.some(x=>!x.ok))throw Error('Browser IndexedDB regression failed');
  }finally{await context.close()}
 }finally{await browser.close()}
}
if(process.argv.includes('--browser'))await browserRegression();
