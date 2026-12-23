// node figura.mjs <ada|bruce> <prefisso forma> <out.glb>: corpo, viso di partenza e abiti, senza capelli (generati a parte) e senza colori di pelle (scelti nell'app)
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions'; import { unpartition } from '@gltf-transform/functions'; import draco3d from 'draco3dgltf'; import fs from 'fs';
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco3d.createDecoderModule()});
const [,,base,w,out]=process.argv; const doc=await io.read(`/home/user/lightsimulator/public/_mh/${base}.glb`),root=doc.getRoot();
root.listExtensionsUsed().filter(e=>e.extensionName===KHRDracoMeshCompression.EXTENSION_NAME).forEach(e=>e.dispose());
const f32=f=>{const b=fs.readFileSync(f);return new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength))};
root.listMeshes().find(m=>/Face/.test(m.getName())).listPrimitives().forEach((p,k)=>{for(const [s,x] of [['POSITION','d'],['NORMAL','n']]){const a=p.getAttribute(s),v=Float32Array.from(a.getArray()),d=f32(`${w}-${k}-${x}.bin`);for(let i=0;i<v.length;i++)v[i]+=d[i];p.setAttribute(s,a.clone().setArray(v));}});
for(const m of root.listMeshes()) if(/Eyebrows|^Hair|Beard|Mustache/i.test(m.getName())){root.listNodes().filter(n=>n.getMesh()===m).forEach(n=>n.dispose());m.dispose();}
for(const m of root.listMeshes()) for(const p of m.listPrimitives()) if(/lash/i.test(p.getMaterial()?.getName()||'')) p.dispose();
for(const m of root.listMaterials()) if(/head_shader|Face_Skin|BodySynth|Body_Baked|_Eye[LR]|_eye(Left|Right)/i.test(m.getName())) { m.setBaseColorTexture(null).setBaseColorFactor([1,1,1,1]).setMetallicFactor(0); if(/head_shader|Face_Skin|_Eye[LR]|_eye(Left|Right)/i.test(m.getName())) m.setNormalTexture(null).setMetallicRoughnessTexture(null).setOcclusionTexture(null); if(/_Eye|_eye/.test(m.getName())) m.setRoughnessFactor(.08); else if(!m.getMetallicRoughnessTexture()) m.setRoughnessFactor(.52); }
// ossa: i correttivi e quelle del viso in app non si muovono da soli, quindi il loro peso passa al primo
// osso vero sopra di loro (identico a riposo e in posa). Negli abiti i pesi, esportati tagliati a 4 per
// vertice, erano rumorosi e strappavano la stoffa: si ammorbidiscono lungo la maglia
const MAIN=/^(root|pelvis|spine_0\d|neck_0\d|head|(clavicle|upperarm|lowerarm|hand|thigh|calf|foot|ball)_[lr]|(thumb|index|middle|ring|pinky)_(metacarpal|0\d)_[lr])$/i;
for(const n of root.listNodes()){const sk=n.getSkin(),me=n.getMesh();if(!sk||!me)continue;const J=sk.listJoints(),par=new Map();for(const j of J)for(const c of j.listChildren())par.set(c,j);const idx=new Map(J.map((j,i)=>[j,i]));
 const to=J.map(j=>{let a=j;while(a&&!MAIN.test(a.getName()))a=par.get(a);return idx.get(a||J[0])});
 const cloth=!/Face|Body(Mesh)?$|_body_/i.test(me.getName());
 for(const p of me.listPrimitives()){const ja=p.getAttribute('JOINTS_0'),wa=p.getAttribute('WEIGHTS_0');if(!ja)continue;const N=ja.getCount(),P=p.getAttribute('POSITION');let W=Array.from({length:N},(_,i)=>{const m=new Map(),a=ja.getElement(i,[]),b=wa.getElement(i,[]);a.forEach((q,k)=>{if(b[k]>0)m.set(to[q],(m.get(to[q])||0)+b[k])});return m});
  if(cloth){const weld=new Map(),id=[];for(let i=0;i<N;i++){const k=P.getElement(i,[]).map(v=>Math.round(v*1e4)).join();if(!weld.has(k))weld.set(k,weld.size);id.push(weld.get(k))}
   const nb=Array.from({length:weld.size},()=>new Set()),I=p.getIndices();for(let t=0;t<I.getCount();t+=3){const a=[0,1,2].map(k=>id[I.getScalar(t+k)]);for(const x of a)for(const y of a)if(x!==y)nb[x].add(y)}
   let U=Array.from({length:weld.size});id.forEach((q,i)=>U[q]??=W[i]);
   for(let it=0;it<(base==='bruce'?14:2);it++)U=U.map((m,i)=>{const o=new Map();for(const [k,v] of m)o.set(k,v*.5);const f=.5/Math.max(1,nb[i].size);for(const j of nb[i])for(const [k,v] of U[j])o.set(k,(o.get(k)||0)+v*f);return o});
   W=id.map(q=>U[q]);}
  const j2=new Uint16Array(N*4),w2=new Float32Array(N*4);W.forEach((m,i)=>{const e=[...m].sort((a,b)=>b[1]-a[1]).slice(0,4),s=e.reduce((a,b)=>a+b[1],0)||1;e.forEach(([k,v],x)=>{j2[i*4+x]=k;w2[i*4+x]=v/s})});
  p.setAttribute('JOINTS_0',doc.createAccessor().setType('VEC4').setArray(j2).setBuffer(root.listBuffers()[0])).setAttribute('WEIGHTS_0',doc.createAccessor().setType('VEC4').setArray(w2).setBuffer(root.listBuffers()[0]));}
 // via le ossa rimaste senza peso
 const ib=sk.getInverseBindMatrices(),keep=J.map((j,i)=>MAIN.test(j.getName())||i===0),map=new Map();const nI=[];J.forEach((j,i)=>{if(keep[i]){map.set(i,map.size);nI.push(...ib.getElement(i,[]))}});
 for(const p of me.listPrimitives()){const a=p.getAttribute('JOINTS_0');if(!a)continue;const r=a.getArray(),wv=p.getAttribute('WEIGHTS_0').getArray();for(let i=0;i<r.length;i++)r[i]=wv[i]?map.get(r[i]):0;a.setArray(r)}
 J.forEach((j,i)=>{if(!keep[i])sk.removeJoint(j)});sk.setInverseBindMatrices(doc.createAccessor().setType('MAT4').setArray(new Float32Array(nI)).setBuffer(root.listBuffers()[0]));
 J.forEach((j,i)=>{if(!keep[i]&&!j.isDisposed()){for(const c of j.listChildren())if(!c.isDisposed()&&MAIN.test(c.getName()))console.log('attenzione',j.getName(),c.getName());}});J.forEach((j,i)=>{if(!keep[i])j.dispose()});
}
await doc.transform(unpartition()); await io.write(out,doc);
