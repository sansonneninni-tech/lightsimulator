// Miniature del catalogo per gli arredi parametrici (quelli senza modello 3D).
// Uso: npx vite, poi node tools/thumbs/run.cjs (scrive public/catalog/th/p-<id>.webp)
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { FURNITURE, buildFurniture, furnitureReady } from '../../src/engine/furniture';

export async function renderAll(size = 144): Promise<Record<string, string>> {
  const S = size * 2;
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.setSize(S, S, false);
  r.outputColorSpace = THREE.SRGBColorSpace;
  r.toneMapping = THREE.NeutralToneMapping;
  r.toneMappingExposure = 1.0;
  r.setClearColor(0x000000, 0);
  const scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(r);
  scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  const key = new THREE.DirectionalLight(0xffffff, 1.6);
  key.position.set(2, 4, 3);
  scene.add(key);
  const cam = new THREE.PerspectiveCamera(30, 1, 0.01, 100);
  const out: Record<string, string> = {};
  const small = document.createElement('canvas');
  small.width = small.height = size;
  const ctx = small.getContext('2d')!;
  for (const k of FURNITURE) {
    const g = buildFurniture({ id: 'th', kind: k.id, position: [0, 0, 0], rotationY: 0, color: k.finishes[0] }, 2.8);
    await furnitureReady();
    scene.add(g);
    g.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(g);
    const c = box.getCenter(new THREE.Vector3());
    const sph = box.getBoundingSphere(new THREE.Sphere());
    const dir = k.flat ? new THREE.Vector3(0.45, 1.1, 0.8).normalize() : new THREE.Vector3(0.65, 0.42, 1).normalize();
    const dist = sph.radius / Math.sin(THREE.MathUtils.degToRad(cam.fov / 2)) * 0.98;
    cam.position.copy(c).addScaledVector(dir, dist);
    cam.lookAt(c);
    r.render(scene, cam);
    ctx.clearRect(0, 0, size, size);
    ctx.drawImage(r.domElement, 0, 0, size, size);
    out[k.id] = small.toDataURL('image/webp', 0.9);
    scene.remove(g);
  }
  r.dispose();
  return out;
}
