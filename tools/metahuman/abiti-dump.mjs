// node abiti-dump.mjs: abiti e corpo intero dei tre MetaHuman come numeri grezzi per garments.py
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions'; import draco3d from 'draco3dgltf'; import fs from 'fs';
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco3d.createDecoderModule()});
const O='/tmp/work/ab/'; fs.mkdirSync(O,{recursive:true}); const w=(f,a)=>fs.writeFileSync(O+f,Buffer.from(a.buffer,a.byteOffset,a.byteLength));
for(const base of ['ada','bo','bruce']){const doc=await io.read(`/home/user/lightsimulator/public/_mh/${base}.glb`),root=doc.getRoot(); const meta={bones:{},parts:[]};
const MAIN=/^(root|pelvis|spine_0\d|neck_0\d|head|(clavicle|upperarm|lowerarm|hand|thigh|calf|foot|ball)_[lr]|(thumb|index|middle|ring|pinky)_(metacarpal|0\d)_[lr])$/i;
for(const n of root.listNodes()){const sk=n.getSkin(),me=n.getMesh();if(!sk||!me||/Face|Hair|Eyebrow|Beard|Must/i.test(me.getName()))continue;const J=sk.listJoints(),par=new Map();for(const j of J)for(const c of j.listChildren())par.set(c,j);const idx=new Map(J.map((j,i)=>[j,i]));
 const to=J.map(j=>{let a=j;while(a&&!MAIN.test(a.getName()))a=par.get(a);return idx.get(a||J[0])});
 const cloth=!/Face|Body(Mesh)?$|_body_/i.test(me.getName());
 for(const p of me.listPrimitives()){const ja=p.getAttribute('JOINTS_0'),wa=p.getAttribute('WEIGHTS_0');if(!ja)continue;const N=ja.getCount(),P=p.getAttribute('POSITION');let W=Array.from({length:N},(_,i)=>{const m=new Map(),a=ja.getElement(i,[]),b=wa.getElement(i,[]);a.forEach((q,k)=>{if(b[k]>0)m.set(to[q],(m.get(to[q])||0)+b[k])});return m});
  if(cloth){const weld=new Map(),id=[];for(let i=0;i<N;i++){const k=P.getElement(i,[]).map(v=>Math.round(v*1e4)).join();if(!weld.has(k))weld.set(k,weld.size);id.push(weld.get(k))}
   const nb=Array.from({length:weld.size},()=>new Set()),I=p.getIndices();for(let t=0;t<I.getCount();t+=3){const a=[0,1,2].map(k=>id[I.getScalar(t+k)]);for(const x of a)for(const y of a)if(x!==y)nb[x].add(y)}
   let U=Array.from({length:weld.size});id.forEach((q,i)=>U[q]??=W[i]);
   for(let it=0;it<(base==='bruce'?14:4);it++)U=U.map((m,i)=>{const o=new Map();for(const [k,v] of m)o.set(k,v*.5);const f=.5/Math.max(1,nb[i].size);for(const j of nb[i])for(const [k,v] of U[j])o.set(k,(o.get(k)||0)+v*f);return o});
   W=id.map(q=>U[q]);}
  const j2=new Uint16Array(N*4),w2=new Float32Array(N*4);W.forEach((m,i)=>{const e=[...m].sort((a,b)=>b[1]-a[1]).slice(0,4),s=e.reduce((a,b)=>a+b[1],0)||1;e.forEach(([k,v],x)=>{j2[i*4+x]=k;w2[i*4+x]=v/s})});
  p.setAttribute('JOINTS_0',doc.createAccessor().setType('VEC4').setArray(j2).setBuffer(root.listBuffers()[0])).setAttribute('WEIGHTS_0',doc.createAccessor().setType('VEC4').setArray(w2).setBuffer(root.listBuffers()[0]));}
 J.forEach((j,i)=>{if(MAIN.test(j.getName()))meta.bones[j.getName().toLowerCase()]=j.getWorldMatrix()});
 for(const p of me.listPrimitives()){const id=meta.parts.length,A=x=>p.getAttribute(x),M=p.getMaterial(),F=(x)=>Float32Array.from({length:A(x).getCount()*A(x).getElementSize()},(_,i)=>A(x).getElement(Math.floor(i/A(x).getElementSize()),[])[i%A(x).getElementSize()]);
  w(`${base}${id}-p.f`,F('POSITION'));w(`${base}${id}-n.f`,F('NORMAL'));w(`${base}${id}-u.f`,F('TEXCOORD_0'));w(`${base}${id}-i.u`,Uint32Array.from(p.getIndices().getArray()));w(`${base}${id}-j.u`,Uint32Array.from(A('JOINTS_0').getArray()));w(`${base}${id}-w.f`,Float32Array.from(A('WEIGHTS_0').getArray()));
  const T={};for(const [k,t] of [['c',M.getBaseColorTexture()],['n',M.getNormalTexture()],['r',M.getMetallicRoughnessTexture()],['o',M.getOcclusionTexture()]])if(t){T[k]=`${base}${id}-${k}.png`;fs.writeFileSync(O+T[k],t.getImage())}
  meta.parts.push({mat:M.getName(),joints:J.map(j=>j.getName().toLowerCase()),tex:T,trans:M.getBaseColorTextureInfo()?.listExtensions().length,nrep:M.getNormalTextureInfo()?.listExtensions().map(e=>[e.getScale?.(),e.getOffset?.()]),ns:M.getNormalScale(),bc:M.getBaseColorFactor()});}
}
fs.writeFileSync(O+base+'.json',JSON.stringify(meta));console.log(base,meta.parts.map((p,i)=>i+' '+p.mat+' '+Object.keys(p.tex).join('')+' '+JSON.stringify(p.nrep)+p.trans+' '+p.bc));}
