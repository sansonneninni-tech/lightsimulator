// Personaggi realistici. Base MetaHuman (Epic Games, licenza gratuita sotto 1 M$ di ricavi, usabile in
// qualsiasi motore), forma del viso dal modello GNM di Google (Apache 2.0), capelli, ciglia, sopracciglia,
// carnagioni e rughe generati da tools/metahuman. Qui l'aspetto scelto nel creatore diventa una figura.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { Look } from './human';
import { Capo, fabric, gunzip, outfitOf, press, over, readCapo, rim, trim, tuck, underJacket } from './garments';

export type Quality = 'light' | 'realistic';

// giunti del manichino -> ossa MetaHuman
export const MH_MAP: Record<string, string> = {
  hips: 'pelvis', spine: 'spine_01', chest: 'spine_04', neck: 'neck_01', head: 'head',
  shoulder_l: 'upperarm_l', elbow_l: 'lowerarm_l', wrist_l: 'hand_l',
  shoulder_r: 'upperarm_r', elbow_r: 'lowerarm_r', wrist_r: 'hand_r',
  hip_l: 'thigh_l', knee_l: 'calf_l', ankle_l: 'foot_l',
  hip_r: 'thigh_r', knee_r: 'calf_r', ankle_r: 'foot_r',
};

// espressioni dell'app in forme ARKit (le stesse chiavi di EXPRESSIONS in human.ts)
const EXPR: Record<string, Record<string, number>> = {
  neutra: { eyeWideLeft: 0.25, eyeWideRight: 0.25 },
  sorriso: { mouthSmileLeft: 0.7, mouthSmileRight: 0.7, cheekSquintLeft: 0.3, cheekSquintRight: 0.3, eyeSquintLeft: 0.15, eyeSquintRight: 0.15 },
  risata: { mouthSmileLeft: 1, mouthSmileRight: 1, jawOpen: 0.28, cheekSquintLeft: 0.6, cheekSquintRight: 0.6, eyeSquintLeft: 0.45, eyeSquintRight: 0.45, mouthUpperUpLeft: 0.2, mouthUpperUpRight: 0.2 },
  parla: { jawOpen: 0.16, mouthFunnel: 0.12, mouthLowerDownLeft: 0.15, mouthLowerDownRight: 0.15 },
  sorpresa: { browInnerUp: 0.85, browOuterUpLeft: 0.8, browOuterUpRight: 0.8, eyeWideLeft: 0.6, eyeWideRight: 0.6, jawOpen: 0.3 },
  triste: { browInnerUp: 0.8, mouthFrownLeft: 0.6, mouthFrownRight: 0.6, mouthShrugLower: 0.3, eyeLookDownLeft: 0.2, eyeLookDownRight: 0.2 },
  arrabbiata: { browDownLeft: 0.9, browDownRight: 0.9, noseSneerLeft: 0.4, noseSneerRight: 0.4, mouthPressLeft: 0.5, mouthPressRight: 0.5, eyeSquintLeft: 0.3, eyeSquintRight: 0.3 },
  pensosa: { mouthPucker: 0.2, mouthPressLeft: 0.2, browDownLeft: 0.4, browInnerUp: 0.3, eyeLookUpLeft: 0.25, eyeLookUpRight: 0.25, eyeSquintLeft: 0.15, eyeSquintRight: 0.15 },
  occhichiusi: { eyeBlinkLeft: 1, eyeBlinkRight: 1 },
};

const QKEY = 'ls-quality';
export const getQuality = (): Quality => (localStorage.getItem(QKEY) === 'light' ? 'light' : 'realistic');
export const setQuality = (q: Quality) => localStorage.setItem(QKEY, q);

// il file ha posizioni e normali compresse in interi: il path tracer, che applica la posa scrivendo negli
// stessi numeri, le taglierebbe (persona invisibile nello scatto). Qui tornano numeri con la virgola
function dequantize(scene: THREE.Object3D) {
  const flat = (a: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) => {
    const n = a.itemSize, out = new Float32Array(a.count * n);
    for (let i = 0; i < a.count; i++) for (let c = 0; c < n; c++) out[i * n + c] = a.getComponent(i, c);
    return new THREE.BufferAttribute(out, n);
  };
  const seen = new Set<THREE.BufferGeometry>();
  scene.traverse((o: any) => {
    const g = o.geometry as THREE.BufferGeometry | undefined;
    if (!g || seen.has(g)) return;
    seen.add(g);
    for (const k of Object.keys(g.attributes)) if (k !== 'skinIndex') g.setAttribute(k, flat(g.attributes[k]));
    // il path tracer vuole il colore per vertice a quattro numeri
    const c = g.attributes.color;
    if (c && c.itemSize === 3) {
      const out = new Float32Array(c.count * 4).fill(1);
      for (let i = 0; i < c.count; i++) { out[i * 4] = c.getX(i); out[i * 4 + 1] = c.getY(i); out[i * 4 + 2] = c.getZ(i); }
      g.setAttribute('color', new THREE.BufferAttribute(out, 4));
    }
    for (const k of Object.keys(g.morphAttributes) as (keyof typeof g.morphAttributes)[]) g.morphAttributes[k] = g.morphAttributes[k]!.map(flat) as any;
  });
}

const kind = (n: string) =>
  /hair_fine/.test(n) ? 'peli' : /beard|mustache/i.test(n) ? 'barba' : /eyebrow/i.test(n) ? 'sopracciglia' : /cards?mesh|hair_strands/i.test(n) ? 'capelli' : /lash/i.test(n) ? 'ciglia'
    : /eye(L|R|Left|Right)/i.test(n) ? 'occhio' : /teeth/i.test(n) ? 'denti' : /Face_Skin|head_shader/i.test(n) ? 'viso' : /^MI_Body|BodySynth/i.test(n) ? 'corpo' : 'abito';

/** segno del path tracer per la pelle (uguale a SKIN_MARK di human.ts, ripetuto per non creare un giro di import) */
const SKIN_MARK = 1e30;

// l'esportazione dà a viso, corpo e abiti una copia ciascuno dello scheletro (stessi nomi): tutte le
// maglie si legano a uno solo, così una posa muove tutto insieme. Le ossa che il principale non ha
// (quelle del viso, i correttivi) si innestano sotto il loro genitore; il resto delle copie si toglie.
function unifySkeletons(scene: THREE.Object3D) {
  const skinned: THREE.SkinnedMesh[] = [];
  scene.traverse((o: any) => { if (o.isSkinnedMesh) skinned.push(o); });
  if (!skinned.length) return;
  // il loader aggiunge "_1", "_2" ai nomi doppi: il nome vero resta in userData.name
  const real = (b: THREE.Object3D) => ((b.userData.name as string) || b.name).toLowerCase();
  const need = Object.values(MH_MAP);
  const has = (m: THREE.SkinnedMesh) => { const n = new Set(m.skeleton.bones.map(real)); return need.filter((x) => n.has(x)).length * 1e4 + m.skeleton.bones.length; };
  const master = skinned.reduce((a, b) => (has(b) > has(a) ? b : a)).skeleton;
  const byName = new Map(master.bones.map((b) => [real(b), b]));
  const roots = new Set<THREE.Object3D>();
  for (const sm of skinned) {
    const sk = sm.skeleton;
    if (sk === master) continue;
    const old = sk.bones.map((b) => b.matrixWorld.clone());
    for (const b of sk.bones) if (!(b.parent as any)?.isBone || !sk.bones.includes(b.parent as THREE.Bone)) roots.add(b);
    const bones = sk.bones.map((b) => {
      const known = byName.get(real(b));
      if (known) return known;
      let a = b.parent, up: THREE.Bone | undefined;
      while (a && !(up = byName.get(real(a)))) a = a.parent;
      (up || master.bones[0]).attach(b);
      byName.set(real(b), b);
      return b;
    });
    // inversa ricalcolata: a riposo ogni vertice resta dov'era anche se la copia aveva un'altra cornice
    const inv = bones.map((b, i) => { b.updateWorldMatrix(true, false); return b.matrixWorld.clone().invert().multiply(old[i]).multiply(sk.boneInverses[i]); });
    sm.bind(new THREE.Skeleton(bones, inv), sm.bindMatrix);
  }
  const kept = new Set<THREE.Object3D>(byName.values());
  for (const r of roots) if (!kept.has(r)) r.parent?.remove(r);
  for (const [n, b] of byName) b.name = n;
}

// ---------------------------------------------------------------- dati generati da tools/metahuman
type Fig = 'uomo' | 'donna';
declare const __MH_DIR__: string;
const DIR = () => `${import.meta.env.BASE_URL}human/${__MH_DIR__}/`;
const once = <T,>(m: Map<string, Promise<T>>, k: string, f: () => Promise<T>) => {
  if (!m.has(k)) m.set(k, f().catch((e) => { m.delete(k); throw e; }));
  return m.get(k)!;
};
async function getGz(name: string): Promise<ArrayBuffer> {
  const r = await fetch(DIR() + name);
  if (!r.ok) throw new Error(name);
  return gunzip(await r.arrayBuffer());
}
const readHead = (b: ArrayBuffer) => {
  const n = new DataView(b).getUint32(0, true);
  return { h: JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))), at: 4 + n };
};

// forma del viso: posizioni a riposo e uno spostamento per ogni cursore (morphs.py)
class FaceField {
  n: number; pos: Float32Array; names: string[]; private d: Int16Array; private scale: number[];
  eye: number[]; mouth: number[]; coarse?: FaceField;
  private grid = new Map<number, number[]>(); private lo: number[]; private top: number;
  /** cell e skip: la griglia larga e diradata basta ai capelli (centinaia di migliaia di punti) */
  constructor(b: ArrayBuffer, private cell = 0.006, skip = 1) {
    const { h, at } = readHead(b);
    this.n = h.n; this.names = h.names; this.scale = h.scale; this.lo = h.lo; this.eye = h.eye; this.mouth = h.mouth; this.top = h.hi[1];
    const q = new Uint16Array(b, at, this.n * 3);
    this.pos = new Float32Array(this.n * 3);
    for (let i = 0; i < this.n; i++) for (let c = 0; c < 3; c++) this.pos[i * 3 + c] = h.lo[c] + (q[c * this.n + i] / 65535) * (h.hi[c] - h.lo[c]);
    this.d = new Int16Array(b, at + Math.ceil((this.n * 6) / 4) * 4);
    for (let i = 0; i < this.n; i += skip) {
      const k = this.key(this.ix(0, i), this.ix(1, i), this.ix(2, i));
      const l = this.grid.get(k); if (l) l.push(i); else this.grid.set(k, [i]);
    }
  }
  private ix = (c: number, i: number) => Math.floor((this.pos[i * 3 + c] - this.lo[c]) / this.cell);
  private key = (x: number, y: number, z: number) => (x + 40) * 65536 + (y + 40) * 256 + (z + 40);
  get fondo() { return this.lo[1]; }
  /** vertice del viso più vicino a un punto (-1 se il punto è lontano dalla testa) */
  nearest(x: number, y: number, z: number, maxRing = 4) {
    const cx = Math.floor((x - this.lo[0]) / this.cell), cy = Math.floor((y - this.lo[1]) / this.cell), cz = Math.floor((z - this.lo[2]) / this.cell);
    let best = -1, bd = Infinity;
    for (let r = 0; r <= maxRing; r++) {
      for (let a = -r; a <= r; a++) for (let b = -r; b <= r; b++) {
        const edge = Math.abs(a) === r || Math.abs(b) === r;
        for (let c = -r; c <= r; c += edge || r === 0 ? 1 : 2 * r) {
          const l = this.grid.get(this.key(cx + a, cy + b, cz + c));
          if (l) for (const i of l) { const dx = this.pos[i * 3] - x, dy = this.pos[i * 3 + 1] - y, dz = this.pos[i * 3 + 2] - z, d = dx * dx + dy * dy + dz * dz; if (d < bd) { bd = d; best = i; } }
        }
      }
      if (best >= 0 && bd <= (r * this.cell) ** 2) break;
    }
    return best;
  }
  /** per ogni punto l'indice del vertice vicino; sotto il collo il viso non conta */
  bind(p: ArrayLike<number>, step = 3) {
    const n = p.length / step, out = new Int32Array(n), bottom = this.lo[1];
    for (let i = 0; i < n; i++) { const y = p[i * step + 1]; out[i] = y < bottom || y > this.top + 0.12 ? -1 : this.nearest(p[i * step], y, p[i * step + 2]); }
    return out;
  }
  delta(w: Record<string, number>) {
    const o = new Float32Array(this.n * 3);
    this.names.forEach((name, k) => {
      const v = w[name];
      if (!v) return;
      const s = (v * this.scale[k]) / 32767, a = k * this.n * 3;
      for (let c = 0; c < 3; c++) for (let i = 0, j = a + c * this.n; i < this.n; i++, j++) o[i * 3 + c] += this.d[j] * s;
    });
    return o;
  }
}
const faces = new Map<string, Promise<FaceField>>();
const loadFace = (f: Fig) => once(faces, f, () => getGz(`${f}.viso`).then((b) => { const x = new FaceField(b); x.coarse = new FaceField(b, 0.012, 5); return x; }));

// ---------------------------------------------------------------- capelli a carte: strisce curve con sopra la foto delle ciocche
type Cards = { p: Float32Array; o: Float32Array; u: Float32Array; c: Float32Array; i: Uint32Array; tex: string; near?: Int32Array };
const cardCache = new Map<string, Promise<Cards>>();
const loadCards = (name: string) => once(cardCache, name, async () => {
  const b = await getGz(`${name}.carte`), { h, at } = readHead(b), { n, t, lo, hi } = h;
  const i = new Uint32Array(b, at, t * 3), qp = new Uint16Array(b, at + t * 12, n * 3), qu = new Uint16Array(b, at + t * 12 + n * 6, n * 2), qn = new Int8Array(b, at + t * 12 + n * 10, n * 3), qc = new Uint8Array(b, at + t * 12 + n * 13, n);
  const p = new Float32Array(n * 3), o = new Float32Array(n * 3), u = new Float32Array(n * 2), c = new Float32Array(n * 4);
  for (let k = 0; k < n; k++) {
    for (let a = 0; a < 3; a++) { p[k * 3 + a] = lo[a] + qp[a * n + k] / 65535 * (hi[a] - lo[a]); o[k * 3 + a] = qn[a * n + k] / 127; }
    u[k * 2] = qu[k] / 65535; u[k * 2 + 1] = qu[n + k] / 65535; const v = qc[k] / 160; c.set([v, v, v, 1], k * 4);
  }
  // il path tracer gira la normale sul retro: ogni triangolo guarda verso la propria normale, se no la ciocca esce nera nello scatto
  const ix = i.slice(), A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3();
  for (let k = 0; k < ix.length; k += 3) {
    const [x, y, z] = [ix[k] * 3, ix[k + 1] * 3, ix[k + 2] * 3];
    A.fromArray(p, x); B.fromArray(p, y).sub(A); C.fromArray(p, z).sub(A); B.cross(C);
    A.set(o[x] + o[y] + o[z], o[x + 1] + o[y + 1] + o[z + 1], o[x + 2] + o[y + 2] + o[z + 2]);
    if (A.dot(B) < 0) { ix[k + 1] = z / 3; ix[k + 2] = y / 3; }
  }
  return { p, o, u, c, i: ix, tex: h.tex as string };
});
const cardMat = (hex: string, tex: THREE.Texture, mh = 'capelli', gain = 1.9, corti = false) => {
  const m = new THREE.MeshStandardMaterial({ color: new THREE.Color(hex).multiplyScalar(gain), map: tex, vertexColors: true, roughness: 0.62, metalness: 0, side: THREE.DoubleSide, alphaTest: 0.3, alphaToCoverage: true });
  // ciglia e sopracciglia: pochi peli sottili, sfumati invece che ritagliati
  if (mh === 'peli') { m.transparent = true; m.alphaTest = 0.04; m.alphaToCoverage = false; m.depthWrite = false; }
  if (mh === 'capelli') m.roughness = 0.49;
  m.userData.mh = mh; m.userData.carta = true;
  m.onBeforeCompile = (sh) => {
    // da lontano le ciocche sottili sparirebbero: l'opacità cresce con la distanza. Le due facce hanno la stessa luce
    sh.fragmentShader = sh.fragmentShader.replace('#include <alphatest_fragment>', `{ vec2 hq = vMapUv * vec2(textureSize(map, 0)); float hl = max(0., .5 * log2(max(dot(dFdx(hq), dFdx(hq)), dot(dFdy(hq), dFdy(hq))))); diffuseColor.a *= 1. + hl * ${corti ? '.0' : mh === 'peli' ? '.3' : '.55'}; }
      #include <alphatest_fragment>`).replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace(/normal \*= faceDirection;/g, '')).replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\nmaterial.specularColor = diffuseColor.rgb * 0.3 + 0.008; material.specularF90 = 0.12;').replace('#include <opaque_fragment>', `if (!gl_FrontFacing) outgoingLight *= ${mh === 'capelli' ? '0.62' : '0.4'}; // l’interno della chioma resta in ombra\n#include <opaque_fragment>`);
  };
  // Ogni variante ha una diversa soglia a distanza, anche se compilata
  // dopo le sopracciglia o la barba.
  m.customProgramCacheKey = () => 'carte-' + mh + (corti ? '-corte' : '');
  return m;
};

// ---------------------------------------------------------------- texture: pelle composta nell'app
const imgs = new Map<string, Promise<ImageBitmap>>();
const loadImg = (f: string) => once(imgs, f, async () => { const r = await fetch(DIR() + f); if (!r.ok) throw new Error(f); return createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' }); });
const canvas = (s: number) => { const c = document.createElement('canvas'); c.width = c.height = s; return [c, c.getContext('2d', { willReadFrequently: true })!] as const; };
const asTex = (src: any, srgb: boolean) => { const t = new THREE.Texture(src); t.flipY = false; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = 8; t.needsUpdate = true; return t; };
const texs = new Map<string, Promise<THREE.Texture>>();
const texOf = (f: string, srgb = true) => once(texs, f, async () => asTex(await loadImg(f), srgb));
// le ultime pelli composte restano pronte: girando un cursore del viso non si ricompongono
const composed = new Map<string, Promise<THREE.Texture>>();
const keepLast = (k: string, f: () => Promise<THREE.Texture>) => { const r = once(composed, k, f); if (composed.size > 24) composed.delete(composed.keys().next().value!); return r; };

const rgb = (h: string) => { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
function skinTex(f: Fig, skin: string, hair: string, bald: boolean, beard: number, brows: number, age: number, size: number) {
  return keepLast(['viso', f, skin, hair, bald, beard, brows, age.toFixed(2), size].join(), async () => {
    const [base, mask, old] = await Promise.all([loadImg(`${f}-viso-${skin}.webp`), loadImg(`${f}-maschera.webp`), loadImg(`${f}-eta.webp`)]);
    const px = (im: ImageBitmap) => { const [, x] = canvas(size); x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, size, size); return x.getImageData(0, 0, size, size); };
    const A = px(base), a = A.data, m = px(mask).data, o = px(old).data;
    const h = rgb(hair), dark = h.map((v) => v * 0.55), bc = h.map((v) => v * 0.62 + 6), sp = [0.78, 0.66, 0.58];
    const kR = bald ? 0.3 : 0.86;
    for (let i = 0; i < a.length; i += 4) {
      const r = (m[i] / 255) * kR, g = Math.min(1, (m[i + 1] / 255) * brows), b = (m[i + 2] / 255) * beard, w = (o[i] / 255) * age, s = (o[i + 1] / 255) * Math.max(0, age - 0.35);
      for (let c = 0; c < 3; c++) {
        let v = a[i + c];
        v *= 1 - w * (c ? 0.42 : 0.34); v *= 1 - s * (1 - sp[c]);
        v += (dark[c] - v) * r; v += (bc[c] - v) * b; v += (bc[c] - v) * g;
        a[i + c] = v;
      }
    }
    const [cv, x] = canvas(size); x.putImageData(A, 0, 0);
    return asTex(cv, true);
  });
}
// sotto i capelli la cute non deve luccicare: la ruvidità sale dove la maschera dice "cuoio capelluto"
const roughTex = (f: Fig) => keepLast(`ruvido-${f}`, async () => {
  const im = await loadImg(`${f}-maschera.webp`), [cv, x] = canvas(512); x.drawImage(im, 0, 0, 512, 512);
  const d = x.getImageData(0, 0, 512, 512), a = d.data;
  for (let i = 0; i < a.length; i += 4) { a[i + 1] = 127 + a[i] * 0.5; a[i] = a[i + 2] = 0; a[i + 3] = 255; }
  x.putImageData(d, 0, 0);
  return asTex(cv, false);
});
const normalTex = (f: Fig, age: number) => keepLast(['nor', f, age.toFixed(2)].join(), async () => {
  const [a, b] = await Promise.all([loadImg(`${f}-normali.webp`), loadImg(`${f}-normali-eta.webp`)]);
  const [cv, x] = canvas(1024); x.drawImage(a, 0, 0, 1024, 1024); x.globalAlpha = Math.min(1, age * 0.75); x.drawImage(b, 0, 0, 1024, 1024);
  return asTex(cv, false);
});

// ---------------------------------------------------------------- corpo: gonfia e smagrisce attorno alle ossa
const sm = (x: number, a: number, b: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const bump = (x: number, c: number, r: number) => Math.exp(-0.5 * ((x - c) / r) ** 2);
function bodyField(look: Look, fig: Fig, bones: Map<string, THREE.Vector3>) {
  const p = (look.weight - 0.5) * 2, mu = (look.muscle - 0.5) * 2, s = look.s || {}, g = (k: string) => s[k] || 0;
  const B = (n: string) => bones.get(n) || new THREE.Vector3();
  const pel = B('pelvis'), neck = B('neck_01'), H = neck.y - pel.y, sh = B('upperarm_l');
  const segs: [THREE.Vector3, THREE.Vector3, number][] = [[pel, neck, 0]];
  for (const x of ['l', 'r']) { segs.push([B('upperarm_' + x), B('lowerarm_' + x), 1], [B('lowerarm_' + x), B('hand_' + x), 2], [B('thigh_' + x), B('calf_' + x), 3], [B('calf_' + x), B('foot_' + x), 4]); }
  const fat = p > 0 ? p : p * 0.42, mus = mu > 0 ? mu : mu * 0.5, mm = 1e-3;
  const bust = fig === 'donna' && (look.breast || g('senoQuota') || g('senoDistanza') || g('senoForma'));
  const seat = g('gluteiQuota') || g('gluteiLarghezza');
  const any = bust || seat || p || mu || ['spalle', 'torace', 'fianchi', 'pancia', 'glutei', 'collo'].some((k) => g(k));
  if (!any) return null;
  return (a: Float32Array | number[], i: number, out: number[]) => {
    const x = a[i], y = a[i + 1], z = a[i + 2];
    out[0] = out[1] = out[2] = 0;
    let W = 0;
    for (const [A, C, kind] of segs) {
      const dx = C.x - A.x, dy = C.y - A.y, dz = C.z - A.z, L = dx * dx + dy * dy + dz * dz;
      let t = ((x - A.x) * dx + (y - A.y) * dy + (z - A.z) * dz) / L;
      const tc = Math.min(1, Math.max(0, t));
      const rx = x - A.x - dx * tc, ry = y - A.y - dy * tc, rz = z - A.z - dz * tc, r = Math.hypot(rx, ry, rz) + 1e-5;
      const w = 1 / (kind ? r : r * 0.55) ** 5;
      let e = 0, ex = 0, ey = 0, ez = 0;
      if (kind === 0) {
        t = (y - pel.y) / H;
        const front = rz / r, back = -front, side = Math.abs(rx) / r, body = 1 - sm(t, 0.8, 1.02), nk = bump(t, 1.06, 0.1);
        e = fat * mm * body * (30 * bump(t, 0.72, 0.2) + 62 * bump(t, 0.22, 0.2) + 42 * bump(t, -0.05, 0.16) + 60 * bump(t, 0.2, 0.17) * Math.max(0, front)) + fat * mm * 5 * nk;
        e += mus * mm * (20 * bump(t, 0.72, 0.12) * (0.4 + Math.max(0, front)) + 14 * bump(t, 0.72, 0.18) * Math.max(0, back) - 4 * bump(t, 0.25, 0.12) + 5 * nk);
        e += g('torace') * mm * 14 * bump(t, 0.66, 0.16) * body + g('pancia') * mm * (g('pancia') > 0 ? 34 : 10) * bump(t, 0.2, 0.16) * Math.max(0, front) + g('fianchi') * mm * 17 * bump(t, -0.05, 0.15) * side + g('glutei') * mm * 24 * bump(t, -0.1, 0.12) * Math.max(0, back) + g('collo') * mm * 8 * nk;
        // Stesso campo continuo per pelle e tessuti. Il profilo sposta
        // volume fra la parte alta e quella bassa senza muovere lo sterno.
        if (bust && front > 0) {
          const u = (y - 1.235) / 0.052;
          const area = sm(front, 0.12, 0.65) * bump(Math.abs(x), 0.067, 0.047) * bump(u, 0, 1);
          const volume = look.breast * (look.breast > 0 ? 31 : 15);
          ex += mm * area * 13 * g('senoDistanza') * Math.tanh(x / 0.035);
          ey += mm * area * (17 * g('senoQuota') - volume * 0.17);
          ez += mm * area * (volume + 13 * u * g('senoForma'));
        }
      } else if (kind === 1) e = fat * mm * 17 + mus * mm * 15 * bump(tc, 0.42, 0.3);
      else if (kind === 2) e = fat * mm * 9 * (1 - tc) + mus * mm * 8 * bump(tc, 0.25, 0.25);
      else if (kind === 3) e = fat * mm * 34 * (1 - 0.55 * tc) + mus * mm * 13 * bump(tc, 0.35, 0.3) + g('fianchi') * mm * 9 * (1 - tc);
      else e = fat * mm * 13 * (1 - 0.6 * tc) + mus * mm * 9 * bump(tc, 0.3, 0.2);
      ex += (rx / r) * e; ey += (ry / r) * e * 0.3; ez += (rz / r) * e;
      out[0] += ex * w; out[1] += ey * w; out[2] += ez * w; W += w;
    }
    const k = 1 - sm(y, neck.y + 0.04, neck.y + 0.11);
    out[0] = (out[0] / W) * k; out[1] = (out[1] / W) * k; out[2] = (out[2] / W) * k;
    // Il gluteo attraversa il confine tra bacino e coscia.
    if (seat && z < pel.z) {
      const area = sm(pel.z - z, 0.025, 0.105) * bump((y - pel.y) / H, -0.09, 0.13) * bump(Math.abs(x), 0.085, 0.065);
      out[0] += 0.019 * area * Math.tanh(x / 0.05) * g('gluteiLarghezza');
      out[1] += 0.022 * area * g('gluteiQuota');
    }
    if (g('spalle')) out[0] += Math.sign(x) * g('spalle') * 0.017 * sm(Math.abs(x), 0.05, sh.x) * sm(y, neck.y - 0.42, neck.y - 0.2) * k;
  };
}

// ---------------------------------------------------------------- dall'aspetto scelto ai pesi del viso
const FORMS: Record<string, Record<string, number>> = {
  oval: { testa: -0.25, mascella: -0.45, mento: 0.1 }, round: { testa: 0.55, guanceTesta: 0.8, mento: -0.35, mentoLargo: 0.3, fronte: -0.2 }, rectangular: { testa: -0.2, mascella: 0.75, mentoLargo: 0.55, fronte: 0.45 },
  square: { testa: 0.35, mascella: 1, mentoLargo: 0.8 }, triangular: { mascella: 0.95, mentoLargo: 0.4, testa: -0.1, guance: 0.4 }, invertedtriangular: { mascella: -0.9, mentoLargo: -0.8, zigomi: 0.5, fronte: 0.25 }, diamond: { zigomi: 1, mascella: -0.7, mentoLargo: -0.6, testa: 0.1 },
};
// volti di partenza: persone diverse dal modello GNM (v1..v6) unite a tratti marcati; i cursori si sommano sopra
export const FACES: Record<Fig, { id: string; name: string; w: Record<string, number> }[]> = {
  uomo: [
    { id: '', name: 'Classico', w: { naso: -0.8, nasoLung: -0.6, nasoPunta: -0.8, testa: -0.5, guanceTesta: -0.7, occhi: 0.35, sopracciglia: 0.2 } },
    { id: 'u1', name: 'Asciutto', w: { v2: 0.6, naso: -1, nasoLung: -0.4, nasoPunta: -1, testa: -1, guanceTesta: -0.5, guance: -0.9, zigomi: 0.4, mascella: 0.4, occhi: 0.3 } },
    { id: 'u2', name: 'Giovane', w: { v3: -1.2, naso: -1.1, nasoLung: -1.1, nasoPunta: -1, narici: -0.7, testa: -0.6, occhi: 0.9, mascella: -0.6, mentoLargo: -0.5, labbroSup: 0.6, labbroInf: 0.5 } },
    { id: 'u3', name: 'Squadrato', w: { v6: 1.2, naso: -0.5, nasoLung: -0.5, nasoPunta: -0.7, mascella: 1.3, mentoLargo: 1, mento: 0.5, guanceTesta: -0.5, sopracciglia: -0.5 } },
    { id: 'u4', name: 'Delicato', w: { sesso: 0.45, naso: -1.1, nasoLung: -0.8, nasoPunta: -1, testa: -0.9, mascella: -0.9, mentoLargo: -0.8, occhi: 0.7, zigomi: 0.5 } },
    { id: 'u5', name: 'Pieno', w: { v1: 1.3, naso: -0.3, nasoLung: -0.6, testa: 0.4, guanceTesta: 0.9, guance: 0.8, mento: -0.4 } },
    { id: 'u6', name: 'Aquilino', w: { v4: 1.4, naso: -1.1, nasoGobba: 1.1, nasoLung: 0.3, nasoPunta: -0.8, testa: -0.9, guanceTesta: -0.4, zigomi: 0.6, fronte: 0.5 } },
    { id: 'u7', name: 'Marcato', w: { v5: 1.2 } },
  ],
  donna: [
    { id: '', name: 'Classico', w: {} },
    { id: 'd1', name: 'Asciutto', w: { v2: 1.1, testa: -0.7, guanceTesta: -0.8, zigomi: 0.9, mascella: 0.3, naso: -0.4 } },
    { id: 'd2', name: 'Dolce', w: { v3: 1, occhi: 0.6, naso: -0.6, nasoPunta: -0.5, mento: -0.3, mascella: -0.5, labbroInf: 0.5, labbroSup: 0.4 } },
    { id: 'd3', name: 'Squadrato', w: { v6: 1, mascella: 0.9, mentoLargo: 0.7, sopracciglia: -0.4 } },
    { id: 'd4', name: 'A cuore', w: { v3: -1, mascella: -0.9, mentoLargo: -0.8, zigomi: 0.7, fronte: 0.4, occhi: 0.4 } },
    { id: 'd5', name: 'Pieno', w: { v1: 1.2, testa: 0.4, guanceTesta: 0.9, guance: 0.7, mento: -0.3 } },
    { id: 'd6', name: 'Aquilino', w: { v4: 1.3, naso: -0.5, nasoGobba: 0.9, nasoLung: 0.6, testa: -0.5, zigomi: 0.4 } },
    { id: 'd7', name: 'Marcato', w: { v5: 1.4, labbroSup: 0.5, labbroInf: 0.6, sopraccigliaAng: 0.5 } },
  ],
};
function faceWeights(look: Look, fig: Fig) {
  const w: Record<string, number> = { ...(FORMS[look.form] || {}) }, s = look.s || {};
  for (const k in s) w[k] = (w[k] || 0) + s[k];
  const f0 = FACES[fig].find((f) => f.id === (look.face || '')) || FACES[fig][0];
  for (const k in f0.w) w[k] = (w[k] || 0) + f0.w[k];
  const [af, as, eu] = look.race;
  w.africa = af; w.asia = as - eu * (fig === 'donna' ? 0.45 : 0.1);
  w.eta = fig === 'uomo' ? look.age * 1.3 - 0.3 : look.age * 1.1 - 0.05;
  if (fig === 'uomo') w.piega = Math.max(0, 1 - look.age * 2.2);
  const p = (look.weight - 0.5) * 2;
  w.guanceTesta = (w.guanceTesta || 0) + p * 1.1; w.guance = (w.guance || 0) + p * 0.9;
  w.mascella = (w.mascella || 0) + (look.muscle - 0.5) * 0.5;
  return w;
}

// tagli: gli id vecchi (progetti già salvati) trovano il taglio nuovo più vicino
const OLD_HAIR: Record<string, string> = { short01: 'ciuffo', short02: 'corti', short03: 'ciuffo', short04: 'indietro', bob01: 'frangia', bob02: 'caschetto', long01: 'lunghi', ponytail01: 'coda', braid01: 'chignon', afro01: 'afro' };
export const MH_HAIR: [string, string][] = [['', 'Rasati'], ['cortissimi', 'Cortissimi'], ['corti', 'Corti'], ['pixie', 'Pixie'], ['ciuffo', 'Ciuffo'], ['indietro', 'Tirati indietro'], ['medi', 'Medi'], ['caschetto', 'Caschetto'], ['frangia', 'Con frangia'], ['lunghi', 'Lunghi'], ['mossi', 'Mossi'], ['ricci', 'Ricci'], ['afro', 'Afro'], ['coda', 'Coda'], ['chignon', 'Chignon']];
export const ONLY_WOMAN: Record<string, string> = { pixie: 'corti', caschetto: 'medi', frangia: 'corti' };
const FILE_TAGLIO: Record<string, string> = { corti: 'casual', ciuffo: 'ciuffo2' };
export const hairOf = (look: Look, fig: Fig) => { const h = OLD_HAIR[look.hair] ?? look.hair; return fig === 'uomo' && ONLY_WOMAN[h] ? ONLY_WOMAN[h] : h; };
const BROW: Record<string, number> = { eyebrow001: 1, eyebrow002: 1.35, eyebrow003: 1, eyebrow006: 0.6, eyebrow009: 1.5, eyebrow010: 0.95, eyebrow011: 0.45, eyebrow012: 0.7 };

const BROW_SHAPE: Record<string, string> = { eyebrow002: 'folte', eyebrow009: 'folte', eyebrow006: 'sottili', eyebrow011: 'sottili', eyebrow012: 'sottili', eyebrow010: 'sottili' };

type Base = { scene: THREE.Object3D; near: WeakMap<THREE.BufferGeometry, Int32Array>; bones: Map<string, THREE.Vector3> };
const bases = new Map<string, Promise<Base>>();
// ogni maglia viene portata nello spazio del personaggio in piedi: così viso, abiti e capelli si
// trasformano con le stesse misure e la stessa funzione
const loadBase = (f: Fig) => once(bases, f, async () => {
  const l = new GLTFLoader();
  l.setMeshoptDecoder(MeshoptDecoder);
  const scene = (await l.loadAsync(`${DIR()}${f}.glb`)).scene;
  dequantize(scene);
  // gli abiti e la pelle del corpo arrivano dai file .capo: del file di base restano viso, occhi, denti e mani
  const drop: THREE.Object3D[] = [];
  scene.traverse((o: any) => {
    if (!o.isSkinnedMesh) return;
    const k = kind(o.material.name);
    if (k === 'abito') drop.push(o);
    if (k !== 'corpo') return;
    const g = o.geometry as THREE.BufferGeometry, hand = o.skeleton.bones.map((b: THREE.Bone) => /hand|lowerarm|thumb|index|middle|ring|pinky/i.test(b.name)), J = g.attributes.skinIndex, W = g.attributes.skinWeight, I = g.index!, keep: number[] = [];
    const ok = (i: number) => { let w = 0; for (let c = 0; c < 4; c++) if (hand[J.getComponent(i, c)]) w += W.getComponent(i, c); return w > 0.5; };
    for (let t = 0; t < I.count; t += 3) { const q = [I.getX(t), I.getX(t + 1), I.getX(t + 2)]; if (q.every(ok)) keep.push(...q); }
    g.setIndex(keep);
  });
  scene.updateMatrixWorld(true);
  const inv = new THREE.Matrix4(), M = new THREE.Matrix4(), v = new THREE.Vector3();
  scene.traverse((o: any) => {
    if (!o.isSkinnedMesh) return;
    const sk = o.skeleton as THREE.Skeleton;
    M.multiplyMatrices(sk.bones[0].matrixWorld, sk.boneInverses[0]).multiply(o.bindMatrix);
    inv.copy(M).invert();
    const g = o.geometry as THREE.BufferGeometry;
    for (const list of Object.values(g.morphAttributes)) for (const a of list!) { const e = M.elements; for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a as any, i); (a as any).setXYZ(i, e[0] * v.x + e[4] * v.y + e[8] * v.z, e[1] * v.x + e[5] * v.y + e[9] * v.z, e[2] * v.x + e[6] * v.y + e[10] * v.z); } }
    g.morphTargetsRelative = true;
    g.applyMatrix4(M);
    o.bind(new THREE.Skeleton(sk.bones, sk.boneInverses.map((b) => b.clone().multiply(o.bindMatrix).multiply(inv))), new THREE.Matrix4());
  });
  unifySkeletons(scene);
  for (const o of drop) o.removeFromParent();
  scene.updateMatrixWorld(true);
  const bones = new Map<string, THREE.Vector3>();
  for (const n of Object.values(MH_MAP)) bones.set(n, scene.getObjectByName(n)!.getWorldPosition(new THREE.Vector3()));
  return { scene, near: new WeakMap(), bones };
});

// normali rifatte dopo la trasformazione, senza cuciture dove la maglia è tagliata per le texture
function fixNormals(g: THREE.BufferGeometry, before: Float32Array, weld: Int32Array | null) {
  const n = g.attributes.normal as THREE.BufferAttribute, p = g.attributes.position as THREE.BufferAttribute, I = g.index!, cnt = p.count;
  const id = weld || Int32Array.from({ length: cnt }, (_, i) => i);
  let mx = 0; for (let i = 0; i < cnt; i++) if (id[i] > mx) mx = id[i];
  const calc = (a: ArrayLike<number>) => {
    const o = new Float32Array((mx + 1) * 3);
    for (let t = 0; t < I.count; t += 3) {
      const i = I.getX(t), j = I.getX(t + 1), k = I.getX(t + 2);
      const ax = a[j * 3] - a[i * 3], ay = a[j * 3 + 1] - a[i * 3 + 1], az = a[j * 3 + 2] - a[i * 3 + 2], bx = a[k * 3] - a[i * 3], by = a[k * 3 + 1] - a[i * 3 + 1], bz = a[k * 3 + 2] - a[i * 3 + 2];
      const x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx;
      for (const q of [id[i], id[j], id[k]]) if (q >= 0) { o[q * 3] += x; o[q * 3 + 1] += y; o[q * 3 + 2] += z; }
    }
    for (let i = 0; i < o.length; i += 3) { const l = Math.hypot(o[i], o[i + 1], o[i + 2]) || 1; o[i] /= l; o[i + 1] /= l; o[i + 2] /= l; }
    return o;
  };
  const A = calc(before), B = calc(p.array);
  for (let i = 0; i < cnt; i++) { const q = id[i] * 3; if (q < 0) continue; const x = n.getX(i) + B[q] - A[q], y = n.getY(i) + B[q + 1] - A[q + 1], z = n.getZ(i) + B[q + 2] - A[q + 2], l = Math.hypot(x, y, z) || 1; n.setXYZ(i, x / l, y / l, z / l); }
}

// ---------------------------------------------------------------- pelle del corpo e abiti
const capi = new Map<string, Promise<Capo>>();
const loadCapo = (f: Fig, n: string) => once(capi, f + n, () => getGz(`${f}-${n}.capo`).then(readCapo));
const pixels = async (f: string, size: number) => { const im = await loadImg(f), [, x] = canvas(size); x.imageSmoothingQuality = 'high'; x.drawImage(im, 0, 0, size, size); return x.getImageData(0, 0, size, size); };
const cloths = new Map<string, Promise<THREE.Texture>>();
const cloth = (key: string, f: () => Promise<THREE.Texture>) => { const r = once(cloths, key, f); if (cloths.size > 24) cloths.delete(cloths.keys().next().value!); return r; };
// colore della pelle dove finisce il viso: il corpo riparte da lì (gtex.py)
const NECK: Record<Fig, Record<string, number[]>> = { donna: { chiara: [217, 178, 158], media: [176, 126, 98], scura: [79, 57, 42] }, uomo: { chiara: [227, 185, 159], media: [182, 132, 100], scura: [100, 67, 49] } };
// la carnagione chiara, con la luce addosso, tende al gesso: un filo più calda e densa
const WARM = new THREE.Color(0.92, 0.81, 0.74);
// capi nati dal cartamodello (tools/metahuman/cade.py): cuciture e impunture sono disegnate sul cartamodello stesso (tessuto.py)
const CUCITI = new Set(['donna', 'uomo'].flatMap((f) => ['sport', 'maglietta', 'felpa', 'camicia', 'camicia-corta', 'giacca', 'jeans', 'pantaloni', 'cargo', 'bermuda', 'pantaloncini', 'minigonna', 'gonna', 'gonna-lunga', 'blazer', 'canotta'].map((c) => `${f}-${c}`)));
const FLIPPED = /stringate|blazer|cappello/;

const STRATI = new Map<string, [Capo, Capo]>(); // gonna e maglia sopra, per coppia
const SOTTO = new Map<Fig, [Capo, Uint32Array]>(); // la camicia dentro la giacca elegante
const TUCKED = new Map<string, Capo>(); // capi infilati nei pantaloni, per coppia
// Il bordo di un capo visto di taglio non è il rovescio della stoffa: senza questo, sul lato in ombra
// i triangoli appena girati prendono la luce e disegnano un filo bianco attorno alla persona.
const clothEdges = (sh: { fragmentShader: string }) => {
  sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace(
    'gl_FrontFacing ? 1.0 : - 1.0', 'gl_FrontFacing || dot( normalize( vNormal ), normalize( vViewPosition ) ) > - 0.35 ? 1.0 : - 1.0'));
};

async function dress(look: Look, fig: Fig, tone: string, light: boolean) {
  const o = outfitOf(look, fig), size = light ? 1024 : 2048;
  type Pezzo = { c: Capo; name: string; file: string; idx: Uint32Array; mat: THREE.MeshStandardMaterial };
  // color carne: come l'intimo usato sul set, segue carnagione e tono della pelle
  const carne = () => {
    const [r, g, b] = NECK[fig][tone].map((v) => v / 255), c = new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace), k = look.skinLight || 0;
    if (tone === 'chiara') c.multiply(WARM);
    c.multiplyScalar((1 + k * (k >= 0 ? 0.35 : 0.45)) * 0.88);
    return '#' + c.getHexString();
  };
  const under = { nero: '#19191b', bianco: '#ebe8e2', carne: carne() }[look.under || ''] || (tone === 'scura' ? '#ebe8e2' : '#2a2a2e');
  const want: { f: string; t?: string; col?: boolean; color: string; pat: any; rough: number; slot: string }[] = [];
  const gonna = /gonna/.test(o.bot.id);
  const sculpture = look.under === 'scultura' && !o.top.id && !o.bot.id;
  if (!sculpture && (!o.bot.id || gonna)) want.push({ f: 'slip', color: under, pat: 'unita', rough: 0.8, slot: 'intimo' });
  if (!sculpture && !o.top.id && fig === 'donna') want.push({ f: 'sport', color: under, pat: 'unita', rough: 0.8, slot: 'intimo' });
  if (o.bot.id) want.push({ f: o.bot.f || o.bot.id, t: CUCITI.has(`${fig}-${o.bot.f || o.bot.id}`) ? `${fig}-${o.bot.id}` : o.bot.t, col: o.bot.col, color: o.botColor, pat: o.botPat, rough: o.bot.rough || 0.85, slot: 'sotto' });
  // sotto la giacca elegante c'è una camicia vera, di cui si vedono il colletto e il davanti
  if (o.top.id === 'blazer') want.push({ f: 'camicia', t: `${fig}-camicia`, col: true, color: '#eceae6', pat: 'unita', rough: 0.8, slot: 'camicia' });
  if (o.top.id) want.push({ f: o.top.f || o.top.id, t: CUCITI.has(`${fig}-${o.top.f || o.top.id}`) ? `${fig}-${o.top.id}` : o.top.tu && fig === 'donna' ? undefined : o.top.t, col: o.top.col, color: o.topColor, pat: o.topPat, rough: o.top.rough || 0.85, slot: 'sopra' });
  if (o.shoes.id) want.push({ f: o.shoes.id, t: o.shoes.t, col: o.shoes.col, color: o.shoesColor, pat: o.shoesPat, rough: o.shoes.rough || 0.42, slot: 'scarpe' });
  if (look.hat) want.push({ f: 'cappello', t: 'cappello', color: '#4a4038', pat: 'melange', rough: 0.9, slot: 'cappello' });
  const [pelle, piedi, skinMap, skinNor, ...cc] = await Promise.all([loadCapo(fig, 'pelle'), loadCapo(fig, 'piedi'), texOf('pelle-c.webp'), texOf('pelle-n.webp', false), ...want.map((w) => loadCapo(fig, w.f))]) as [Capo, Capo, THREE.Texture, THREE.Texture, ...Capo[]];
  for (const t of [skinMap, skinNor]) if (t.wrapS !== THREE.RepeatWrapping) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.needsUpdate = true; }
  const out: Pezzo[] = [];
  const mats = await Promise.all(want.map(async (w, i) => {
    const c = cc[i], m = new THREE.MeshStandardMaterial({ roughness: w.rough, metalness: 0, side: THREE.DoubleSide });
    m.onBeforeCompile = clothEdges; m.customProgramCacheKey = () => 'stoffa';
    m.map = await cloth([w.t, w.col, w.color, w.pat, c.metri, size].join(), async () => fabric(w.color, w.pat, c.metri, size, w.t ? await pixels(`capo-${w.t}-c.webp`, size) : null, w.col ? await pixels(`capo-${w.t}-col.webp`, size) : null, w.t === 'blazer', /sneakers|jeans$|pantaloni$|cargo$|bermuda$|pantaloncini$|-camicia|-giacca|-blazer/.test(w.t || '')));
    if (w.t && w.t !== 'cappello') { m.normalMap = await texOf(`capo-${w.t}-n.webp`, false); if (FLIPPED.test(w.t)) m.normalScale.set(1, -1); }
    m.userData.mh = 'abito'; m.name = w.slot;
    return m;
  }));
  // gli strati: chi sta dentro si taglia sotto chi sta fuori
  const at = (s: string) => want.findIndex((w) => w.slot === s), S = at('sopra'), B = at('sotto'), Z = at('scarpe');
  const idx = cc.map((c) => c.idx), H = 0.2;
  if (S >= 0 && B >= 0) {
    if (o.top.dentro || (gonna && o.top.id === 'maglietta')) {
      const key = [fig, want[S].f, want[B].f].join(); if (!TUCKED.has(key)) TUCKED.set(key, tuck(cc[S], cc[B], H)); cc[S] = TUCKED.get(key)!;
      idx[S] = trim(cc[S], idx[S], rim(cc[B], 1, 0, H).map((v) => v - 0.03), false, 0, H);
    }
    else {
      // sotto la maglia la gonna aderisce ai fianchi: lì la vita dell'intimo non deve spuntare
      if (gonna) idx[0] = trim(cc[0], idx[0], new Float32Array(48).fill(0.9), true, 0, H);
      const key = ['sotto', fig, want[S].f, want[B].f].join(); if (!STRATI.has(key)) STRATI.set(key, gonna ? press(cc[B], cc[S], pelle, H) : [cc[B], over(cc[B], cc[S], H)]); [cc[B], cc[S]] = STRATI.get(key)!;
      idx[B] = trim(cc[B], idx[B], rim(cc[S], -1, 0, H).map((v) => v + (gonna ? 0.05 : 0.018)), true, 0, H);
    }
  }
  const C = at('camicia'); if (C >= 0) { let u = SOTTO.get(fig); if (!u) SOTTO.set(fig, u = underJacket(cc[C], idx[C], cc[S])); [cc[C], idx[C]] = u; }
  if (Z >= 0 && B >= 0 && cc[B] && /^(jeans|pantaloni|cargo)$/.test(want[B].f)) {
    let hem = Infinity; for (let i = 0; i < cc[B].n; i++) hem = Math.min(hem, cc[B].pos[i * 3 + 1]);
    idx[Z] = trim(cc[Z], idx[Z], new Float32Array(48).fill(hem + 0.035), true, 0, 9);
  }
  want.forEach((w, i) => out.push({ c: cc[i], file: w.f, name: w.slot === 'scarpe' ? 'scarpe' : 'abito', idx: idx[i], mat: mats[i] }));
  // le stringate hanno il calzino attaccato: è stoffa scura, non cuoio
  if (Z >= 0 && want[Z].f === 'stringate') {
    const [scarpa, calza] = sock(cc[Z], idx[Z]); out[out.length - 1 - (want.length - 1 - Z)].idx = scarpa;
    if (calza.length) out.push({ c: cc[Z], file: 'stringate', name: 'scarpe', idx: calza, mat: SOCK });
  }
  // pelle: solo dove nessun capo la copre
  const n0 = Math.ceil(pelle.n / 8), hide = (c: Capo, off: number) => {
    const h = new Uint8Array(c.n);
    want.forEach((w, k) => { if (w.slot === 'cappello') return; const m = cc[k].mask; for (let i = 0; i < c.n; i++) if (m[off + (i >> 3)] & (1 << (i & 7))) h[i] = 1; });
    const keep: number[] = [];
    for (let t = 0; t < c.idx.length; t += 3) if (!(h[c.idx[t]] && h[c.idx[t + 1]] && h[c.idx[t + 2]])) keep.push(c.idx[t], c.idx[t + 1], c.idx[t + 2]);
    return new Uint32Array(keep);
  };
  const [r, g, b] = NECK[fig][tone].map((v) => v / 255), base = new THREE.Color().setRGB(r, g, b, THREE.SRGBColorSpace).multiplyScalar(1 / 0.2159);
  if (tone === 'chiara') base.multiply(WARM);
  const sm = new THREE.MeshStandardMaterial({ map: skinMap, normalMap: skinNor, roughness: 0.52, metalness: 0, color: base });
  sm.normalScale.set(0.5, 0.5); sm.userData.mh = 'corpo'; sm.name = 'corpo';
  out.push({ c: pelle, file: 'pelle', name: 'pelle', idx: hide(pelle, 0), mat: sm });
  const feet = o.shoes.id && o.shoes.id !== 'sneakers' ? new Uint32Array(0) : hide(piedi, n0);
  if (feet.length) out.push({ c: piedi, file: 'piedi', name: 'piedi', idx: feet, mat: sm });
  // anche la maglia del viso scende fin sul petto: sotto gli abiti si toglie
  const n1 = n0 + Math.ceil(piedi.n / 8), masks = cc.filter((_, k) => want[k].slot !== 'cappello').map((c) => c.mask);
  const chest = (i: number) => i >= 0 && masks.some((m) => m[n1 + (i >> 3)] & (1 << (i & 7)));
  return { out, chest, sculpture };
}

const SOCK = new THREE.MeshStandardMaterial({ color: '#1d1e22', roughness: 0.95, metalness: 0, side: THREE.DoubleSide, name: 'calzino' });
SOCK.userData.mh = 'abito';
// il calzino è il pezzo separato della scarpa che sale sulla caviglia
function sock(c: Capo, idx: Uint32Array): [Uint32Array, Uint32Array] {
  const p = Int32Array.from({ length: c.n }, (_, i) => i), top = (i: number): number => { while (p[i] !== i) i = p[i] = p[p[i]]; return i; };
  for (let t = 0; t < c.idx.length; t += 3) for (let k = 1; k < 3; k++) p[top(c.weld[c.idx[t]])] = top(c.weld[c.idx[t + k]]);
  let hi = -Infinity; const alto = new Map<number, number>();
  for (let i = 0; i < c.n; i++) { const r = top(c.weld[i]), y = c.pos[i * 3 + 1]; hi = Math.max(hi, y); alto.set(r, Math.max(alto.get(r) ?? -Infinity, y)); }
  const a: number[] = [], b: number[] = [];
  for (let t = 0; t < idx.length; t += 3) (alto.get(top(c.weld[idx[t]]))! > hi - 0.04 ? b : a).push(idx[t], idx[t + 1], idx[t + 2]);
  return a.length ? [new Uint32Array(a), new Uint32Array(b)] : [idx, new Uint32Array()];
}

// attorno al collo il viso ha pesi suoi sulle ossa: il corpo e gli abiti che lo toccano li prendono da lui,
// altrimenti muovendo le braccia la pelle del petto passerebbe attraverso la stoffa
type Rig = { joints: string[]; ji: Uint16Array; jw: Float32Array };
const rigs = new Map<string, Rig>();
function neckRig(key: string, c: Capo, scene: THREE.Object3D, face: FaceField): Rig {
  const old = rigs.get(key); if (old) return old;
  let head: any; scene.traverse((o: any) => { if (o.isSkinnedMesh && kind(o.material.name) === 'viso' && (!head || o.geometry.attributes.position.count > head.geometry.attributes.position.count)) head = o; });
  const g = head.geometry as THREE.BufferGeometry, J = g.attributes.skinIndex, W = g.attributes.skinWeight, inv = new Int32Array(face.n).fill(-1), bind = face.bind(g.attributes.position.array);
  bind.forEach((v, i) => { if (v >= 0) inv[v] = i; });
  const joints = [...c.joints], id = new Map(joints.map((n, i) => [n, i])), ji = Uint16Array.from(c.ji), jw = Float32Array.from(c.jw, (v) => v / 255);
  const fj = head.skeleton.bones.map((b: THREE.Bone) => { if (!id.has(b.name)) { id.set(b.name, joints.length); joints.push(b.name); } return id.get(b.name)!; });
  for (let i = 0; i < c.n; i++) {
    // appena sotto il bordo del viso si sfuma lo stesso: un taglio netto farebbe uno scalino sulla spalla quando il braccio si alza
    const y = c.pos[i * 3 + 1], v = c.near![i] >= 0 || y > face.fondo + 0.25 || y < face.fondo - 0.08 ? c.near![i] : (face.coarse || face).nearest(c.pos[i * 3], y, c.pos[i * 3 + 2], 7), f = v >= 0 ? inv[v] : -1;
    if (f < 0) continue;
    const d = Math.hypot(c.pos[i * 3] - face.pos[v * 3], c.pos[i * 3 + 1] - face.pos[v * 3 + 1], c.pos[i * 3 + 2] - face.pos[v * 3 + 2]), k = 1 - sm(d, 0.012, 0.08);
    if (k <= 0) continue;
    const m = new Map<number, number>();
    for (let q = 0; q < 4; q++) { const a = ji[i * 4 + q], b = fj[J.getComponent(f, q)]; m.set(a, (m.get(a) || 0) + jw[i * 4 + q] * (1 - k)); m.set(b, (m.get(b) || 0) + W.getComponent(f, q) * k); }
    const l = [...m].sort((a, b) => b[1] - a[1]).slice(0, 4), t = l.reduce((a, b) => a + b[1], 0) || 1;
    for (let q = 0; q < 4; q++) { ji[i * 4 + q] = l[q]?.[0] ?? 0; jw[i * 4 + q] = (l[q]?.[1] ?? 0) / t; }
  }
  const r = { joints, ji, jw }; rigs.set(key, r); return r;
}

// la stoffa non cambia ossa da un punto all'altro: i pesi si sfumano lungo la maglia, così gli orli restano dritti in ogni posa
function smoothRig(key: string, r: Rig, c: Capo, giri: number): Rig {
  const old = rigs.get(key); if (old) return old;
  const m = r.joints.length, W = c.weld; let n = 0; for (let i = 0; i < c.n; i++) n = Math.max(n, W[i] + 1);
  let a = new Float32Array(n * m), b = new Float32Array(n * m); const q = new Float32Array(n);
  for (let i = 0; i < c.n; i++) { q[W[i]]++; for (let k = 0; k < 4; k++) a[W[i] * m + r.ji[i * 4 + k]] += r.jw[i * 4 + k]; }
  for (let i = 0; i < n; i++) if (q[i]) for (let k = 0; k < m; k++) a[i * m + k] /= q[i];
  const E: number[] = []; for (let t = 0; t < c.idx.length; t += 3) for (let k = 0; k < 3; k++) { const x = W[c.idx[t + k]], y = W[c.idx[t + (k + 1) % 3]]; if (x !== y) E.push(x, y); }
  for (let g = 0; g < giri; g++) {
    b.set(a); q.fill(1);
    for (let e = 0; e < E.length; e += 2) { const x = E[e], y = E[e + 1]; q[x]++; q[y]++; for (let k = 0; k < m; k++) { b[x * m + k] += a[y * m + k]; b[y * m + k] += a[x * m + k]; } }
    for (let i = 0; i < n; i++) for (let k = 0; k < m; k++) b[i * m + k] /= q[i];
    [a, b] = [b, a];
  }
  const ji = new Uint16Array(c.n * 4), jw = new Float32Array(c.n * 4);
  for (let i = 0; i < c.n; i++) {
    const o = W[i] * m; let t = 0;
    for (let k = 0; k < m; k++) { const w = a[o + k]; for (let s = 0; s < 4; s++) if (w > jw[i * 4 + s]) { for (let z = 3; z > s; z--) { jw[i * 4 + z] = jw[i * 4 + z - 1]; ji[i * 4 + z] = ji[i * 4 + z - 1]; } jw[i * 4 + s] = w; ji[i * 4 + s] = k; break; } }
    for (let s = 0; s < 4; s++) t += jw[i * 4 + s]; for (let s = 0; s < 4; s++) jw[i * 4 + s] /= t || 1;
  }
  const o = { joints: r.joints, ji, jw }; rigs.set(key, o); return o;
}

// per ogni punto di un capo aderente, la pelle che ha sotto: mai quella del braccio che gli sta di fianco
function onSkin(c: Capo, g: Capo, vicino = 0.014, lontano = 0.03): Capo {
  if (c.segue) return c;
  const R = lontano, cell = new Map<number, number[]>(), id = (x: number, y: number, z: number) => (Math.floor(x / R) + 200) * 160000 + (Math.floor(y / R) + 200) * 400 + Math.floor(z / R) + 200;
  const braccio = g.joints.map((n) => /upperarm|lowerarm|hand/.test(n));
  for (let i = 0; i < g.n; i++) { let w = 0; for (let q = 0; q < 4; q++) if (braccio[g.ji[i * 4 + q]]) w += g.jw[i * 4 + q]; if (w > 127) continue; const k = id(g.pos[i * 3], g.pos[i * 3 + 1], g.pos[i * 3 + 2]); (cell.get(k) || cell.set(k, []).get(k)!).push(i); }
  const j = new Int32Array(c.n).fill(-1), k = new Float32Array(c.n);
  for (let i = 0; i < c.n; i++) {
    const x = c.pos[i * 3], y = c.pos[i * 3 + 1], z = c.pos[i * 3 + 2]; let m = R * R;
    for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (let e = -1; e < 2; e++) for (const v of cell.get(id(x + a * R, y + b * R, z + e * R)) || []) { const p = g.pos[v * 3] - x, q = g.pos[v * 3 + 1] - y, r = g.pos[v * 3 + 2] - z, d = p * p + q * q + r * r; if (d < m) { m = d; j[i] = v; } }
    k[i] = j[i] < 0 ? 0 : 1 - sm(Math.sqrt(m), vicino, lontano);
  }
  c.segue = { g, j, k }; return c;
}

// un capo prende le ossa di quello che ha accanto: la camicia dalla giacca, la canotta dalla pelle
function followRig(key: string, sotto: string, own: Rig, c: Capo, scene: THREE.Object3D, face: FaceField): Rig {
  const old = rigs.get(key); if (old) return old;
  const { g, j, k } = c.segue!; if (!g.near) g.near = face.bind(g.pos);
  let up = neckRig(sotto, g, scene, face); if (sotto.endsWith('blazer')) up = smoothRig(sotto + '-liscio', up, g, 6);
  const joints = [...own.joints], id = new Map(joints.map((n, i) => [n, i])), ji = own.ji.slice(), jw = own.jw.slice();
  const map = up.joints.map((n) => { if (!id.has(n)) { id.set(n, joints.length); joints.push(n); } return id.get(n)!; });
  for (let i = 0; i < c.n; i++) {
    if (j[i] < 0 || k[i] <= 0) continue;
    const m = new Map<number, number>();
    for (let q = 0; q < 4; q++) { const a = ji[i * 4 + q], b = map[up.ji[j[i] * 4 + q]]; m.set(a, (m.get(a) || 0) + jw[i * 4 + q] * (1 - k[i])); m.set(b, (m.get(b) || 0) + up.jw[j[i] * 4 + q] * k[i]); }
    const l = [...m].sort((a, b) => b[1] - a[1]).slice(0, 4), t = l.reduce((a, b) => a + b[1], 0) || 1;
    for (let q = 0; q < 4; q++) { ji[i * 4 + q] = l[q]?.[0] ?? 0; jw[i * 4 + q] = (l[q]?.[1] ?? 0) / t; }
  }
  const r = { joints, ji, jw }; rigs.set(key, r); return r;
}

// il cappello, per ogni direzione: raggio della calotta e quota dove comincia la falda
type Falda = { x: number; z: number; at: (a: number) => [number, number] };
function brim(p: Float32Array): Falda {
  let lo = Infinity, hi = -Infinity, x = 0, z = 0, n = 0; const B = 36;
  for (let i = 1; i < p.length; i += 3) { lo = Math.min(lo, p[i]); hi = Math.max(hi, p[i]); }
  for (let i = 0; i < p.length; i += 3) if (p[i + 1] > lo + (hi - lo) * 0.45 && p[i + 1] < lo + (hi - lo) * 0.75) { x += p[i]; z += p[i + 2]; n++; }
  x /= n || 1; z /= n || 1;
  const R = new Float32Array(B).fill(Infinity), Y = new Float32Array(B).fill(-Infinity), bin = (i: number) => Math.floor(((Math.atan2(p[i] - x, p[i + 2] - z) / (2 * Math.PI) + 1) % 1) * B) % B;
  for (let i = 0; i < p.length; i += 3) { const h = p[i + 1] - lo; if (h > 0.03 && h < 0.07) { const b = bin(i); R[b] = Math.min(R[b], Math.hypot(p[i] - x, p[i + 2] - z)); } }
  const fin = [...R].filter(isFinite).sort((a, b) => a - b), med = fin[fin.length >> 1] || 0.09; for (let b = 0; b < B; b++) if (!isFinite(R[b])) R[b] = med;
  for (let i = 0; i < p.length; i += 3) { const b = bin(i), r = Math.hypot(p[i] - x, p[i + 2] - z); if (r > R[b] + 0.012 && r < R[b] + 0.035) Y[b] = Math.max(Y[b], p[i + 1]); }
  for (let b = 0; b < B; b++) if (!isFinite(Y[b])) Y[b] = lo + 0.02;
  return { x, z, at: (a) => { const u = ((a / (2 * Math.PI) + 1) % 1) * B - 0.5, i = Math.floor(u), f = u - i, q = (i + B) % B, w = (i + 1) % B; return [R[q] * (1 - f) + R[w] * f, Y[q] * (1 - f) + Y[w] * f]; } };
}

// Bassorilievo nel riferimento della maglia adulta, prima delle pose.
// Nessun pezzo sovrapposto: i punti conservano i pesi originali.
function sculptBody(rest: Float32Array, p: Float32Array) {
  for (let i = 0; i < p.length; i += 3) {
    const x = Math.abs(rest[i]), y = rest[i + 1], z = rest[i + 2];
    if (z > 0.065 && y > 1.19 && y < 1.28) {
      const r = Math.hypot(x - 0.061, y - 1.234);
      p[i + 2] += 0.0015 * bump(r, 0, 0.014) + 0.004 * bump(r, 0, 0.004);
    }
    if (x < 0.035 && y > 0.79 && y < 0.90 && z > 0) {
      const fade = sm(z, 0, 0.018) * bump(y, 0.831, 0.018);
      const relief = fade * (0.004 * bump(x, 0.008, 0.006) - 0.0015 * bump(x, 0, 0.003));
      p[i + 1] -= relief * 0.6;
      p[i + 2] += relief * 0.8;
    }
  }
}

// costruisce il personaggio a riposo: pronto per prepare() di figure.ts con MH_MAP
export async function buildMetaHuman(look: Look, fig: Fig = 'donna', skin = 'chiara', q: Quality = getQuality()): Promise<THREE.Group> {
  const style = hairOf(look, fig), light = q === 'light', size = light ? 1024 : 2048;
  const tone = ['chiara', 'media', 'scura'].includes(skin) ? skin : 'media';
  const age = Math.max(0, look.age), hairHex = look.hairColor || '#3b2a20';
  const beard = fig === 'uomo' ? look.beard || 0 : 0;
  const [base, face, cards, lashCards, browCards, hairs, wear, tSkin, tNor, tBody, tEye, tRough] = await Promise.all([
    loadBase(fig), loadFace(fig), style ? loadCards(`${fig}-${FILE_TAGLIO[style] ?? style}`) : null, loadCards(`${fig}-ciglia`), loadCards(`${fig}-sop-${BROW_SHAPE[look.brows] ?? 'larghe'}`), beard ? Promise.all([loadCards('uomo-barba'), loadCards('uomo-barba_lunga')]) : null, dress(look, fig, tone, light),
    skinTex(fig, tone, hairHex, !style, beard ? 0.22 + beard * 0.5 : 0, 0, age, size), normalTex(fig, age), texOf(`${fig}-corpo-${tone}.webp`), texOf(`occhi-${look.eyes || 'brown'}.webp`), style ? roughTex(fig) : null,
  ]);
  if (!tEye.userData.ok) { tEye.repeat.set(1.28, 1.28); tEye.offset.set(-0.14, -0.14); tEye.userData.ok = true; }
  const group = new THREE.Group();
  const scene = SkeletonUtils.clone(base.scene);
  group.add(scene);
  const D = face.delta(faceWeights(look, fig)), bf = bodyField(look, fig, base.bones), t = [0, 0, 0];
  const move = (p: Float32Array, near: Int32Array) => {
    for (let i = 0; i < p.length; i += 3) {
      const k = near[i / 3] * 3;
      if (bf) { bf(p, i, t); p[i] += t[0]; p[i + 1] += t[1]; p[i + 2] += t[2]; }
      if (k >= 0) { p[i] += D[k]; p[i + 1] += D[k + 1]; p[i + 2] += D[k + 2]; }
    }
  };
  // spostamento medio attorno a un punto: occhi e denti sono rigidi
  const rigid = (c: number[], r: number) => {
    const o = [0, 0, 0]; let n = 0;
    for (let i = 0; i < face.n; i++) if ((face.pos[i * 3] - c[0]) ** 2 + (face.pos[i * 3 + 1] - c[1]) ** 2 + (face.pos[i * 3 + 2] - c[2]) ** 2 < r * r) { n++; for (let k = 0; k < 3; k++) o[k] += D[i * 3 + k]; }
    return o.map((v) => v / Math.max(1, n));
  };
  const ex = EXPR[look.expr] || {}, lids = look.s?.palpebre || 0;
  scene.traverse((o: any) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    o.frustumCulled = false;
    const m = (o.material as THREE.MeshStandardMaterial).clone(), k = kind(m.name);
    m.userData.mh = k;
    const src = o.geometry as THREE.BufferGeometry, pos = src.attributes.position as THREE.BufferAttribute;
    if (k === 'viso' || k === 'corpo') {
      if (k === 'viso' || bf) {
        if (!base.near.has(src)) base.near.set(src, k === 'viso' ? face.bind(pos.array) : new Int32Array(pos.count).fill(-1));
        const near = base.near.get(src)!, g = src.clone();
        move((g.attributes.position as THREE.BufferAttribute).array as Float32Array, near);
        fixNormals(g, pos.array as Float32Array, k === 'viso' ? near : null);
        if (k === 'viso') { const I = g.index!, keep: number[] = []; for (let t = 0; t < I.count; t += 3) { const a = I.getX(t), b = I.getX(t + 1), c = I.getX(t + 2); if (!(wear.chest(near[a]) && wear.chest(near[b]) && wear.chest(near[c]))) keep.push(a, b, c); } g.setIndex(keep); }
        o.geometry = g;
      }
    } else {
      const g = src.clone(), a = (g.attributes.position as THREE.BufferAttribute).array as Float32Array;
      let cx = 0; for (let i = 0; i < a.length; i += 3) cx += a[i]; cx /= a.length / 3;
      const d = k === 'occhio' ? rigid([Math.sign(cx) * face.eye[0], face.eye[1], face.eye[2]], 0.016) : rigid(face.mouth, 0.02);
      for (let i = 0; i < a.length; i += 3) { a[i] += d[0]; a[i + 1] += d[1]; a[i + 2] += d[2]; }
      o.geometry = g;
    }
    if (k === 'viso' || k === 'corpo') {
      m.map = k === 'viso' ? tSkin : tBody;
      if (k === 'viso') { m.normalMap = tNor; m.normalScale.set(0.9, 0.9); }
      m.roughness = 0.5; m.metalness = 0; m.color.set('#ffffff'); if (tone === 'chiara') m.color.copy(WARM);
      if (k === 'viso' && tRough) { m.roughnessMap = tRough; m.roughness = 1; }
      // pelle: il path tracer la riconosce e ammorbidisce il passaggio luce/ombra (vedi Engine.initPT)
      (m as any).attenuationDistance = SKIN_MARK;
      if (look.skinLight) m.color.multiplyScalar(look.skinLight >= 0 ? 1 + look.skinLight * 0.35 : 1 + look.skinLight * 0.45);
      if (k === 'corpo') o.name = 'mani';
    } else if (k === 'occhio') {
      // Ombra morbida della palpebra superiore sulla sclera. Rimane
      // solidale con l'occhio nelle pose, anche nello scatto.
      const shade = new Float32Array(pos.count * 3);
      for (let i = 0; i < pos.count; i++) {
        const y = pos.getY(i) - face.eye[1];
        const v = 0.94 - 0.35 * sm(y, 0.0005, 0.006);
        shade.fill(v, i * 3, i * 3 + 3);
      }
      o.geometry.setAttribute('color', new THREE.BufferAttribute(shade, 3));
      m.vertexColors = true;
      m.map = tEye; m.color.set('#fffaf7'); m.roughness = 0.15;
    }
    o.material = m;
    if (o.morphTargetDictionary && o.morphTargetInfluences) {
      o.morphTargetInfluences.fill(0);
      const put = (n: string, v: number) => { const i = o.morphTargetDictionary[n]; if (i !== undefined) o.morphTargetInfluences[i] += v; };
      for (const n in ex) put(n, ex[n]);
      for (const x of ['Left', 'Right']) put((lids > 0 ? 'eyeWide' : 'eyeSquint') + x, Math.abs(lids) * 0.7);
    }
  });
  // corpo e abiti: stesse trasformazioni del viso, stesse ossa
  const boneOf = (n: string) => scene.getObjectByName(n) as THREE.Bone;
  let falda: Falda | null = null;
  group.updateMatrixWorld(true);
  for (const { c, name, file, idx, mat } of wear.out) {
    if (!c.near) c.near = face.bind(c.pos);
    const g = new THREE.BufferGeometry(), p = c.pos.slice(), hat = mat.name === 'cappello';
    if (hat) c.near.fill(-1);
    move(p, c.near);
    if (wear.sculpture && fig === 'donna' && file === 'pelle') sculptBody(c.pos, p);
    g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    g.setAttribute('normal', new THREE.BufferAttribute(c.nor.slice(), 3));
    g.setAttribute('uv', new THREE.BufferAttribute(c.uv, 2));
    let rig = neckRig(fig + file + (file === 'camicia' && c.segue ? '-sotto' : ''), c, base.scene, face);
    if (file === 'camicia' && c.segue) rig = followRig(fig + 'segue', fig + 'blazer', rig, c, base.scene, face);
    const vicina = (a?: number, b?: number) => { rig = followRig(fig + file + '-pelle', fig + 'pelle', rig, onSkin(c, wear.out.find((o) => o.name === 'pelle')!.c, a, b), base.scene, face); };
    const elastico = file === 'canotta' || file === 'sport';
    if (elastico) vicina();
    // seduti, la coscia piega con la pelle: l'orlo corto deve piegare uguale o ci finisce dentro
    const corto = /^(pantaloncini|bermuda)$/.test(file);
    if (corto) vicina(0.03, 0.07);
    if (name === 'abito' && !hat) rig = smoothRig(fig + file + (c.segue ? '-sotto' : '') + '-liscio', rig, c, elastico ? 10 : corto ? 3 : 6);
    g.setAttribute('skinIndex', new THREE.BufferAttribute(rig.ji, 4));
    g.setAttribute('skinWeight', new THREE.BufferAttribute(rig.jw, 4));
    g.setIndex(new THREE.BufferAttribute(c.idx, 1));
    fixNormals(g, c.pos, c.weld);
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    if (hat) falda = brim(p);
    if (mat.userData.mh === 'corpo') { (mat as any).attenuationDistance = SKIN_MARK; if (look.skinLight && !mat.userData.lit) { mat.userData.lit = 1; mat.color.multiplyScalar(look.skinLight >= 0 ? 1 + look.skinLight * 0.35 : 1 + look.skinLight * 0.45); } }
    const mesh = new THREE.SkinnedMesh(g, mat), bones = rig.joints.map(boneOf);
    mesh.name = name; mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false;
    group.add(mesh);
    mesh.bind(new THREE.Skeleton(bones, bones.map((b) => b.matrixWorld.clone().invert())), new THREE.Matrix4());
  }
  // capelli e ciglia si attaccano all'osso della testa, così seguono le pose
  const head = scene.getObjectByName('head') as THREE.Bone;
  group.updateMatrixWorld(true);
  // le ciocche lunghe non sono un casco: sotto il mento seguono via via collo e busto, così restano posate sulle spalle
  // quando la testa si gira o si abbassa
  const hang = (g: THREE.BufferGeometry): THREE.Skeleton | null => {
    const at = (n: string) => boneOf(n).getWorldPosition(new THREE.Vector3()).y, hi = at('head') - 0.005, lo = at('neck_01') - 0.05, p = g.attributes.position;
    let min = Infinity; for (let i = 0; i < p.count; i++) min = Math.min(min, p.getY(i)); if (min > hi) return null;
    const ji = new Uint16Array(p.count * 4), jw = new Float32Array(p.count * 4);
    for (let i = 0; i < p.count; i++) {
      const t = sm(p.getY(i), lo, hi);
      const a = t * t, c = (1 - t) ** 2; ji.set([0, 1, 2, 0], i * 4); jw.set([a, 1 - a - c, c, 0], i * 4);
    }
    g.setAttribute('skinIndex', new THREE.BufferAttribute(ji, 4)); g.setAttribute('skinWeight', new THREE.BufferAttribute(jw, 4));
    const b = ['head', 'neck_01', 'spine_04'].map(boneOf); return new THREE.Skeleton(b, b.map((q) => q.matrixWorld.clone().invert()));
  };
  const addCards = async (k: Cards, name: string, hex: string, gain: number, corti = false) => {
    if (!k.near) { k.near = face.coarse!.bind(k.p); for (let i = 0; i < k.near.length; i++) if (k.near[i] < 0 && i) k.near[i] = k.near[i - 1]; }
    const p = k.p.slice(), g = new THREE.BufferGeometry(); move(p, k.near);
    g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.BufferAttribute(k.o.slice(), 3)); g.setAttribute('uv', new THREE.BufferAttribute(k.u, 2)); g.setAttribute('color', new THREE.BufferAttribute(k.c, 4)); 
    // sotto il cappello i capelli della calotta non ci sono; dal bordo in giù escono schiacciati e riprendono volume
    let ix = k.i;
    if (name === 'capelli' && falda) {
      const f = falda as Falda, su = new Uint8Array(k.p.length / 3);
      for (let i = 0; i < su.length; i++) {
        const x = p[i * 3] - f.x, z = p[i * 3 + 2] - f.z, [r, y] = f.at(Math.atan2(x, z)), giu = y - p[i * 3 + 1]; su[i] = giu < -0.004 ? 2 : giu < 0.002 ? 1 : 0;
        const d = Math.hypot(x, z), lim = r - 0.018 + Math.max(0, giu) * 1.1; if (d > lim) { p[i * 3] = f.x + (x * lim) / d; p[i * 3 + 2] = f.z + (z * lim) / d; }
      }
      const l: number[] = []; for (let i = 0; i < ix.length; i += 3) { const a = su[ix[i]], b = su[ix[i + 1]], c = su[ix[i + 2]]; if (!(a && b && c) && Math.max(a, b, c) < 2) l.push(ix[i], ix[i + 1], ix[i + 2]); }
      ix = new Uint32Array(l);
    }
    g.setIndex(new THREE.BufferAttribute(ix, 1));
    const sk = name === 'capelli' ? hang(g) : null;
    const put = (m: THREE.Material) => {
      const o = sk ? new THREE.SkinnedMesh(g, m) : new THREE.Mesh(g, m); o.frustumCulled = false; group.add(o); o.updateMatrixWorld(true);
      if (sk) (o as THREE.SkinnedMesh).bind(sk, new THREE.Matrix4()); else head.attach(o);
      return o;
    };
    const mesh = put(cardMat(hex, await texOf(`capelli-${k.tex}.webp`), name === 'capelli' ? name : 'peli', gain, corti)) as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
    mesh.name = name; mesh.castShadow = mesh.receiveShadow = true;
    // capelli: sopra le ciocche piene passa un velo sfumato, che scioglie i puntini lungo attaccatura, bordi e punte
    if ((name === 'capelli' || corti) && !light) {
      mesh.material.alphaTest = 0.5;
      const m = cardMat(hex, mesh.material.map!, name === 'capelli' ? name : 'peli', gain, corti) as THREE.MeshStandardMaterial;
      m.transparent = true; m.alphaTest = 0.03; m.alphaToCoverage = false; m.depthWrite = false;
      const v = put(m); v.name = 'velo'; v.userData.velo = true; v.receiveShadow = true; v.renderOrder = 1;
    }
  };
  if (cards) await addCards(cards, 'capelli', hairHex, 1.9, style === 'cortissimi');
  await addCards(browCards, 'sopracciglia', hairHex, 1.15);
  await addCards(lashCards, 'ciglia', fig === 'uomo' ? '#4a372c' : '#120c0a', 1);
  // la barba cresce con il cursore: prima ombra e punte corte, poi peli lunghi e fitti
  if (hairs) {
    // stesse ciocche in due lunghezze: il cursore passa dall'una all'altra
    const [a, b] = hairs, len = Math.max(0, (beard - 0.3) / 0.7), fit = Math.min(1, 0.35 + beard * 1.6);
    const p = a.p.map((v, i) => v + (b.p[i] - v) * len), tris = Math.floor(a.i.length / 72 * fit) * 72;
    await addCards({ ...a, p, i: a.i.subarray(0, tris), near: undefined }, 'barba', hairHex, 1.5, true);
  }
  if (wear.sculpture) {
    const clay = new THREE.MeshStandardMaterial({ color: '#bc7652', roughness: 0.89 });
    group.traverse((o) => {
      if (o instanceof THREE.Mesh && !o.material.userData.carta && o.material.userData.mh !== 'abito') o.material = clay;
    });
  }
  // una normale nulla diventa NaN nello shader e macchia lo scatto: se capita, guarda in su
  group.traverse((o: any) => {
    const n = o.geometry?.attributes?.normal as THREE.BufferAttribute | undefined;
    if (!n) return;
    for (let i = 0; i < n.count; i++) if (!(n.getX(i) ** 2 + n.getY(i) ** 2 + n.getZ(i) ** 2 > 1e-6)) n.setXYZ(i, 0, 1, 0);
  });
  group.updateMatrixWorld(true);
  return group;
}
