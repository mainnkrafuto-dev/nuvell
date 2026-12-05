// Foundation F6: read-only parity gate for two local checkouts.
// Usage: node scripts/check_environment_parity.mjs <production-dir> <preview-dir>
// Compare runtime JS exactly (including script order and cache versions).
// Do not copy index.html, catalogs, or storage: those have intentional environment differences.
// No network, user storage, dependencies, or Git writes.
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
function inspectPair(readProd,readPreview){
  const errors=[],shared=[];
  const p=readProd('index.html'),t=readPreview('index.html');
  const refs=s=>Array.from(s.matchAll(/<script\b[^>]*\bsrc=["'](\.\/[^"']+\.js(?:\?[^"']*)?)["']/g),m=>m[1]);
  const a=refs(p),b=refs(t);
  if(!a.length||JSON.stringify(a)!==JSON.stringify(b))errors.push('Local script references/order/cache versions differ');
  for(const ref of new Set([...a,...b])){
    const name=ref.slice(2).split('?')[0];
    if(!/^[a-zA-Z0-9_-]+\.js$/.test(name)){errors.push('Unexpected script path: '+name);continue}
    if(shared.includes(name))continue;
    shared.push(name);
    try{if(readProd(name)!==readPreview(name))errors.push('Shared script differs: '+name)}catch(e){errors.push('Cannot read '+name+': '+e.message)}
  }
  const ns=[['nuvell-storage-v1','nuvell-preview-storage-v1'],['nuvell-state-v2','nuvell-preview-state-v2'],['nuvell-idb-active-v1','nuvell-preview-idb-active-v1'],['nuvell-data.json','nuvell-preview-data.json']];
  const contains=(s,k)=>s.includes("'"+k+"'")||s.includes('"'+k+'"');
  for(const [x,y] of ns){
    if(!contains(p,x)||contains(p,y))errors.push('Production namespace mismatch: '+x);
    if(!contains(t,y)||contains(t,x))errors.push('Preview namespace mismatch: '+y);
  }
  return {shared,errors};
}
const [prod,preview,...extra]=process.argv.slice(2);
if(!prod||!preview||extra.length||resolve(prod)===resolve(preview)){
  console.error('Usage: node scripts/check_environment_parity.mjs <production-dir> <preview-dir>');
  process.exitCode=2;
}else{
  const read=root=>path=>readFileSync(resolve(root,path),'utf8');
  try{
    const {shared,errors}=inspectPair(read(prod),read(preview));
    if(errors.length){for(const error of errors)console.error('FAIL '+error);process.exitCode=1}
    else console.log('PASS '+shared.length+' shared scripts and environment namespaces');
  }catch(error){console.error('FAIL '+error.message);process.exitCode=1}
}
