/* Validate and stage an expanded catalog without changing persisted ownership. */
(function(root){'use strict';
function stage(base,master,manifest){
 const fail=reason=>({ok:false,reason});
 if(!Array.isArray(base)||!master||master.schema!==1||!Array.isArray(master.characters)||manifest?.schema!==1||!Array.isArray(manifest.activeDexNos)||!Array.isArray(manifest.historicalDexNos)||!Array.isArray(manifest.additions))return fail('missing catalog');
 if(base.some(c=>!c||!Number.isSafeInteger(Number(c.dexNo)))||master.characters.some(c=>!c||!Number.isSafeInteger(c.dexNo))||manifest.additions.some(c=>!c||!Number.isSafeInteger(c.dexNo)))return fail('invalid identity');
 const index=new Map(base.map(c=>[Number(c.dexNo),c]));
 const rows=new Map(master.characters.map(c=>[c.dexNo,c]));
 const active=new Set(manifest.activeDexNos),historical=new Set(manifest.historicalDexNos),additions=new Map(manifest.additions.map(c=>[c.dexNo,c]));
 if(index.size!==base.length||rows.size!==master.characters.length||active.size!==manifest.activeDexNos.length||historical.size!==manifest.historicalDexNos.length||additions.size!==manifest.additions.length)return fail('duplicate dex');
 if([...active].some(n=>historical.has(n))||rows.size!==active.size+historical.size||[...active,...historical].some(n=>!rows.has(n))||[...index.keys()].some(n=>!rows.has(n)))return fail('inconsistent dex sets');
 if([...additions].some(([n,c])=>index.has(n)||(!active.has(n)&&!historical.has(n))||!rows.has(n)||!c.displayName||!c.fullName||c.fullName!==rows.get(n).fullName))return fail('invalid addition');
 if(rows.size!==index.size+additions.size)return fail('unexpected dex');
 if([...rows.keys()].some(n=>!index.has(n)&&!additions.has(n)))return fail('unexpected master record');
 const retired=manifest.retiredTo||{};
 if(Object.keys(retired).length!==historical.size||[...historical].some(n=>!rows.has(n)||!active.has(retired[n])))return fail('invalid retirement');
 if(manifest.localIcons!==undefined&&!Array.isArray(manifest.localIcons))return fail('invalid local icon list');
 if((manifest.provisionalDexNos!==undefined&&!Array.isArray(manifest.provisionalDexNos))||(manifest.missingIcons!==undefined&&!Array.isArray(manifest.missingIcons)))return fail('invalid provisional lists');
 const provisional=new Set(manifest.provisionalDexNos||[]),missingIcons=new Set(manifest.missingIcons||[]);
 if(provisional.size!==(manifest.provisionalDexNos||[]).length||missingIcons.size!==(manifest.missingIcons||[]).length||[...provisional].some(n=>!additions.has(n))||[...missingIcons].some(n=>!provisional.has(n))||master.characters.some(c=>(c.provisional===true)!==provisional.has(c.dexNo)))return fail('invalid provisional records');
 const local=new Set(manifest.localIcons||[]);
 if(manifest.localIcons!==undefined&&(local.size!==manifest.localIcons.length||local.size+missingIcons.size!==rows.size||[...local].some(n=>!rows.has(n)||missingIcons.has(n))))return fail('invalid local icon coverage');
 const result=base.map(c=>({...c,historical:historical.has(Number(c.dexNo))}));
 for(const [n,a] of additions){
  const row=rows.get(n),peer=a.existingDexNos?.some(p=>p!==n&&(index.has(p)||additions.has(p)));
  const fresh=a.kind==='new_character'&&a.displayNameStatus==='automatic_listing'&&Array.isArray(a.existingDexNos)&&a.existingDexNos.length===0&&Array.isArray(a.successorOf)&&a.successorOf.length===0&&typeof a.sourcePage==='string'&&/^https:\/\/game\.technophere\.com\/monst\/char\/\d+\/$/.test(a.sourcePage);
  const manual=a.kind==='manual_character'&&a.provenance==='user_confirmed_game_screenshot'&&a.displayNameStatus==='user_confirmed'&&a.sourcePage===null&&Array.isArray(a.existingDexNos)&&a.existingDexNos.length===0&&Array.isArray(a.successorOf)&&a.successorOf.length===0&&local.has(n);
  const sourceURL=(v,host,path)=>{try{const u=new URL(v);return u.protocol==='https:'&&u.hostname===host&&!u.port&&!u.username&&!u.password&&!u.search&&!u.hash&&path.test(u.pathname)}catch{return false}};
  const existing=a.existingDexNos,successors=a.successorOf;
  const legacyLinks=Array.isArray(existing)&&Array.isArray(successors)&&existing.length===successors.length&&existing.every(p=>p!==n&&rows.has(p)&&successors.includes(p));
  const reviewedLinks=()=>{
   if(!Array.isArray(existing)||!Array.isArray(successors)||new Set(existing).size!==existing.length||new Set(successors).size!==successors.length)return false;
   if(a.artOf!=null){
    const other=rows.get(a.artOf);
    return !successors.length&&existing.length===1&&existing[0]===a.artOf&&a.artOf!==n&&other?.element===row.element&&other.formation===row.formation;
   }
   const target=historical.has(n)?retired[n]:n;
   return existing.length===successors.length&&existing.every(p=>p!==n&&historical.has(p)&&retired[p]===target&&successors.includes(p));
  };
  const dual=a.kind==='dual_source_character'&&a.provenance==='dual_source'&&a.displayNameStatus==='dual_source'&&['explicit_form_tabs','reviewed_branch_evidence','single_form_both_sources','reviewed_catalog_entry'].includes(a.familyEvidence)&&a.sourcePage===a.sourceEvidence?.bwiki&&sourceURL(a.sourceEvidence?.bwiki,'wiki.biligame.com',/^\/gwdz\/.+/)&&sourceURL(a.sourceEvidence?.gamewith,'xn--eckwa2aa3a9c8j8bve9d.gamewith.jp',/^\/article\/show\/\d+\/?$/)&&(a.familyEvidence==='reviewed_catalog_entry'?reviewedLinks():legacyLinks)&&(local.has(n)||missingIcons.has(n));
  if(!peer&&!fresh&&!manual&&!dual)return fail('missing source peer');
  if(a.kind==='dual_source_character'&&!dual)return fail('invalid dual source record');
  const acquisition=a.acquisition||[];
  const gacha=acquisition.some(v=>typeof v==='string'&&v.startsWith('ガチャ'));
  const subtype=acquisition.includes('ガチャ（恒常）')?'regular':acquisition.includes('ガチャ（限定）')?'limited':gacha?'seasonal':null;
  result.push({dexNo:n,name:a.displayName,originalName:a.displayName,reading:row.displayNameReading,element:row.element,formation:row.formation,race:row.race,shot:row.shot,battleType:row.battleType,rarity:row.rarity,provisional:provisional.has(n),image_source:missingIcons.has(n)?'':(manual||dual)?new URL('./catalog/terminal-candidate/icons/'+String(Math.floor(n/100)).padStart(4,'0')+'/'+n+'.webp',root.location?.href||'https://mainnkrafuto-dev.github.io/nuvell-preview/').href:'https://game.technophere.com/monst/wp-content/uploads/monst-lab/icon/'+n+'.webp',category:!acquisition.length&&provisional.has(n)?'unknown':gacha?'gacha':'other',subtype:gacha?subtype:null,acquisition:!acquisition.length&&provisional.has(n)?'unknown':gacha?(subtype==='regular'?'permanent':subtype==='limited'?'limited':subtype==='seasonal'?'seasonal':'gacha'):'other',historical:historical.has(n)});
 }
 for(const c of result){const row=rows.get(Number(c.dexNo));if(row.displayName)c.name=row.displayName;if(row.displayNameReading)c.reading=row.displayNameReading;if(local.has(Number(c.dexNo)))c.icon=new URL('./catalog/terminal-candidate/icons/'+String(Math.floor(Number(c.dexNo)/100)).padStart(4,'0')+'/'+c.dexNo+'.webp',root.location?.href||'https://mainnkrafuto-dev.github.io/nuvell-preview/').href}
 const check=root.NuvellSearch.applyMaster(result,master);
 return check.ok?{ok:true,characters:result,activeCount:active.size,historicalCount:historical.size,retiredTo:{...retired}}:fail(check.reason);
}
function classify(base,classification){
 const fail=reason=>({ok:false,reason});
 if(!Array.isArray(base)||classification?.schema!==1||!Array.isArray(classification.characters)||!Array.isArray(classification.review)||classification.review.length)return fail('classification unavailable or unresolved');
 const rows=new Map(classification.characters.map(c=>[c?.dexNo,c]));
 const ids=new Set(base.map(c=>Number(c.dexNo))),provisional=new Set(base.filter(c=>c.provisional===true).map(c=>Number(c.dexNo)));
 if(rows.size!==classification.characters.length||rows.size!==ids.size||base.length!==ids.size)return fail('classification coverage');
 for(const n of ids){const r=rows.get(n);if(!r||!ids.has(r.familyId)||!ids.has(r.artworkId)||(!(provisional.has(n)&&r.rarity===null)&&(!Number.isInteger(r.rarity)||r.rarity<1||r.rarity>6))||!Array.isArray(r.sourceAcquisition)||r.sourceAcquisition.some(x=>typeof x!=='string')||(r.displayNameOverride!==null&&typeof r.displayNameOverride!=='string'))return fail('invalid classification '+n);if(rows.get(r.familyId)?.familyId!==r.familyId||rows.get(r.artworkId)?.artworkId!==r.artworkId||rows.get(r.artworkId)?.familyId!==r.familyId)return fail('inconsistent group '+n)}
 const family=new Map(),artwork=new Map();
 const characters=base.map(c=>{const r=rows.get(Number(c.dexNo));family.set(c.dexNo,r.familyId);artwork.set(c.dexNo,r.artworkId);return {...c,name:String(r.displayNameOverride||c.name).replace(/[（(]通常[）)]/g,''),rarity:r.rarity,familyId:r.familyId,artworkId:r.artworkId,sourceAcquisition:r.sourceAcquisition.slice(),actualAcquisition:r.actualAcquisition,series:r.series||c.subtype||null,...(r.series?{subtype:r.series}:{})}});
 return {ok:true,characters,family,artwork};
}
function migrateOwnedSuccessors(state,retiredTo){
 if(!retiredTo||!Object.keys(retiredTo).length)return state;
 const owned={...state.owned};
 let changed=false;
 for(const [key,count] of Object.entries(state.owned)){
  const split=key.lastIndexOf(':');
  const successor=retiredTo[key.slice(split+1)];
  if(!count||!Number.isSafeInteger(successor))continue;
  const nextKey=key.slice(0,split+1)+successor;
  const nextCount=(owned[nextKey]||0)+count;
  if(!Number.isSafeInteger(nextCount))throw new Error('Invalid merged owned count');
  owned[nextKey]=nextCount;
  delete owned[key];
  changed=true;
 }
 if(!changed)return state;
 const individuals=Object.fromEntries(Object.entries(state.individuals).map(([id,item])=>{
  const successor=retiredTo[item.dexNo];
  return [id,Number.isSafeInteger(successor)?{...item,dexNo:successor}:item];
 }));
 return {...state,owned,individuals};
}
root.NuvellTerminalCatalog=Object.freeze({stage,classify,migrateOwnedSuccessors});
})(globalThis);
