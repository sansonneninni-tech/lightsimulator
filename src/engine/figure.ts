// Figura umana realistica: personaggi MetaHuman costruiti sull'aspetto scelto e guidati dal
// manichino, che resta invisibile sotto (pose, maniglie delle articolazioni e selezione usano quello).
import * as THREE from 'three';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';

import { defaultLook, Look } from './human';
import { buildMetaHuman, getQuality, MH_MAP } from './metahuman';

type Template = { scene: THREE.Object3D; hipsH: number; rest: Map<string, THREE.Quaternion>; bones: Map<string, THREE.Quaternion>; map: Record<string, string> };
const templates = new Map<string, Template | null>();
const loading = new Map<string, Promise<Template | null>>();
const noRay = () => {};

const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), v1 = new THREE.Vector3(), v2 = new THREE.Vector3();

// rotazione "in mondo" di un osso: da applicare come premoltiplicazione nella sua cornice
function rotateWorld(b: THREE.Object3D, q: THREE.Quaternion) {
  b.parent!.getWorldQuaternion(q1);
  b.getWorldQuaternion(q2);
  q2.premultiply(q);
  b.quaternion.copy(q1.invert().multiply(q2));
  b.updateMatrixWorld(true);
}

// ossa senza un giunto proprio: si dividono la piega, così schiena e collo si curvano invece di spezzarsi
// e la clavicola sale quando si alza il braccio
const FLEX = ['spine_01', 'spine_02', 'spine_03', 'spine_05', 'neck_01', 'neck_02', 'clavicle_l', 'clavicle_r'];
const CURVE: Record<string, [string, string, number]> = { spine_01: ['hips', 'spine', 0.26], spine_02: ['hips', 'spine', 0.55], spine_03: ['hips', 'spine', 0.81], neck_01: ['chest', 'neck', 0.55], neck_02: ['neck', 'head', 0.35] };
/** gradi di cui scendono le clavicole a braccia lungo i fianchi */
const DROP = 11;
const DOWN = new THREE.Vector3(0, -1, 0), OZ = new THREE.Vector3(0, 0, 1), OY = new THREE.Vector3(0, 1, 0);
// Orientamento assoluto: le cosce conservano la loro direzione mentre il
// bacino accompagna la flessione. Da seduti le anche sono già piegate.
function pelvis(joints: Record<string, THREE.Group>) {
  const out = new THREE.Quaternion();
  joints.hips.getWorldQuaternion(out);
  const forward = (j: string) => {
    const d = OY.clone().applyQuaternion(joints[j].quaternion);
    return THREE.MathUtils.radToDeg(Math.atan2(d.z, d.y));
  };
  const bend = forward('spine');
  const hip = Math.max(0, -forward('hip_l'), -forward('hip_r'));
  const tilt = Math.min(Math.max(0, 130 - hip), Math.max(0, bend - 12) * 0.6);
  return out.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), THREE.MathUtils.degToRad(tilt)));
}

function between(name: string, joints: Record<string, THREE.Group>, hips: THREE.Quaternion, out: THREE.Quaternion) {
  const c = CURVE[name];
  if (c) {
    if (c[0] === 'hips') out.copy(hips);
    else joints[c[0]].getWorldQuaternion(out);
    return out.slerp(joints[c[1]].getWorldQuaternion(new THREE.Quaternion()), c[2]);
  }
  const s = name.slice(-1), x = s === 'l' ? 1 : -1, d = DOWN.clone().applyQuaternion(joints['shoulder_' + s].quaternion);
  const lift = THREE.MathUtils.radToDeg(d.angleTo(DOWN));
  // a braccia giù la clavicola scende, a braccia alte sale
  const up = THREE.MathUtils.smoothstep(lift, 50, 165) * 30 - (1 - THREE.MathUtils.smoothstep(lift, 15, 80)) * DROP, fw = THREE.MathUtils.clamp(d.z, -0.6, 1) * 9;
  joints.chest.getWorldQuaternion(out);
  return out.multiply(new THREE.Quaternion().setFromAxisAngle(OZ, THREE.MathUtils.degToRad(up * x))).multiply(new THREE.Quaternion().setFromAxisAngle(OY, THREE.MathUtils.degToRad(-fw * x)));
}

function prepare(scene: THREE.Object3D, map: Record<string, string>): Template {
  scene.updateMatrixWorld(true);
  const by = (j: string) => scene.getObjectByName(map[j])!;
  // da braccia aperte a braccia lungo i fianchi (come il manichino a riposo)
  // e appena scostate e in avanti, come le tiene chi sta in piedi rilassato
  const bones = new Map<string, THREE.Quaternion>();
  for (const s of ['_l', '_r']) {
    const cl = scene.getObjectByName('clavicle' + s);
    if (cl) {
      bones.set('clavicle' + s, cl.getWorldQuaternion(new THREE.Quaternion()));
      rotateWorld(cl, new THREE.Quaternion().setFromAxisAngle(OZ, THREE.MathUtils.degToRad(s === '_l' ? -DROP : DROP)));
    }
    const down = new THREE.Vector3(s === '_l' ? 0.1 : -0.1, -1, 0.08).normalize();
    const arm = by('shoulder' + s), fore = by('elbow' + s), hand = by('wrist' + s);
    arm.getWorldPosition(v1); fore.getWorldPosition(v2);
    rotateWorld(arm, new THREE.Quaternion().setFromUnitVectors(v2.clone().sub(v1).normalize(), down));
    fore.getWorldPosition(v1); hand.getWorldPosition(v2);
    rotateWorld(fore, new THREE.Quaternion().setFromUnitVectors(v2.clone().sub(v1).normalize(), down));
  }
  // gambe dritte sotto le anche (la maglia nasce a gambe leggermente aperte)
  for (const s of ['_l', '_r']) {
    const thigh = by('hip' + s), shin = by('knee' + s), foot = by('ankle' + s);
    thigh.getWorldPosition(v1); shin.getWorldPosition(v2);
    rotateWorld(thigh, new THREE.Quaternion().setFromUnitVectors(v2.clone().sub(v1).normalize(), new THREE.Vector3(0, -1, 0)));
    shin.getWorldPosition(v1); foot.getWorldPosition(v2);
    rotateWorld(shin, new THREE.Quaternion().setFromUnitVectors(v2.clone().sub(v1).normalize(), new THREE.Vector3(0, -1, 0)));
  }
  scene.updateMatrixWorld(true);
  const rest = new Map<string, THREE.Quaternion>();
  for (const j in map) rest.set(j, by(j).getWorldQuaternion(new THREE.Quaternion()));
  for (const n of FLEX) { const b = scene.getObjectByName(n); if (b && !bones.has(n)) bones.set(n, b.getWorldQuaternion(new THREE.Quaternion())); }
  const hipsH = by('hips').getWorldPosition(new THREE.Vector3()).y;
  scene.traverse((o: any) => {
    if (o.isMesh) {
      o.castShadow = true; o.receiveShadow = true;
      o.frustumCulled = false;
      o.raycast = noRay;
    }
  });
  return { scene, hipsH, rest, bones, map };
}

export const prepareHuman = (g: THREE.Object3D, _mh = true) => prepare(g, MH_MAP);

type P = { figure?: 'uomo' | 'donna'; skin: string; look?: Look };
const lookOf = (p: P) => ({ ...defaultLook(p.figure || 'uomo', p.skin), ...(p.look || {}) }); // i progetti vecchi possono non avere i campi nuovi
export const figureModel = (p: P) => { const l = lookOf(p); return JSON.stringify([p.figure || 'uomo', p.skin, l, getQuality()]); };

export function loadFigure(model: string): Promise<Template | null> {
  if (templates.has(model)) return Promise.resolve(templates.get(model)!);
  if (!loading.has(model)) {
    const [figure, skin, look] = JSON.parse(model);
    loading.set(model, buildMetaHuman(look, figure, skin)
      .then((g) => { const t = prepare(g, MH_MAP); templates.set(model, t); return t; })
      .catch((e) => { console.warn('figura non caricata', e); templates.set(model, null); return null; }));
  }
  return loading.get(model)!;
}

// aggiunge (se serve) la figura alla persona e la mette nella posa del manichino
export function poseFigure(root: THREE.Group, p: P & { height: number; pose?: string }) {
  const model = figureModel(p);
  const template = templates.get(model);
  if (!template) return false;
  const height = p.height;
  const joints = root.userData.joints as Record<string, THREE.Group>;
  const body = root.userData.body as THREE.Group;
  let fig = root.userData.figure as THREE.Object3D | undefined;
  if (fig && fig.userData.model !== model) { root.remove(fig); fig = undefined; }
  if (!fig) {
    fig = SkeletonUtils.clone(template.scene);
    fig.name = 'figura';
    fig.userData.model = model;
    const pid = root.userData.personId;
    fig.traverse((o: any) => { o.layers.enable(1); if (o.isMesh) { o.userData.personId = pid; o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false; o.raycast = noRay; } });
    root.add(fig);
    root.userData.figure = fig;
    // il manichino resta per pose e selezione, ma non si vede e non fa ombra
    body.visible = false;
  }
  fig.scale.setScalar((0.95 * height / 1.75) / template.hipsH);
  fig.position.set(0, 0, 0);
  root.updateMatrixWorld(true);
  // ossa dall'alto verso il basso: ognuno prende l'orientamento del giunto del manichino
  const wq = new THREE.Quaternion(), hips = pelvis(joints);
  const order: string[] = [];
  fig.traverse((o: any) => { if (o.isBone) order.push(o.name); });
  const byBone = new Map<string, string>();
  for (const j in template.map) byBone.set(template.map[j], j);
  for (const name of order) {
    const b = fig.getObjectByName(name)!;
    const j = byBone.get(name), fx = (CURVE[name] || name.startsWith('clavicle')) && template.bones.get(name);
    if (fx) {
      between(name, joints, hips, wq).multiply(fx);
      b.parent!.getWorldQuaternion(q1);
      b.quaternion.copy(q1.invert().multiply(wq));
    } else if (j) {
      if (j === 'hips') wq.copy(hips); else joints[j].getWorldQuaternion(wq);
      wq.multiply(template.rest.get(j)!);
      b.parent!.getWorldQuaternion(q1);
      b.quaternion.copy(q1.invert().multiply(wq));
      if (j === 'hips') {
        joints.hips.getWorldPosition(v1);
        b.position.copy(b.parent!.worldToLocal(v1));
      }
    }
    b.updateMatrixWorld(false);
    // i figli devono vedere la nuova cornice del genitore
    for (const c of b.children) c.updateMatrixWorld(false);
  }
  fig.updateMatrixWorld(true);
  // steso: la schiena sul materasso (il manichino ha un altro spessore e resterebbe sospeso)
  if (p.pose === 'steso') {
    const skin = fig.getObjectByName('pelle');
    if (skin) {
      const box = new THREE.Box3().setFromObject(skin, true);
      fig.position.y = root.position.y + 0.465 - box.min.y;
      fig.updateMatrixWorld(true);
    }
  }
  return true;
}
