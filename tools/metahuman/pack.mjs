// Prepara un personaggio MetaHuman esportato in GLB (pipeline creategamecharacters/metahuman-to-glb)
// per l'app: toglie le parti nascoste, fonde la copertura dei capelli nel canale alfa del colore,
// comprime le texture in WebP e la maglia con meshopt. Uso:
//   node pack.mjs <in.glb> <cartella texture Attribute> <out.glb> <lato massimo texture>
// Va eseguito da una cartella con @gltf-transform/{core,extensions,functions}, sharp, draco3dgltf, meshoptimizer.
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions';
import { PropertyType } from '@gltf-transform/core';
import { prune, dedup, textureCompress, quantize, meshopt } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import sharp from 'sharp';
import fs from 'node:fs';
import path from 'node:path';

const [, , inp, attrDir, out, maxArg, eyeFrom] = process.argv;
const MAX = Number(maxArg) || 1024;
await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(), 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder,
});
const doc = await io.read(inp);
const root = doc.getRoot();
root.listExtensionsUsed().filter((e) => e.extensionName === KHRDracoMeshCompression.EXTENSION_NAME).forEach((e) => e.dispose());

// parti che in Unreal servono solo al materiale (guscio dell'occhio, liquido lacrimale, M_Hide)
for (const mesh of root.listMeshes()) for (const prim of mesh.listPrimitives()) {
  const n = prim.getMaterial()?.getName() || '';
  if (/M_Hide|EyeShell|Lacrimal|saliva|eyeshell|eyeEdge|cartilage|_LOD[1-7]_|HiLOD/i.test(n)) prim.dispose();
}
// esportazioni vecchie (UE 5.6, "cinematic"): le LOD minori stanno in maglie a parte
for (const node of root.listNodes()) if (node.getMesh() && /_LOD[1-7]/.test(node.getMesh().getName())) node.setMesh(null);
for (const mesh of root.listMeshes()) if (!mesh.listPrimitives().length) {
  for (const node of root.listNodes()) if (node.getMesh() === mesh) node.setMesh(null);
  mesh.dispose();
}
// attributi usati solo dai materiali di Unreal
for (const mesh of root.listMeshes()) for (const prim of mesh.listPrimitives()) {
  if (prim.getMaterial()?.getName() ?.startsWith('hair_')) continue; // capelli a ciocche: il colore per vertice serve
  for (const s of ['COLOR_0', 'COLOR_1', 'TEXCOORD_1']) { const a = prim.getAttribute(s); if (a) prim.setAttribute(s, null); }
}

// capelli, sopracciglia, barba, ciglia: colore bianco modulato (la tinta la dà l'app), alfa = copertura
for (const mat of root.listMaterials()) {
  const n = mat.getName();
  let file = null;
  const files = fs.readdirSync(attrDir);
  if (/cards?mesh/i.test(n)) { const stem = n.split(/_cards?mesh/i)[0].toLowerCase(); file = files.find((f) => f.toLowerCase().startsWith(stem + '_cardsatlas_attribute')); }
  else if (/LashMat|eyelashes/i.test(n)) file = files.find((f) => /Eyelashes.*Coverage/i.test(f));
  if (!file) continue;
  const p = path.join(attrDir, file);
  if (!fs.existsSync(p)) { console.warn('manca', p); continue; }
  const img = sharp(p);
  const { width, height } = await img.metadata();
  const raw = await img.ensureAlpha().raw().toBuffer();
  const o = Buffer.alloc(width * height * 4);
  for (let i = 0; i < width * height; i++) {
    const cov = raw[i * 4], g = raw[i * 4 + 1], b = raw[i * 4 + 2];
    // R copertura; G radice-punta, B profondità: la radice e le ciocche interne un po' più scure
    const shade = Math.round(255 * (0.62 + 0.38 * (g / 255)) * (0.8 + 0.2 * (b / 255)));
    o[i * 4] = o[i * 4 + 1] = o[i * 4 + 2] = shade;
    o[i * 4 + 3] = Math.min(255, cov * 2.2);
  }
  const side = Math.min(width, /Hair/.test(n) ? Math.max(MAX, 2048) : MAX);
  const png = await sharp(o, { raw: { width, height, channels: 4 } }).resize(side, side).png().toBuffer();
  const tex = doc.createTexture(file.replace('.png', '')).setImage(png).setMimeType('image/png');
  mat.setBaseColorTexture(tex).setBaseColorFactor([1, 1, 1, 1]).setAlphaMode('MASK').setAlphaCutoff(0.3).setDoubleSided(true);
}

// esportazioni vecchie: i tessuti hanno la maschera dei materiali al posto del colore, la pelle una
// rugosità da metallo, gli occhi solo la maschera dell'iride (si prende l'occhio di un altro MetaHuman)
for (const mat of root.listMaterials()) {
  const n = mat.getName();
  if (/cinematic/i.test(n)) {
    mat.setBaseColorTexture(null).setMetallicRoughnessTexture(null).setMetallicFactor(0).setRoughnessFactor(0.85);
    mat.setBaseColorFactor(/shirt|top/i.test(n) ? [0.68, 0.66, 0.62, 1] : /slacks|btm|pants/i.test(n) ? [0.025, 0.026, 0.03, 1] : [0.012, 0.009, 0.007, 1]);
  }
  if (/head_shader|BodySynth/i.test(n)) mat.setMetallicRoughnessTexture(null).setMetallicFactor(0).setRoughnessFactor(0.5);
  if (/eyeLeft|eyeRight/i.test(n) && eyeFrom) {
    const tex = doc.createTexture('occhio').setImage(fs.readFileSync(eyeFrom)).setMimeType('image/png');
    // la maschera di Unreal era ingrandita 4 volte: il colore pieno va steso com'è
    mat.getBaseColorTextureInfo()?.setExtension('KHR_texture_transform', null);
    mat.setBaseColorTexture(tex).setMetallicRoughnessTexture(null).setMetallicFactor(0).setRoughnessFactor(0.08);
  }
}

await doc.transform(
  // le pelli (skin) restano: prune le toglierebbe insieme alle ossa
  prune({ keepAttributes: true, propertyTypes: [PropertyType.ACCESSOR, PropertyType.MATERIAL, PropertyType.TEXTURE, PropertyType.MESH] }), dedup(),
  textureCompress({ encoder: sharp, targetFormat: 'webp', resize: [MAX, MAX], quality: 88 }),
  quantize({ quantizePosition: 14, quantizeNormal: 10, quantizeTexcoord: 12, quantizeWeight: 8 }),
  meshopt({ encoder: MeshoptEncoder, level: 'medium' }),
);
await io.write(out, doc);
console.log(out, (fs.statSync(out).size / 1e6).toFixed(1), 'MB');
