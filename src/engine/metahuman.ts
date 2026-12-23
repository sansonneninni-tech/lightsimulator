// Personaggi realistici MetaHuman (Epic Games, licenza MetaHuman/Unreal: gratis sotto 1 M$ di ricavi,
// usabili in qualsiasi motore). Ogni personaggio è un GLB preparato da tools/metahuman/pack.mjs:
// viso con 51 forme ARKit per le espressioni, corpo e abiti con lo scheletro MetaHuman, capelli,
// sopracciglia e barba fatti di "card" con la copertura nel canale alfa (colore bianco: la tinta la dà l'app).
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { Look } from './human';

export type Quality = 'light' | 'realistic';

export const MH_CHARACTERS: { id: string; name: string; figure: 'uomo' | 'donna'; hair: string; skin: string }[] = [
  { id: 'ada', name: 'Ada', figure: 'donna', hair: '#140d08', skin: 'scura' },
  { id: 'bo', name: 'Bo', figure: 'uomo', hair: '#0d0a08', skin: 'chiara' },
  { id: 'bruce', name: 'Bruce', figure: 'uomo', hair: '#1f1712', skin: 'chiara' },
];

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

const gltfs = new Map<string, Promise<THREE.Object3D>>();
function loadGLB(id: string, q: Quality) {
  const k = `${id}-${q}`;
  if (!gltfs.has(k)) {
    const l = new GLTFLoader();
    l.setMeshoptDecoder(MeshoptDecoder);
    gltfs.set(k, l.loadAsync(`${import.meta.env.BASE_URL}human/mh/${id}${q === 'light' ? '-light' : ''}.glb`).then((g) => { dequantize(g.scene); return g.scene; }));
  }
  return gltfs.get(k)!;
}

const kind = (n: string) =>
  /hair_fine/.test(n) ? 'peli' : /beard|mustache/i.test(n) ? 'barba' : /eyebrow/i.test(n) ? 'sopracciglia' : /cards?mesh|hair_strands/i.test(n) ? 'capelli' : /lash/i.test(n) ? 'ciglia'
    : /eye(L|R|Left|Right)/i.test(n) ? 'occhio' : /teeth/i.test(n) ? 'denti' : /Face_Skin|head_shader/i.test(n) ? 'viso' : /Body|BodySynth/i.test(n) ? 'corpo' : 'abito';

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

// costruisce il personaggio a riposo: pronto per prepare() di figure.ts con MH_MAP
export async function buildMetaHuman(look: Look, q: Quality = getQuality()): Promise<THREE.Group> {
  const id = look.mh!;
  const src = await loadGLB(id, q);
  const scene = SkeletonUtils.clone(src);
  const group = new THREE.Group();
  group.add(scene);
  group.updateMatrixWorld(true);
  unifySkeletons(scene);
  group.updateMatrixWorld(true);
  const head = scene.getObjectByName('head') as THREE.Bone;
  const meta = MH_CHARACTERS.find((c) => c.id === id);
  const hairCol = new THREE.Color(look.hairColor || meta?.hair || '#1b1714');
  const ex = EXPR[look.expr] || {};
  const cards: THREE.Mesh[] = [];
  scene.traverse((o: any) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    o.frustumCulled = false;
    const mats = ([] as THREE.MeshStandardMaterial[]).concat(o.material).map((m) => m.clone());
    for (const m of mats) {
      const k = kind(m.name);
      m.userData.mh = k;
      if (k === 'capelli' || k === 'peli' || k === 'sopracciglia' || k === 'barba' || k === 'ciglia') {
        m.color.copy(k === 'ciglia' ? new THREE.Color('#0b0806') : hairCol);
        m.transparent = false;
        m.alphaTest = m.map ? (k === 'ciglia' ? 0.35 : 0.3) : 0;
        m.side = THREE.DoubleSide;
        m.roughness = k === 'ciglia' ? 0.6 : 0.42;
        m.metalness = 0;
        m.depthWrite = true;
        if (k !== 'ciglia' && !o.isSkinnedMesh) cards.push(o);
      } else if (k === 'viso' || k === 'corpo') {
        // pelle: il path tracer la riconosce e ammorbidisce il passaggio luce/ombra (vedi Engine.initPT)
        (m as any).attenuationDistance = SKIN_MARK;
        if (look.skinLight) m.color.setScalar(look.skinLight >= 0 ? 1 + look.skinLight * 0.35 : 1 + look.skinLight * 0.45);
      } else if (k === 'abito') {
        m.color.copy(tintCloth(m.color, look.outfitHue || 0, look.outfitLight || 0));
      }
      m.needsUpdate = true;
    }
    o.material = Array.isArray(o.material) ? mats : mats[0];
    // espressione: le stesse forme sul viso e sui peli che lo seguono (sopracciglia, barba)
    if (o.morphTargetDictionary && o.morphTargetInfluences) {
      o.morphTargetInfluences.fill(0);
      for (const n in ex) { const i = o.morphTargetDictionary[n]; if (i !== undefined) o.morphTargetInfluences[i] = ex[n]; }
    }
    if (o.isSkinnedMesh && /BodyMesh|_body_/i.test(o.name)) o.name = 'pelle';
  });
  // capelli e sopracciglia non hanno pelle: si attaccano all'osso della testa, così seguono le pose
  if (head) for (const c of cards) head.attach(c);
  group.updateMatrixWorld(true);
  return group;
}
