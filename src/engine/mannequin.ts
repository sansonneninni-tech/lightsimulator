// Manichino articolato con pose preset.
import * as THREE from 'three';

export type PoseId = 'piedi' | 'seduto' | 'steso' | 'ginocchio' | 'cammina' | 'conserte';
export const POSES: { id: PoseId; name: string }[] = [
  { id: 'piedi', name: 'In piedi' },
  { id: 'seduto', name: 'Seduto' },
  { id: 'steso', name: 'Steso' },
  { id: 'ginocchio', name: 'In ginocchio' },
  { id: 'cammina', name: 'Cammina' },
  { id: 'conserte', name: 'Braccia conserte' },
];

export const SKINS = [
  { id: 'chiara', name: 'Chiara', color: '#e8c4a8' },
  { id: 'media', name: 'Media', color: '#b98a64' },
  { id: 'scura', name: 'Scura', color: '#6b4630' },
];

export type JointRot = Record<string, [number, number, number]>; // gradi

export interface PersonState {
  id: string;
  name: string;
  position: [number, number, number];
  rotationY: number; // gradi
  pose: PoseId;
  joints: JointRot;  // rotazioni personalizzate (manichino)
  skin: string;
  figure?: 'uomo' | 'donna';
  look?: import('./human').Look; // aspetto del personaggio (vuoto = predefinito per uomo/donna e pelle)
  height: number;    // metri
}

// gerarchia: nome, genitore, offset locale (persona alta 1.75)
const SKELETON: [string, string | null, [number, number, number]][] = [
  ['hips', null, [0, 0.95, 0]],
  ['spine', 'hips', [0, 0.1, 0]],
  ['chest', 'spine', [0, 0.22, 0]],
  ['neck', 'chest', [0, 0.2, 0]],
  ['head', 'neck', [0, 0.09, 0]],
  ['shoulder_l', 'chest', [0.18, 0.15, 0]],
  ['elbow_l', 'shoulder_l', [0, -0.29, 0]],
  ['wrist_l', 'elbow_l', [0, -0.26, 0]],
  ['shoulder_r', 'chest', [-0.18, 0.15, 0]],
  ['elbow_r', 'shoulder_r', [0, -0.29, 0]],
  ['wrist_r', 'elbow_r', [0, -0.26, 0]],
  ['hip_l', 'hips', [0.1, -0.06, 0]],
  ['knee_l', 'hip_l', [0, -0.43, 0]],
  ['ankle_l', 'knee_l', [0, -0.42, 0]],
  ['hip_r', 'hips', [-0.1, -0.06, 0]],
  ['knee_r', 'hip_r', [0, -0.43, 0]],
  ['ankle_r', 'knee_r', [0, -0.42, 0]],
];

// maniglie: pallino sul giunto figlio, ruota il genitore
export const HANDLES: { at: string; rotates: string; label: string }[] = [
  { at: 'head', rotates: 'neck', label: 'Testa' },
  { at: 'neck', rotates: 'spine', label: 'Busto' },
  { at: 'elbow_l', rotates: 'shoulder_l', label: 'Braccio sx' },
  { at: 'wrist_l', rotates: 'elbow_l', label: 'Avambraccio sx' },
  { at: 'elbow_r', rotates: 'shoulder_r', label: 'Braccio dx' },
  { at: 'wrist_r', rotates: 'elbow_r', label: 'Avambraccio dx' },
  { at: 'knee_l', rotates: 'hip_l', label: 'Coscia sx' },
  { at: 'ankle_l', rotates: 'knee_l', label: 'Gamba sx' },
  { at: 'knee_r', rotates: 'hip_r', label: 'Coscia dx' },
  { at: 'ankle_r', rotates: 'knee_r', label: 'Gamba dx' },
];

interface PoseDef { hipsY: number; rootRot?: [number, number, number]; joints: JointRot; prop?: 'sedia' | 'letto' }
const POSE_DEFS: Record<PoseId, PoseDef> = {
  piedi: { hipsY: 0.95, joints: { shoulder_l: [0, 0, 7], shoulder_r: [0, 0, -7], elbow_l: [-8, 0, 0], elbow_r: [-8, 0, 0] } },
  seduto: {
    hipsY: 0.52, prop: 'sedia',
    joints: { spine: [6, 0, 0], hip_l: [-88, 0, 4], hip_r: [-88, 0, -4], knee_l: [88, 0, 0], knee_r: [88, 0, 0], ankle_l: [0, 0, 0], ankle_r: [0, 0, 0],
      shoulder_l: [-25, 0, 8], shoulder_r: [-25, 0, -8], elbow_l: [-55, 0, 0], elbow_r: [-55, 0, 0], neck: [6, 0, 0] },
  },
  steso: {
    hipsY: 0.6, rootRot: [-90, 0, 0], prop: 'letto',
    joints: { shoulder_l: [0, 0, 12], shoulder_r: [0, 0, -12], hip_l: [0, 0, 3], hip_r: [0, 0, -3], neck: [-10, 0, 0] },
  },
  ginocchio: {
    hipsY: 0.52,
    joints: { hip_l: [-4, 0, 3], hip_r: [-4, 0, -3], knee_l: [92, 0, 0], knee_r: [92, 0, 0], ankle_l: [-40, 0, 0], ankle_r: [-40, 0, 0],
      shoulder_l: [-10, 0, 8], shoulder_r: [-10, 0, -8], elbow_l: [-20, 0, 0], elbow_r: [-20, 0, 0] },
  },
  cammina: {
    hipsY: 0.93,
    joints: { hip_l: [-22, 0, 2], knee_l: [12, 0, 0], hip_r: [16, 0, -2], knee_r: [28, 0, 0], ankle_r: [-10, 0, 0],
      shoulder_l: [18, 0, 7], shoulder_r: [-20, 0, -7], elbow_l: [-10, 0, 0], elbow_r: [-30, 0, 0], spine: [3, 0, 0] },
  },
  conserte: {
    hipsY: 0.95,
    joints: { shoulder_l: [-20, -70, 10], elbow_l: [-105, 0, 0], shoulder_r: [-20, 70, -10], elbow_r: [-105, 0, 0], hip_l: [0, 0, 3], hip_r: [0, 0, -3] },
  },
};

export function poseJoints(pose: PoseId): JointRot {
  return JSON.parse(JSON.stringify(POSE_DEFS[pose].joints));
}

export function buildMannequin(p: PersonState) {
  const root = new THREE.Group();
  root.name = 'person';
  root.userData.personId = p.id;
  const skinMat = new THREE.MeshStandardMaterial({ color: new THREE.Color(SKINS.find((s) => s.id === p.skin)?.color || '#c99a78'), roughness: 0.55, metalness: 0 });
  const clothMat = new THREE.MeshStandardMaterial({ color: new THREE.Color('#5d6670'), roughness: 0.9 });
  const pantsMat = new THREE.MeshStandardMaterial({ color: new THREE.Color('#2e3238'), roughness: 0.9 });
  const joints: Record<string, THREE.Group> = {};
  const body = new THREE.Group();
  root.add(body);
  for (const [name, parent, off] of SKELETON) {
    const g = new THREE.Group();
    g.name = name;
    g.position.set(...off);
    g.userData.rest = off;
    joints[name] = g;
    (parent ? joints[parent] : body).add(g);
  }
  const tagged = (m: THREE.Mesh, joint: string) => {
    m.castShadow = true; m.receiveShadow = true;
    m.userData.personId = p.id; m.userData.joint = joint;
    return m;
  };
  const capsule = (r: number, len: number, mat: THREE.Material, joint: string, dir: [number, number, number] = [0, -1, 0]) => {
    const geo = new THREE.CapsuleGeometry(r, Math.max(0.001, len - 2 * r), 6, 14);
    const m = tagged(new THREE.Mesh(geo, mat), joint);
    const d = new THREE.Vector3(...dir).normalize();
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d);
    m.position.copy(d.multiplyScalar(len / 2));
    joints[joint].add(m);
    return m;
  };
  const ell = (rx: number, ry: number, rz: number, mat: THREE.Material, joint: string, pos: [number, number, number]) => {
    const m = tagged(new THREE.Mesh(new THREE.SphereGeometry(1, 28, 20), mat), joint);
    m.scale.set(rx, ry, rz); m.position.set(...pos);
    joints[joint].add(m);
    return m;
  };
  // bacino e busto
  ell(0.17, 0.12, 0.11, pantsMat, 'hips', [0, -0.02, 0]);
  ell(0.15, 0.13, 0.1, clothMat, 'spine', [0, 0.1, 0]);
  ell(0.2, 0.17, 0.12, clothMat, 'chest', [0, 0.08, 0]);
  capsule(0.05, 0.12, skinMat, 'neck', [0, 1, 0]);
  // testa con naso, per leggere le ombre sul volto
  ell(0.085, 0.11, 0.1, skinMat, 'head', [0, 0.1, 0.005]);
  const nose = tagged(new THREE.Mesh(new THREE.ConeGeometry(0.016, 0.04, 10), skinMat), 'head');
  nose.rotation.x = Math.PI / 2; nose.position.set(0, 0.085, 0.105); joints.head.add(nose);
  ell(0.02, 0.012, 0.012, skinMat, 'head', [0.032, 0.12, 0.085]); // arcate sopracciliari
  ell(0.02, 0.012, 0.012, skinMat, 'head', [-0.032, 0.12, 0.085]);
  ell(0.03, 0.015, 0.02, skinMat, 'head', [0, 0.03, 0.08]); // mento
  ell(0.015, 0.03, 0.02, skinMat, 'head', [0.088, 0.1, 0]); // orecchie
  ell(0.015, 0.03, 0.02, skinMat, 'head', [-0.088, 0.1, 0]);
  for (const s of ['l', 'r']) {
    capsule(0.05, 0.3, clothMat, `shoulder_${s}`);
    capsule(0.04, 0.27, skinMat, `elbow_${s}`);
    const hand = ell(0.03, 0.08, 0.045, skinMat, `wrist_${s}`, [0, -0.07, 0.005]);
    hand.userData.joint = `wrist_${s}`;
    capsule(0.075, 0.45, pantsMat, `hip_${s}`);
    capsule(0.055, 0.43, pantsMat, `knee_${s}`);
    ell(0.05, 0.035, 0.12, new THREE.MeshStandardMaterial({ color: '#1d1d1f', roughness: 0.6 }), `ankle_${s}`, [0, -0.04, 0.06]);
  }
  root.userData.joints = joints;
  root.userData.body = body;
  // oggetti di scena per le pose
  const propMat = new THREE.MeshStandardMaterial({ color: '#6e5a48', roughness: 0.7 });
  const chair = new THREE.Group(); chair.name = 'sedia';
  const seat = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.04, 0.45), propMat); seat.position.set(0, 0.44, 0.04); chair.add(seat);
  const back = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.5, 0.04), propMat); back.position.set(0, 0.7, -0.17); chair.add(back);
  for (const [x, zz] of [[-0.2, -0.16], [0.2, -0.16], [-0.2, 0.24], [0.2, 0.24]]) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.035, 0.44, 0.035), propMat); leg.position.set(x, 0.22, zz); chair.add(leg);
  }
  const bed = new THREE.Group(); bed.name = 'letto';
  const bedMat = new THREE.MeshStandardMaterial({ color: '#d9d6cf', roughness: 0.95 });
  const mattress = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.45, 2.05), bedMat); mattress.position.set(0, 0.225, -0.35); bed.add(mattress);
  const pillow = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.1, 0.35), bedMat); pillow.position.set(0, 0.5, -1.15); bed.add(pillow);
  for (const g of [chair, bed]) {
    g.traverse((o: any) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; o.userData.personId = p.id; o.userData.joint = 'root'; } });
    root.add(g);
  }
  applyPose(root, p);
  return root;
}

const LOW = new THREE.Vector3();
export function applyPose(root: THREE.Group, p: PersonState) {
  const def = POSE_DEFS[p.pose];
  const joints = root.userData.joints as Record<string, THREE.Group>;
  const body = root.userData.body as THREE.Group;
  const s = p.height / 1.75;
  body.scale.setScalar(s);
  for (const name in joints) {
    const r = p.joints[name] || [0, 0, 0];
    joints[name].rotation.set(THREE.MathUtils.degToRad(r[0]), THREE.MathUtils.degToRad(r[1]), THREE.MathUtils.degToRad(r[2]));
  }
  const rr = def.rootRot || [0, 0, 0];
  body.rotation.set(THREE.MathUtils.degToRad(rr[0]), THREE.MathUtils.degToRad(rr[1]), THREE.MathUtils.degToRad(rr[2]));
  // altezza bacino: in piedi l'offset di riposo, altrimenti quello della posa
  const hips = joints.hips;
  if (def.rootRot) {
    // steso: il corpo ruota attorno ai piedi; lo appoggiamo sul letto
    hips.position.set(0, 0.95, 0);
    body.position.set(0, def.hipsY + 0.12 * s, 0.6);
  } else {
    hips.position.set(0, def.hipsY, 0);
    body.position.set(0, 0, 0);
  }
  // chi sta in piedi o in ginocchio tocca sempre terra: se le gambe si piegano il corpo scende (o sale)
  if (!def.rootRot && p.pose !== 'seduto') {
    const low = () => { root.updateMatrixWorld(true); const y0 = root.position.y; let m = Infinity; for (const j of ['ankle_l', 'ankle_r', 'knee_l', 'knee_r']) m = Math.min(m, joints[j].getWorldPosition(LOW).y - y0 - (j[0] === 'k' ? 0.03 * s : 0)); return m; };
    const now = low(), keep = Object.keys(joints).filter((j) => /hip_|knee_|spine/.test(j)).map((j) => [joints[j], joints[j].quaternion.clone()] as const);
    for (const [g] of keep) { const r = def.joints[g.name] || [0, 0, 0]; g.rotation.set(THREE.MathUtils.degToRad(r[0]), THREE.MathUtils.degToRad(r[1]), THREE.MathUtils.degToRad(r[2])); }
    const ref = low();
    for (const [g, q] of keep) g.quaternion.copy(q);
    if (Math.abs(ref - now) > 1e-4) body.position.y = ref - now;
  }
  for (const child of root.children) {
    // niente sedia o letto finti: la seduta è un arredo vero della scena, se c'è
    if (child.name === 'sedia' || child.name === 'letto') child.visible = false;
  }
  root.position.set(...p.position);
  root.rotation.set(0, THREE.MathUtils.degToRad(p.rotationY), 0);
}

// ---- modalità manichino: ogni articolazione si muove come una vera.
// Spalle, anche, collo e busto oscillano dentro un cono; gomiti e ginocchia sono cerniere che si piegano solo dal
// verso giusto, e il lato verso cui si piegano gira il braccio o la coscia. Il risultato dipende solo da dove sta
// il pallino, non dalla strada fatta per arrivarci: così l'arto non si attorciglia
const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).normalize();
type Cone = { rest: THREE.Vector3; mid: THREE.Vector3; max: number };
const cone = (j: string): Cone => {
  const x = j.endsWith('_r') ? -1 : 1;
  if (j.startsWith('shoulder')) return { rest: V(0, -1, 0), mid: V(0.5 * x, -0.2, 0.85), max: 118 };
  if (j.startsWith('hip')) return { rest: V(0, -1, 0), mid: V(0.12 * x, -0.75, 0.66), max: 74 };
  if (j === 'spine') return { rest: V(0, 1, 0), mid: V(0, 1, 0), max: 110 };
  return { rest: V(0, 1, 0), mid: V(0, 1, 0.12), max: 48 };
};
const HINGE: Record<string, { sign: number; max: number; twist: [number, number] }> = {
  elbow: { sign: -1, max: 142, twist: [-95, 55] }, // verso il petto molto, in fuori meno
  knee: { sign: 1, max: 138, twist: [-35, 35] },
};
const DEG = THREE.MathUtils.radToDeg, RAD = THREE.MathUtils.degToRad;
const eulerOf = (q: THREE.Quaternion): [number, number, number] => { const e = new THREE.Euler().setFromQuaternion(q); return [DEG(e.x), DEG(e.y), DEG(e.z)]; };
const quatOf = (r?: [number, number, number]) => new THREE.Quaternion().setFromEuler(new THREE.Euler(RAD(r?.[0] || 0), RAD(r?.[1] || 0), RAD(r?.[2] || 0)));
// passa da una direzione intermedia: il punto in cui la rotazione non è definita finisce dove l'arto non arriva
const swing = (c: Cone, d: THREE.Vector3) => new THREE.Quaternion().setFromUnitVectors(c.mid, d).multiply(new THREE.Quaternion().setFromUnitVectors(c.rest, c.mid));
const twistQ = (a: number) => new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), a);
function split(j: string, q: THREE.Quaternion) {
  const c = cone(j), d = c.rest.clone().applyQuaternion(q), t = swing(c, d).invert().multiply(q);
  let a = 2 * Math.atan2(t.y, t.w); if (a > Math.PI) a -= 2 * Math.PI; if (a < -Math.PI) a += 2 * Math.PI;
  return { c, d, twist: a };
}
/** sposta il pallino `at` verso `target`; `origin` è il giunto che ruota, com'è sulla figura. Torna i giunti cambiati */
export function dragJoint(root: THREE.Group, cur: JointRot, jointName: string, origin: THREE.Vector3, target: THREE.Vector3): JointRot {
  const joints = root.userData.joints as Record<string, THREE.Group>, J = joints[jointName];
  root.updateMatrixWorld(true);
  const des = target.clone().sub(origin);
  if (des.lengthSq() < 1e-5) return {};
  des.normalize();
  const [kind, side] = jointName.split('_'), h = HINGE[kind];
  if (!h) {
    des.applyQuaternion(J.parent!.getWorldQuaternion(new THREE.Quaternion()).invert());
    const { c, twist } = split(jointName, quatOf(cur[jointName])), a = c.mid.angleTo(des), m = RAD(c.max);
    // Il piegamento in avanti comprende la flessione delle anche. Limite
    // ellittico per non concedere altrettanta libertà di lato o all'indietro.
    if (jointName === 'spine') {
      const az = Math.atan2(des.x, des.z);
      const limit = 1 / Math.hypot(Math.sin(az) / 42, Math.cos(az) / (des.z >= 0 ? c.max : 35));
      if (a > RAD(limit)) des.setFromSphericalCoords(1, RAD(limit), az);
      // Il busto non ha una maniglia di torsione. Conserva quella della posa.
      return { spine: eulerOf(swing(c, des).multiply(twistQ(twist))) };
    }
    if (a > m) { // al limite l'arto si ferma sul bordo del cono
      const ax = new THREE.Vector3().crossVectors(c.mid, des);
      if (ax.lengthSq() < 1e-6) return {};
      des.copy(c.mid).applyAxisAngle(ax.normalize(), m);
    }
    return { [jointName]: eulerOf(swing(c, des).multiply(twistQ(twist))) };
  }
  const up = J.parent!.name, s = split(up, quatOf(cur[up])), x = side === 'r' ? -1 : 1;
  // direzione voluta nella cornice del braccio senza torsione
  const base = swing(s.c, s.d), pq = J.parent!.parent!.getWorldQuaternion(new THREE.Quaternion());
  des.applyQuaternion(pq.multiply(base).invert());
  const f = -h.sign, flat = Math.hypot(des.x, des.z);
  // quasi dritto il lato non conta: resta quello di prima
  const lo = RAD(x > 0 ? h.twist[0] : -h.twist[1]), hi = RAD(x > 0 ? h.twist[1] : -h.twist[0]), mid = (lo + hi) / 2, half = (hi - lo) / 2;
  let want = Math.atan2(des.x * f, des.z * f) - mid; want = Math.atan2(Math.sin(want), Math.cos(want));
  // dalla parte dove il giunto non si piega la torsione resta com'è, senza scatti da un limite all'altro
  const k = THREE.MathUtils.smoothstep(flat, 0.12, 0.4) * (1 - THREE.MathUtils.smoothstep(Math.abs(want), Math.min(half + 0.2, 1.9), 2.4));
  const tw = s.twist + (mid + THREE.MathUtils.clamp(want, -half, half) - s.twist) * k;
  const fwd = des.x * Math.sin(tw) * f + des.z * Math.cos(tw) * f;
  const bend = THREE.MathUtils.clamp(DEG(Math.atan2(fwd, -des.y)), fwd < 0 && des.y > 0 ? h.max : 0, h.max);
  return { [up]: eulerOf(base.multiply(twistQ(tw))), [jointName]: [h.sign * Math.max(0, bend), 0, 0] };
}
