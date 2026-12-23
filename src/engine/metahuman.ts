// Personaggi realistici. Base MetaHuman (Epic Games, licenza gratuita sotto 1 M$ di ricavi, usabile in
// qualsiasi motore), forma del viso dal modello GNM di Google (Apache 2.0), capelli, ciglia, sopracciglia,
// carnagioni e rughe generati da tools/metahuman. Qui l'aspetto scelto nel creatore diventa una figura.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { Look } from './human';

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

function tintCloth(c: THREE.Color, hue: number, light: number) {
  if (!hue && !light) return c;
  const hsl = { h: 0, s: 0, l: 0 };
  c.getHSL(hsl);
  // il tessuto ha il colore nella texture: la tinta moltiplica, quindi si parte da un bianco colorato
  const t = new THREE.Color().setHSL(((hue / 360) % 1 + 1) % 1, hue ? 0.45 : 0, 1);
  const L = light >= 0 ? 1 + light * 0.9 : 1 + light * 0.75;
  return c.clone().multiply(t).multiplyScalar(L);
}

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
const DIR = () => `${import.meta.env.BASE_URL}human/mh/`;
const once = <T,>(m: Map<string, Promise<T>>, k: string, f: () => Promise<T>) => {
  if (!m.has(k)) m.set(k, f().catch((e) => { m.delete(k); throw e; }));
  return m.get(k)!;
};
async function getGz(name: string): Promise<ArrayBuffer> {
  const r = await fetch(DIR() + name);
  if (!r.ok) throw new Error(name);
  const b = await r.arrayBuffer(), h = new Uint8Array(b, 0, 2);
  if (h[0] !== 0x1f || h[1] !== 0x8b) return b; // qualche server la decomprime da sé
  return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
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

// ---------------------------------------------------------------- capelli: linee delle ciocche -> nastri
type Strands = { n: number; m: number; p: Float32Array; o: Int8Array; c: Uint8Array; w: Uint8Array; near?: Int32Array };
const strandCache = new Map<string, Promise<Strands>>();
const loadStrands = (name: string) => once(strandCache, name, async () => {
  const b = await getGz(`${name}.ciocche`), { h, at } = readHead(b), { n, m, lo, hi } = h;
  const q = new Int16Array(b, at, n * m * 3), p = new Float32Array(n * m * 3);
  for (let c = 0; c < 3; c++) { const acc = new Int32Array(n), k = (hi[c] - lo[c]) / 16383; for (let j = 0; j < m; j++) for (let i = 0; i < n; i++) { acc[i] += q[(j * 3 + c) * n + i]; p[(i * m + j) * 3 + c] = lo[c] + acc[i] * k; } }
  const oq = new Int8Array(b, at + n * m * 6, n * m * 3), o = new Int8Array(n * m * 3);
  for (let j = 0; j < m; j++) for (let c = 0; c < 3; c++) for (let i = 0; i < n; i++) o[(i * m + j) * 3 + c] = oq[(j * 3 + c) * n + i];
  const e = at + n * m * 9;
  return { n, m, p, o, c: new Uint8Array(b, e, n), w: new Uint8Array(b, e + n, n) };
});
const ramp = (t: number, x: number[], y: number[]) => { let i = 1; while (i < x.length - 1 && t > x[i]) i++; const f = Math.min(1, Math.max(0, (t - x[i - 1]) / (x[i] - x[i - 1]))); return y[i - 1] + (y[i] - y[i - 1]) * f; };
/** nastri sottili lungo le ciocche; keep = quota di ciocche (la versione leggera ne usa meno, più larghe) */
function ribbons(s: Strands, move: (p: Float32Array, near: Int32Array) => void, face: FaceField, keep: number, wide: number) {
  if (!s.near) {
    s.near = face.coarse!.bind(s.p);
    // i punti lontani dalla testa seguono quello prima di loro nella ciocca
    for (let i = 0; i < s.near.length; i++) if (s.near[i] < 0 && i % s.m) s.near[i] = s.near[i - 1];
  }
  const n = Math.round(s.n * keep), m = s.m, p = s.p.slice(0, n * m * 3);
  move(p, s.near);
  const V = new Float32Array(n * m * 6), N = new Float32Array(n * m * 6), C = new Float32Array(n * m * 8), I = new Uint32Array(n * (m - 1) * 6);
  const wp = Array.from({ length: m }, (_, j) => ramp(j / (m - 1), [0, 0.08, 0.7, 1], [0.5, 1, 1, 0.12]) * wide), cp = Array.from({ length: m }, (_, j) => ramp(j / (m - 1), [0, 0.15, 1], [0.65, 1, 1.25]));
  let k = 0;
  for (let i = 0; i < n; i++) {
    const w0 = s.w[i] * 1e-5, c0 = s.c[i] / 150;
    for (let j = 0; j < m; j++) {
      const a = (i * m + j) * 3, b = (i * m + Math.max(0, j - 1)) * 3, d = (i * m + Math.min(m - 1, j + 1)) * 3;
      let tx = p[d] - p[b], ty = p[d + 1] - p[b + 1], tz = p[d + 2] - p[b + 2]; const tl = Math.hypot(tx, ty, tz) || 1; tx /= tl; ty /= tl; tz /= tl;
      let ox = s.o[a] / 127, oy = s.o[a + 1] / 127, oz = s.o[a + 2] / 127;
      let sx = ty * oz - tz * oy, sy = tz * ox - tx * oz, sz = tx * oy - ty * ox; const sl = Math.hypot(sx, sy, sz) || 1; sx /= sl; sy /= sl; sz /= sl;
      ox = sy * tz - sz * ty; oy = sz * tx - sx * tz; oz = sx * ty - sy * tx;
      const w = w0 * wp[j], c = Math.min(1.4, c0 * cp[j]), q = (i * m + j) * 2;
      for (let e = 0; e < 2; e++) {
        const g = e ? 1 : -1, v = (q + e) * 3, u = (q + e) * 4;
        V[v] = p[a] + sx * w * g; V[v + 1] = p[a + 1] + sy * w * g; V[v + 2] = p[a + 2] + sz * w * g;
        const nx = ox + sx * 0.55 * g, ny = oy + sy * 0.55 * g, nz = oz + sz * 0.55 * g, nl = Math.hypot(nx, ny, nz) || 1;
        N[v] = nx / nl; N[v + 1] = ny / nl; N[v + 2] = nz / nl;
        C[u] = c / 1.4; C[u + 1] = c ** 1.04 / 1.4; C[u + 2] = c ** 1.1 / 1.4; C[u + 3] = 1;
      }
      if (j < m - 1) { I[k++] = q; I[k++] = q + 1; I[k++] = q + 2; I[k++] = q + 1; I[k++] = q + 3; I[k++] = q + 2; }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(V, 3)); g.setAttribute('normal', new THREE.BufferAttribute(N, 3)); g.setAttribute('color', new THREE.BufferAttribute(C, 4));
  // il path tracer unisce tutte le maglie: servono gli stessi attributi
  g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(n * m * 4), 2));
  g.setIndex(new THREE.BufferAttribute(I, 1));
  return g;
}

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
const normalTex = (f: Fig, age: number) => keepLast(['nor', f, age.toFixed(2)].join(), async () => {
  const [a, b] = await Promise.all([loadImg(`${f}-normali.webp`), loadImg(`${f}-normali-eta.webp`)]);
  const [cv, x] = canvas(1024); x.drawImage(a, 0, 0, 1024, 1024); x.globalAlpha = Math.min(1, age * 1.1); x.drawImage(b, 0, 0, 1024, 1024);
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
  const any = p || mu || look.breast || ['spalle', 'torace', 'fianchi', 'pancia', 'glutei', 'collo'].some((k) => g(k));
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
        if (fig === 'donna' && look.breast) { const k = look.breast * mm * (look.breast > 0 ? 26 : 13) * bump(t, 0.62, 0.075) * Math.max(0, front) * bump(Math.abs(x), 0.075, 0.042); ez += k; ey -= k * 0.15; }
      } else if (kind === 1) e = fat * mm * 17 + mus * mm * 15 * bump(tc, 0.42, 0.3);
      else if (kind === 2) e = fat * mm * 9 * (1 - tc) + mus * mm * 8 * bump(tc, 0.25, 0.25);
      else if (kind === 3) e = fat * mm * 34 * (1 - 0.55 * tc) + mus * mm * 13 * bump(tc, 0.35, 0.3) + g('fianchi') * mm * 9 * (1 - tc);
      else e = fat * mm * 13 * (1 - 0.6 * tc) + mus * mm * 9 * bump(tc, 0.3, 0.2);
      ex += (rx / r) * e; ey += (ry / r) * e * 0.3; ez += (rz / r) * e;
      out[0] += ex * w; out[1] += ey * w; out[2] += ez * w; W += w;
    }
    const k = 1 - sm(y, neck.y + 0.04, neck.y + 0.11);
    out[0] = (out[0] / W) * k; out[1] = (out[1] / W) * k; out[2] = (out[2] / W) * k;
    if (g('spalle')) out[0] += Math.sign(x) * g('spalle') * 0.017 * sm(Math.abs(x), 0.05, sh.x) * sm(y, neck.y - 0.42, neck.y - 0.2) * k;
  };
}

// ---------------------------------------------------------------- dall'aspetto scelto ai pesi del viso
const FORMS: Record<string, Record<string, number>> = {
  oval: { testa: -0.25, mascella: -0.45, mento: 0.1 }, round: { testa: 0.55, guanceTesta: 0.8, mento: -0.35, mentoLargo: 0.3, fronte: -0.2 }, rectangular: { testa: -0.2, mascella: 0.75, mentoLargo: 0.55, fronte: 0.45 },
  square: { testa: 0.35, mascella: 1, mentoLargo: 0.8 }, triangular: { mascella: 0.95, mentoLargo: 0.4, testa: -0.1, guance: 0.4 }, invertedtriangular: { mascella: -0.9, mentoLargo: -0.8, zigomi: 0.5, fronte: 0.25 }, diamond: { zigomi: 1, mascella: -0.7, mentoLargo: -0.6, testa: 0.1 },
};
function faceWeights(look: Look, fig: Fig) {
  const w: Record<string, number> = { ...(FORMS[look.form] || {}) }, s = look.s || {};
  for (const k in s) w[k] = (w[k] || 0) + s[k];
  const [af, as, eu] = look.race;
  w.africa = af; w.asia = as - eu * (fig === 'donna' ? 0.45 : 0.1);
  w.eta = look.age * 1.1 - 0.05;
  if (fig === 'uomo') w.piega = Math.max(0, 1 - look.age * 2.2);
  const p = (look.weight - 0.5) * 2;
  w.guanceTesta = (w.guanceTesta || 0) + p * 1.1; w.guance = (w.guance || 0) + p * 0.9;
  w.mascella = (w.mascella || 0) + (look.muscle - 0.5) * 0.5;
  return w;
}

// tagli: gli id vecchi (progetti già salvati) trovano il taglio nuovo più vicino
const OLD_HAIR: Record<string, string> = { short01: 'ciuffo', short02: 'corti', short03: 'ciuffo', short04: 'indietro', bob01: 'frangia', bob02: 'caschetto', long01: 'lunghi', ponytail01: 'coda', braid01: 'chignon', afro01: 'afro' };
export const MH_HAIR: [string, string][] = [['', 'Rasati'], ['cortissimi', 'Cortissimi'], ['corti', 'Corti'], ['ciuffo', 'Ciuffo'], ['indietro', 'Tirati indietro'], ['medi', 'Medi'], ['caschetto', 'Caschetto'], ['frangia', 'Con frangia'], ['lunghi', 'Lunghi'], ['mossi', 'Mossi'], ['ricci', 'Ricci'], ['afro', 'Afro'], ['coda', 'Coda'], ['chignon', 'Chignon']];
const ONLY_WOMAN: Record<string, string> = { caschetto: 'medi', frangia: 'corti' };
const hairOf = (look: Look, fig: Fig) => { const h = OLD_HAIR[look.hair] ?? look.hair; return fig === 'uomo' && ONLY_WOMAN[h] ? ONLY_WOMAN[h] : h; };
const BROW: Record<string, number> = { eyebrow001: 1, eyebrow002: 1.35, eyebrow003: 1, eyebrow006: 0.6, eyebrow009: 1.5, eyebrow010: 0.95, eyebrow011: 0.45, eyebrow012: 0.7 };

type Base = { scene: THREE.Object3D; near: WeakMap<THREE.BufferGeometry, Int32Array>; bones: Map<string, THREE.Vector3> };
const bases = new Map<string, Promise<Base>>();
// ogni maglia viene portata nello spazio del personaggio in piedi: così viso, abiti e capelli si
// trasformano con le stesse misure e la stessa funzione
const loadBase = (f: Fig) => once(bases, f, async () => {
  const l = new GLTFLoader();
  l.setMeshoptDecoder(MeshoptDecoder);
  const scene = (await l.loadAsync(`${DIR()}${f}.glb`)).scene;
  dequantize(scene);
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

// costruisce il personaggio a riposo: pronto per prepare() di figure.ts con MH_MAP
export async function buildMetaHuman(look: Look, fig: Fig = 'donna', skin = 'chiara', q: Quality = getQuality()): Promise<THREE.Group> {
  const style = hairOf(look, fig), light = q === 'light', size = light ? 1024 : 2048;
  const tone = ['chiara', 'media', 'scura'].includes(skin) ? skin : 'media';
  const age = Math.max(0, look.age), hairHex = look.hairColor || '#3b2a20';
  const [base, face, hair, lash, tSkin, tNor, tBody, tEye] = await Promise.all([
    loadBase(fig), loadFace(fig), style ? loadStrands(`${fig}-${style}`) : null, loadStrands(`${fig}-ciglia`),
    skinTex(fig, tone, hairHex, !style, look.beard || 0, BROW[look.brows] ?? 1, age, size), normalTex(fig, age), texOf(`${fig}-corpo-${tone}.webp`), texOf(`occhi-${look.eyes || 'brown'}.webp`),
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
    if (k === 'viso' || k === 'corpo' || k === 'abito') {
      if (k === 'viso' || bf) {
        if (!base.near.has(src)) base.near.set(src, k === 'viso' ? face.bind(pos.array) : new Int32Array(pos.count).fill(-1));
        const near = base.near.get(src)!, g = src.clone();
        move((g.attributes.position as THREE.BufferAttribute).array as Float32Array, near);
        fixNormals(g, pos.array as Float32Array, k === 'viso' ? near : null);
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
      m.roughness = 0.5; m.metalness = 0; m.color.set('#ffffff');
      // pelle: il path tracer la riconosce e ammorbidisce il passaggio luce/ombra (vedi Engine.initPT)
      (m as any).attenuationDistance = SKIN_MARK;
      if (look.skinLight) m.color.setScalar(look.skinLight >= 0 ? 1 + look.skinLight * 0.35 : 1 + look.skinLight * 0.45);
      if (k === 'corpo') o.name = 'pelle';
    } else if (k === 'occhio') { m.map = tEye; m.color.set('#ffffff'); m.roughness = 0.08; }
    else if (k === 'abito') m.color.copy(tintCloth(m.color, look.outfitHue || 0, look.outfitLight || 0));
    o.material = m;
    if (o.morphTargetDictionary && o.morphTargetInfluences) {
      o.morphTargetInfluences.fill(0);
      const put = (n: string, v: number) => { const i = o.morphTargetDictionary[n]; if (i !== undefined) o.morphTargetInfluences[i] += v; };
      for (const n in ex) put(n, ex[n]);
      for (const x of ['Left', 'Right']) put((lids > 0 ? 'eyeWide' : 'eyeSquint') + x, Math.abs(lids) * 0.7);
    }
  });
  // capelli e ciglia si attaccano all'osso della testa, così seguono le pose
  const head = scene.getObjectByName('head') as THREE.Bone;
  group.updateMatrixWorld(true);
  const add = (s: Strands, name: string, mat: THREE.MeshStandardMaterial, keep: number, wide: number) => {
    const mesh = new THREE.Mesh(ribbons(s, move, face, keep, wide), mat);
    mesh.name = name; mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false;
    group.add(mesh); mesh.updateMatrixWorld(true); head.attach(mesh);
  };
  const hm = (c: string, mh: string) => { const m = new THREE.MeshStandardMaterial({ color: c, vertexColors: true, roughness: 0.42, metalness: 0, side: THREE.DoubleSide }); m.userData.mh = mh; return m; };
  if (hair) add(hair, 'capelli', hm(hairHex, 'capelli'), light ? 0.34 : 1, light ? 1.9 : 1);
  add(lash, 'ciglia', hm('#1a1210', 'peli'), 1, 1);
  group.updateMatrixWorld(true);
  return group;
}
