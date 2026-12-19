const {chromium,webkit}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const manifest=require('../catalog/terminal-candidate/manifest.json');
const active=manifest.activeDexNos.slice().sort((a,b)=>b-a);
const additions=manifest.additions.filter(a=>active.includes(a.dexNo)&&['new_character','higher_stage','dual_source_character'].includes(a.kind)).sort((a,b)=>b.dexNo-a.dexNo).slice(0,12);
const total=active.length+manifest.historicalDexNos.length;
(async()=>{for(const engine of [chromium,webkit]){
 const browser=await engine.launch();
 try{
  const page=await browser.newPage({viewport:{width:440,height:956}});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.route('https://accounts.google.com/**',r=>r.abort());
  await page.route('https://game.technophere.com/**',r=>r.abort());
  await page.route('https://mainnkrafuto-dev.github.io/nuvell/catalog/**',r=>{
   const relative=new URL(r.request().url()).pathname.split('/catalog/')[1];
   if(r.request().resourceType()==='image')return r.abort();
   const p=path.join(__dirname,'../catalog',relative);
   if(!relative.endsWith('.json')||!fs.existsSync(p))return r.fulfill({status:404,body:'not found'});
   return r.fulfill({contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:fs.readFileSync(p)});
  });
  await page.goto('http://127.0.0.1:8765/');
  await page.waitForFunction(n=>window.nuvellCatalogAudit?.().total===n,total);
  await page.locator('#filters button').filter({hasText:'全キャラ'}).click();
  if(await page.locator('#rarityToggle').isChecked())await page.locator('#rarityToggle').uncheck();
  await page.locator('#sort').selectOption('n');
  if(await page.locator('#direction').getAttribute('value')!=='d')await page.locator('#direction').click();
  await page.evaluate(()=>window.scrollTo(0,0));
  await page.waitForFunction(n=>Number(document.querySelector('#grid .tile')?.dataset.dex)===n,active[0]);
  const q=page.locator('#q');
  for(const a of additions){
   const tile=page.locator('.tile[data-dex="'+a.dexNo+'"]');
   for(const query of [String(a.dexNo),a.displayName]){
    await q.fill(query);await tile.waitFor({state:'visible'});
    assert.equal(await tile.getAttribute('aria-label'),a.displayName);
   }
   const detail=await page.evaluate(n=>NuvellDetails.get(n),a.dexNo);
   assert.equal(detail.dexNo,a.dexNo);
   assert.equal(detail.fullName,a.fullName);
   if(!(manifest.missingIcons||[]).includes(a.dexNo))assert(await tile.locator('img').first().evaluate(async el=>{await el.decode();return el.naturalWidth>0}));
  }
  await q.fill('');await page.evaluate(()=>window.scrollTo(0,0));
  await page.waitForFunction(n=>Number(document.querySelector('#grid .tile')?.dataset.dex)===n,active[0]);
  assert.deepEqual(errors,[]);
  console.log(engine.name()+': newest dex '+active[0]+', searched and decoded '+additions.map(x=>x.dexNo).join(', ')+' PASS');
 }finally{await browser.close()}
}})().catch(e=>{console.error(e);process.exitCode=1});
