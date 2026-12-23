// node build.mjs <spostamenti> <out.glb>: Ada + nuova forma + pelle chiara + capelli di Bo
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions'; import { copyToDocument, unpartition } from '@gltf-transform/functions'; import draco3d from 'draco3dgltf'; import fs from 'fs'; import { execFileSync } from 'child_process';
const T='/home/user/lightsimulator/public/_mh/'; const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco3d.createDecoderModule()});
const [,,w,out]=process.argv; const doc=await io.read(T+'ada.glb'), bo=await io.read(T+'bo.glb'); const root=doc.getRoot();
root.listExtensionsUsed().filter(e=>e.extensionName===KHRDracoMeshCompression.EXTENSION_NAME).forEach(e=>e.dispose());
const f32=f=>{const b=fs.readFileSync(f);return new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength))};
const face=root.listMeshes().find(m=>/Face/.test(m.getName()));
face.listPrimitives().forEach((p,k)=>{for(const [s,x] of [['POSITION','d'],['NORMAL','n']]){const a=p.getAttribute(s),v=Float32Array.from(a.getArray()),d=f32(`${w}-${k}-${x}.bin`);for(let i=0;i<v.length;i++)v[i]+=d[i];p.setAttribute(s,a.clone().setArray(v));}});
// capelli di Bo e sopracciglia di Ada, portati sul nuovo viso da hair.py
const hb=bo.getRoot().listMeshes().find(m=>/^Hair/.test(m.getName())), eb=root.listMeshes().find(m=>/Eyebrows/i.test(m.getName())), ha=root.listMeshes().find(m=>/^Hair/i.test(m.getName()));
const dump=(m,n,mat)=>{const a=Float32Array.from(m.listPrimitives()[0].getAttribute('POSITION').getArray());for(let i=0;i<a.length;i+=3){const x=a[i],y=a[i+1],z=a[i+2];for(let r=0;r<3;r++)a[i+r]=mat[r]*x+mat[4+r]*y+mat[8+r]*z+mat[12+r];}fs.writeFileSync(n,Buffer.from(a.buffer));};
const node=(d,m)=>d.getRoot().listNodes().find(n=>n.getMesh()===m);
dump(hb,w+'-hb.bin',node(bo,hb).getWorldMatrix()); dump(eb,w+'-eb.bin',node(doc,eb).getWorldMatrix());
console.log(execFileSync('python3',['/tmp/work/hair.py',w]).toString());
const I=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1];
const setP=(m,f)=>{const p=m.listPrimitives()[0];p.setAttribute('POSITION',p.getAttribute('POSITION').clone().setArray(f32(f)));p.listTargets().forEach(t=>p.removeTarget(t));m.setWeights([]);};
const map=copyToDocument(doc,bo,[hb]); const nh=map.get(hb); setP(nh,w+'-hb2.bin'); const hn=node(doc,ha); hn.setMesh(nh).setMatrix(I); node(doc,eb).setMatrix(I); setP(eb,w+'-eb2.bin'); ha.dispose();
if(process.argv[4]){
 { const P=[],N=[]; for(const m of root.listMeshes()) for(const p of m.listPrimitives()) if(/shirt|_top_/i.test(p.getMaterial()?.getName()||'')){const a=p.getAttribute('POSITION'),n=p.getAttribute('NORMAL');for(let i=0;i<a.getCount();i++){P.push(...a.getElement(i,[]));N.push(...n.getElement(i,[]));}} console.log('stoffa',P.length/3); fs.writeFileSync(w+'-cp.bin',Buffer.from(new Float32Array(P).buffer)); fs.writeFileSync(w+'-cn.bin',Buffer.from(new Float32Array(N).buffer)); }
 eb.listPrimitives().forEach(p=>p.dispose()); console.log(execFileSync('python3',['/tmp/work/strands.py',w,...process.argv[4].split(',')]).toString()); const buf=root.listBuffers()[0]; const hm=doc.createMesh('hair_strands');
 for(const [k,nm] of [['s','hair_strands'],['f','hair_fine']]){ const u=fs.readFileSync(w+`-${k}f.bin`), V=x=>doc.createAccessor().setType('VEC3').setArray(f32(w+`-${k}${x}.bin`)).setBuffer(buf);
 hm.addPrimitive(doc.createPrimitive().setAttribute('POSITION',V('v')).setAttribute('NORMAL',V('n')).setAttribute('COLOR_0',V('c')).setIndices(doc.createAccessor().setArray(new Uint32Array(u.buffer.slice(u.byteOffset,u.byteOffset+u.length))).setBuffer(buf)).setMaterial(doc.createMaterial(nm).setDoubleSided(true).setRoughnessFactor(.4).setMetallicFactor(0))); }
 nh.dispose(); hn.setMesh(hm); }
for(const m of root.listMaterials()){const t=/head_shader/.test(m.getName())?(process.argv[4]?'pelle-viso-c.png':'pelle-viso.png'):/BodySynth/.test(m.getName())?'pelle-corpo.png':null; if(t) m.setBaseColorTexture(doc.createTexture(t).setImage(fs.readFileSync('/tmp/work/'+t)).setMimeType('image/png')).setBaseColorFactor([1,1,1,1]);}
await doc.transform(unpartition()); await io.write(out,doc);
