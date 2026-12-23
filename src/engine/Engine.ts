// Motore 3D: scena dalla ricostruzione, luci in tempo reale, navigazione libera,
// esposizione fisica, false color e render finale in path tracing.
import * as THREE from 'three';
import { WebGLPathTracer, PhysicalCamera, PhysicalSpotLight } from 'three-gpu-pathtracer';
import { computeBoundsTree, disposeBoundsTree, acceleratedRaycast } from 'three-mesh-bvh';
import { RectAreaLightUniformsLib } from 'three/examples/jsm/lights/RectAreaLightUniformsLib.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import type { Reconstruction } from './reconstruct';
import {
  LightState, fixtureById, effectiveLumens, diffusionById, lightColor, spotAngles, spotCandela, illuminanceAt,
  ev100, exposureFromEV100, ISO_VALUES, FSTOPS, SENSORS, ASPECTS, fStopForLux, LOOKS,
} from './photometry';
import { PersonState, buildMannequin, applyPose } from './mannequin';
import { SunState, sunDirection, sunSky } from './sun';
import type { PropState, CamState, SceneSnapshot } from '../store';
import { RoomSpec, WallId, wallFrame, buildRoom, roomBounds, windowInfos, skyTexture, WindowInfoLite } from './room';
import { FurnitureState, buildFurniture, furnitureReady, onFurnitureLoaded, furnitureKind } from './furniture';
import { denoise } from './denoise';
import { Rigs, METAL as RIG_METAL } from './rigs';
import { loadFigure, poseFigure, figureModel } from './figure';
import { MH_MAP } from './metahuman';
import { SKIN_MARK } from './human';
import { buildOutdoor, OutdoorBuild, groundHeight, terrainHeight, CITY } from './outdoor';

(THREE.BufferGeometry.prototype as any).computeBoundsTree = computeBoundsTree;
(THREE.BufferGeometry.prototype as any).disposeBoundsTree = disposeBoundsTree;
(THREE.Mesh.prototype as any).raycast = acceleratedRaycast;

const srgbToLin = (c: number) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
const linToSrgb = (c: number) => (c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055);

const QUAD_VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const QUAD_FRAG = `
precision highp float;
uniform sampler2D tDiffuse; uniform float exposure; uniform int falseColor; uniform int look; uniform vec4 frame; uniform float maskAlpha;
uniform sampler2D tPhoto; uniform sampler2D tBase; uniform sampler2D tCur; uniform sampler2D tMask;
uniform sampler2D tAdd; uniform float addW;
uniform sampler2D tAO; uniform float aoW;
uniform float relightW; uniform float photoK; uniform vec2 texel; uniform mat4 invProj; uniform mat3 camRot; uniform mat3 photoRotInv; uniform mat4 photoProj;
varying vec2 vUv;
vec3 neutral(vec3 color){
  const float startCompression = 0.8 - 0.04; const float desaturation = 0.15;
  float x = min(color.r, min(color.g, color.b));
  float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
  color -= offset;
  float peak = max(color.r, max(color.g, color.b));
  if (peak < startCompression) return color;
  const float d = 1.0 - startCompression;
  float newPeak = 1.0 - d * d / (peak + d - startCompression);
  color *= newPeak / peak;
  float g = 1.0 - 1.0 / (desaturation * (peak - newPeak) + 1.0);
  return mix(color, vec3(newPeak), g);
}
vec3 toSRGB(vec3 c){ return mix(c * 12.92, 1.055 * pow(c, vec3(1.0/2.4)) - 0.055, step(vec3(0.0031308), c)); }
float lumaOf(vec3 c){ return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
vec3 sCurve(vec3 x, float k){ return clamp(x + k * x * (1.0 - x) * (2.0 * x - 1.0), 0.0, 1.0); }
float hash(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
// look di camera, nello spazio del monitor (uguale in anteprima e nello scatto)
vec3 applyLook(vec3 s, int lk){
  float y = lumaOf(s);
  if (lk == 1) { // pellicola: curva da stampa, ombre fredde, alte luci calde, nero appena aperto, grana
    s = sCurve(s, 0.55);
    s = mix(s, vec3(lumaOf(s)), 0.12);
    s += vec3(-0.012, 0.004, 0.022) * (1.0 - y) + vec3(0.035, 0.012, -0.03) * y;
    s = s * 0.95 + 0.025;
    s += (hash(gl_FragCoord.xy) - 0.5) * 0.035 * (1.0 - abs(y - 0.5));
  } else if (lk == 2) { // teal & orange: incarnati caldi, ombre e fondi verso il ciano
    float warm = clamp((s.r - s.b) * 2.5, 0.0, 1.0);
    vec3 teal = vec3(0.0, 0.035, 0.06) * (1.0 - y) * (1.0 - warm);
    vec3 orange = vec3(0.05, 0.015, -0.04) * warm * y;
    s = sCurve(s + teal + orange - vec3(0.02, 0.0, 0.0) * (1.0 - warm) * (1.0 - y), 0.35);
    s = mix(vec3(lumaOf(s)), s, 1.12);
  } else if (lk == 3) { // bleach bypass: argento lasciato, colore spento e contrasto duro
    s = mix(s, vec3(y), 0.55);
    s = sCurve(s, 0.9);
  } else if (lk == 4) { // bianco e nero (filtro giallo: cieli un po' più scuri)
    float g = dot(s, vec3(0.32, 0.6, 0.08));
    s = sCurve(vec3(g), 0.5);
  } else if (lk == 5) { // notte americana: due stop sotto, blu, poco colore, alte luci contenute
    s = mix(s, vec3(y), 0.6) * vec3(0.55, 0.72, 1.0) * 0.6;
    s = pow(max(s, 0.0), vec3(1.1));
  }
  return clamp(s, 0.0, 1.0);
}
void main(){
  vec3 scene = texture2D(tDiffuse, vUv).rgb;
  // ombre di contatto in anteprima (lo scatto in path tracing le ha già vere)
  if (aoW > 0.0) scene *= mix(1.0, texture2D(tAO, vUv).r, aoW);
  if (relightW > 0.0) {
    // dal punto di vista della foto: la foto stessa, più (o meno) ciò che cambia nelle luci
    vec4 v = invProj * vec4(vUv * 2.0 - 1.0, 1.0, 1.0);
    vec3 dir = camRot * (v.xyz / v.w);
    vec4 cl = photoProj * vec4(photoRotInv * dir, 1.0);
    if (cl.w > 0.0) {
      vec2 puv = cl.xy / cl.w * 0.5 + 0.5;
      float edge = smoothstep(0.0, 0.002, min(min(puv.x, 1.0 - puv.x), min(puv.y, 1.0 - puv.y)));
      if (edge > 0.0) {
        // differenza ammorbidita: i cambi di luce sono morbidi, l'aliasing delle ombre no
        vec3 cur = vec3(0.0), base = vec3(0.0);
        for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
          vec2 o = vec2(float(i), float(j)) * texel * 1.5;
          cur += texture2D(tCur, puv + o).rgb; base += texture2D(tBase, puv + o).rgb;
        }
        cur /= 9.0; base /= 9.0;
        vec3 photo = texture2D(tPhoto, puv).rgb * photoK;
        // luce tolta: la foto si scurisce in proporzione; luce aggiunta: si somma
        float eps = 0.02 * photoK;
        vec3 down = photo * (min(cur, base) + eps) / (base + eps);
        vec3 relit = down + max(cur - base, 0.0);
        relit = mix(relit, texture2D(tCur, puv).rgb, texture2D(tMask, puv).r);
        scene = mix(scene, relit, relightW * edge);
      }
    }
  }
  // scatto: luci aggiunte calcolate in path tracing, sommate alla scena
  if (addW > 0.0) scene += texture2D(tAdd, vUv).rgb * addW;
  vec3 c = max(scene * exposure, 0.0);
  vec3 s = toSRGB(clamp(neutral(c), 0.0, 1.0));
  vec3 s0 = s;
  if (look > 0) s = applyLook(s, look);
  if (falseColor == 1) {
    s = s0;
    float y = dot(s, vec3(0.2126, 0.7152, 0.0722)) * 100.0;
    vec3 g = vec3(dot(s, vec3(0.2126, 0.7152, 0.0722))) * 0.8 + 0.05;
    if (y < 2.5) g = vec3(0.45, 0.05, 0.6);
    else if (y < 4.0) g = vec3(0.1, 0.25, 0.95);
    else if (y >= 38.0 && y < 42.0) g = vec3(0.25, 0.75, 0.25);
    else if (y >= 52.0 && y < 56.0) g = vec3(0.95, 0.55, 0.68);
    else if (y >= 97.0 && y < 99.0) g = vec3(1.0, 0.9, 0.1);
    else if (y >= 99.0) g = vec3(0.95, 0.1, 0.1);
    s = g;
  }
  // mascherina del formato
  if (vUv.x < frame.x || vUv.x > frame.z || vUv.y < frame.y || vUv.y > frame.w) s *= maskAlpha;
  gl_FragColor = vec4(s, 1.0);
}`;

// profondità di campo: distanza dalla camera per pixel, poi sfocatura con il circolo di confusione
// con lo scheletro: le persone (figure con ossa) vanno nella posa vera, non in quella di riposo a braccia aperte
const DIST_VERT = `#include <common>
#include <skinning_pars_vertex>
varying float vD;
void main(){
  #include <skinbase_vertex>
  #include <begin_vertex>
  #include <skinning_vertex>
  vec4 mv = modelViewMatrix * vec4(transformed, 1.0); vD = length(mv.xyz); gl_Position = projectionMatrix * mv;
}`;
const DIST_FRAG = `varying float vD; void main(){ gl_FragColor = vec4(vD, 0.0, 0.0, 1.0); }`;
const DOF_FRAG = `
precision highp float;
uniform sampler2D tColor; uniform sampler2D tDist; uniform vec2 texel; uniform float A; uniform float S; uniform float pxPerMM; uniform float maxR;
varying vec2 vUv;
// diametro del circolo di confusione in pixel -> raggio
float coc(float dm){ float d = max(dm * 1000.0, 1.0); return min(maxR, 0.5 * A * abs(d - S) / d * pxPerMM); }
vec3 lin(vec3 c){ return pow(c, vec3(2.2)); }
void main(){
  float r0 = coc(texture2D(tDist, vUv).r);
  vec3 c0 = lin(texture2D(tColor, vUv).rgb);
  if (r0 < 0.5) { gl_FragColor = vec4(pow(c0, vec3(1.0/2.2)), 1.0); return; }
  vec3 acc = c0; float wsum = 1.0;
  for (int i = 0; i < 64; i++) {
    float fi = float(i);
    float r = sqrt((fi + 0.5) / 64.0) * r0;
    float a = fi * 2.39996;
    vec2 uv = vUv + vec2(cos(a), sin(a)) * r * texel;
    float rs = coc(texture2D(tDist, uv).r);
    // un campione conta se il suo circolo copre questo pixel (niente aloni dal nitido)
    float w = clamp(rs - r + 1.0, 0.0, 1.0);
    acc += lin(texture2D(tColor, uv).rgb) * w; wsum += w;
  }
  gl_FragColor = vec4(pow(acc / wsum, vec3(1.0/2.2)), 1.0);
}`;

interface LightObj { state: LightState; raster: THREE.Light; target: THREE.Object3D; doors: THREE.Group | null }

export interface Grab { start?: () => void; move: (e: PointerEvent) => void; end?: () => void }

export interface Hit { point: THREE.Vector3; normal: THREE.Vector3; object: THREE.Object3D }

// quanto schiarire i capelli nello scatto: la luce che li attraversa il path tracer non la calcola
const schiarita = (c: THREE.Color) => Math.max(1, Math.min(2, 0.8 / Math.max(c.r, c.g, c.b, 0.01)));

export class Engine {
  container: HTMLElement;
  renderer: THREE.WebGLRenderer;
  scene = new THREE.Scene();
  camera = new PhysicalCamera(50, 1, 0.03, 200);
  rt: THREE.WebGLRenderTarget;
  quad: THREE.Mesh;
  quadScene = new THREE.Scene();
  quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  quadMat: THREE.ShaderMaterial;

  recon: Reconstruction | null = null;
  room = new THREE.Group();
  surfaces: THREE.Object3D[] = [];
  material: THREE.MeshStandardMaterial | null = null;
  blurMaterial: THREE.MeshStandardMaterial | null = null;
  blurAlbedo: HTMLCanvasElement | null = null;
  blurEmissive: HTMLCanvasElement | null = null;
  blurEmissiveTex: THREE.CanvasTexture | null = null;
  panes: { mesh: THREE.Mesh; windowId: string }[] = [];
  fillMesh: THREE.Mesh | null = null;
  extraMats: { mat: THREE.MeshStandardMaterial; gain: number }[] = [];
  boxMats: [THREE.MeshStandardMaterial, THREE.MeshStandardMaterial][] = []; // copia della scatola, originale
  syncBox() { for (const [c, o] of this.boxMats) c.emissiveIntensity = o.emissiveIntensity; }
  emissiveCanvas: HTMLCanvasElement | null = null;
  emissiveTex: THREE.CanvasTexture | null = null;
  photoLin: Float32Array | null = null;
  maskLin: Map<string, Float32Array> = new Map();
  emW = 0; emH = 0;
  K = 1; // nits per unità di foto
  skyCal = 10000;

  rasterLights = new THREE.Group();
  rigs = new Rigs();
  lightObjs = new Map<string, LightObj>();
  people = new Map<string, { state: PersonState; obj: THREE.Group }>();
  props = new Map<string, { state: PropState; obj: THREE.Group }>();
  sun = new THREE.DirectionalLight(0xffffff, 0);
  ambient = new THREE.AmbientLight(0xffffff, 0);
  // esterni: il cielo in anteprima (nello scatto è la mappa d'ambiente)
  hemi = new THREE.HemisphereLight(0xffffff, 0xffffff, 0);
  outdoor: OutdoorBuild | null = null;
  sceneryLights: LightState[] = []; // lampioni accesi di notte (città)
  skyView = 1;                      // frazione di cielo visibile al centro del set
  waterEnv: THREE.DataTexture | null = null;
  snapshot: SceneSnapshot | null = null;

  exposure = 1;
  frameRect = { x0: 0, y0: 0, x1: 1, y1: 1 }; // in coordinate UV del canvas (y in basso)
  dirty = true;
  onFrame: (() => void) | null = null;
  keys = new Set<string>();
  yaw = 0; pitch = 0; homeRoll = 0;
  albedoMean = 0.5;
  // vista dalla foto: foto proiettata + differenza di illuminazione
  photoCam = new THREE.PerspectiveCamera(50, 1, 0.03, 200);
  baseRT: THREE.WebGLRenderTarget | null = null;
  curRT: THREE.WebGLRenderTarget | null = null;
  maskRT: THREE.WebGLRenderTarget | null = null;
  relightPhotoTex: THREE.Texture | null = null;
  hasBase = false;
  maskBlack = new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.DoubleSide });
  maskWhite = new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide });
  shotRestore: (() => void) | null = null;
  // profondità di campo
  distRT = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType });
  postRT = new THREE.WebGLRenderTarget(4, 4, { type: THREE.UnsignedByteType });
  distMat = new THREE.ShaderMaterial({ vertexShader: DIST_VERT, fragmentShader: DIST_FRAG, side: THREE.DoubleSide });
  dofMat = new THREE.ShaderMaterial({
    vertexShader: QUAD_VERT, fragmentShader: DOF_FRAG, depthTest: false, depthWrite: false,
    uniforms: { tColor: { value: null }, tDist: { value: null }, texel: { value: new THREE.Vector2() }, A: { value: 0 }, S: { value: 2000 }, pxPerMM: { value: 1 }, maxR: { value: 24 } },
  });
  dofScene = new THREE.Scene();
  focusM = 2; // distanza di messa a fuoco in uso (metri)
  homePose: { pos: THREE.Vector3; quat: THREE.Quaternion; fov: number } | null = null;
  pt: any = null;
  shot: { target: number; start: number; onProgress: (p: number) => void; resolve: (c: HTMLCanvasElement | null) => void; ptLights: THREE.Group } | null = null;
  lastTime = performance.now();
  disposed = false;
  navEnabled = true;
  // stanza costruita a mano
  built: RoomSpec | null = null;
  furn = new Map<string, { state: FurnitureState; obj: THREE.Group; ceil: number }>();
  skyTex: THREE.DataTexture | null = null;
  selBox = new THREE.Box3Helper(new THREE.Box3(), 0xffffff);
  selId: string | null = null;
  picks: THREE.Mesh[] = [];
  tmpRT: THREE.WebGLRenderTarget | null = null;
  // ombre di contatto dell'anteprima (GTAO a metà risoluzione)
  gtao: GTAOPass | null = null;
  aoOff = new URLSearchParams(location.search).has('noao');
  aoStrength = 0.8;

  constructor(container: HTMLElement) {
    this.container = container;
    RectAreaLightUniformsLib.init();
    this.renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: false });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.NoToneMapping;
    container.appendChild(this.renderer.domElement);
    // un arredo a modello 3D è arrivato: riquadro, bagliori e immagine da aggiornare
    onFurnitureLoaded(() => { this.updateSelBox(); this.updateGlow(); this.dirty = true; });
    this.renderer.domElement.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;touch-action:none';
    this.rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4, colorSpace: THREE.LinearSRGBColorSpace });
    this.quadMat = new THREE.ShaderMaterial({
      vertexShader: QUAD_VERT, fragmentShader: QUAD_FRAG, depthTest: false, depthWrite: false,
      uniforms: { tDiffuse: { value: this.rt.texture }, exposure: { value: 1 }, falseColor: { value: 0 }, look: { value: 0 }, frame: { value: new THREE.Vector4(0, 0, 1, 1) }, maskAlpha: { value: 0.12 },
        tPhoto: { value: null }, tBase: { value: null }, tCur: { value: null }, tMask: { value: null }, tAdd: { value: null }, addW: { value: 0 }, tAO: { value: null }, aoW: { value: 0 }, relightW: { value: 0 }, photoK: { value: 1 }, texel: { value: new THREE.Vector2(0.001, 0.001) },
        invProj: { value: new THREE.Matrix4() }, camRot: { value: new THREE.Matrix3() }, photoRotInv: { value: new THREE.Matrix3() }, photoProj: { value: new THREE.Matrix4() } },
    });
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.quadMat);
    this.quad.frustumCulled = false;
    this.quadScene.add(this.quad);
    const dq = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.dofMat);
    dq.frustumCulled = false;
    this.dofScene.add(dq);

    this.scene.background = new THREE.Color(0x050506);
    this.scene.add(this.room, this.rasterLights, this.camera);
    this.selBox.visible = false;
    (this.selBox.material as THREE.LineBasicMaterial).transparent = true;
    (this.selBox.material as THREE.LineBasicMaterial).opacity = 0.55;
    this.scene.add(this.selBox);
    this.scene.add(this.rigs.group);
    this.rasterLights.add(this.sun, this.sun.target, this.ambient, this.hemi);
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(4096, 4096);
    this.sun.shadow.bias = -0.0004;
    this.sun.shadow.normalBias = 0.015;
    this.camera.filmGauge = 24.89;
    this.camera.apertureBlades = 0;

    new ResizeObserver(() => this.resize()).observe(container);
    this.resize();
    this.bindNav();
    const loop = () => {
      if (this.disposed) return;
      requestAnimationFrame(loop);
      this.tick();
    };
    requestAnimationFrame(loop);
  }

  // ---------------- dimensioni e inquadratura ----------------
  resize() {
    const w = Math.max(1, this.container.clientWidth), h = Math.max(1, this.container.clientHeight);
    this.renderer.setSize(w, h, false);
    const pr = this.renderer.getPixelRatio();
    this.rt.setSize(Math.round(w * pr), Math.round(h * pr));
    this.distRT.setSize(Math.round(w * pr), Math.round(h * pr));
    this.postRT.setSize(Math.round(w * pr), Math.round(h * pr));
    this.camera.aspect = w / h;
    this.updateLens();
    this.dirty = true;
  }

  viewShift = 0;
  setViewShift(px: number) {
    px = Math.max(0, Math.round(px));
    if (px === this.viewShift) return;
    this.viewShift = px;
    this.updateLens();
    this.dirty = true;
  }

  get cam(): CamState | null { return this.snapshot?.cam || null; }

  updateLens() {
    const w = Math.max(1, this.container.clientWidth), h = Math.max(1, this.container.clientHeight);
    const cam = this.cam;
    const sensor = SENSORS.find((s) => s.id === (cam?.sensor || 's35')) || SENSORS[0];
    const focal = cam?.focal || 24;
    const ar = ASPECTS.find((a) => a.id === (cam?.aspect || 'free'))?.ratio || 0;
    // rettangolo del formato dentro il canvas
    let fw = w, fh = h;
    if (ar) { if (w / h > ar) { fh = h * 0.86; fw = fh * ar; if (fw > w * 0.94) { fw = w * 0.94; fh = fw / ar; } } else { fw = w * 0.94; fh = fw / ar; if (fh > h * 0.86) { fh = h * 0.86; fw = fh * ar; } } }
    else { fw = w; fh = h; }
    this.frameRect = { x0: (w - fw) / 2 / w, y0: (h - fh) / 2 / h, x1: (w + fw) / 2 / w, y1: (h + fh) / 2 / h };
    // il lato largo del sensore copre la larghezza del formato
    const tanHalfH = sensor.width / (2 * focal);
    const tanHalfV = tanHalfH * (h / fw);
    this.camera.fov = THREE.MathUtils.radToDeg(2 * Math.atan(tanHalfV));
    this.camera.aspect = w / h;
    this.camera.filmGauge = sensor.width * (w / fw);
    // telefono con un foglio aperto: la scena sale nella parte libera sopra il foglio
    if (this.viewShift > 0 && !this.shot) this.camera.setViewOffset(w, h, 0, this.viewShift, w, h);
    else this.camera.clearViewOffset();
    this.camera.updateProjectionMatrix();
    this.quadMat.uniforms.frame.value.set(this.frameRect.x0, this.frameRect.y0, this.frameRect.x1, this.frameRect.y1);
    this.quadMat.uniforms.maskAlpha.value = ar ? 0.1 : 1;
  }

  // focale equivalente per il campo visivo verticale della foto
  focalForPhoto(sensorId: string) {
    if (!this.recon) return 24 * ((SENSORS.find((s) => s.id === sensorId) || SENSORS[0]).width / 24.89);
    const sensor = SENSORS.find((s) => s.id === sensorId) || SENSORS[0];
    const w = Math.max(1, this.container.clientWidth), h = Math.max(1, this.container.clientHeight);
    const tanV = Math.tan(THREE.MathUtils.degToRad(this.recon.camera.fov) / 2);
    // vogliamo che la foto riempia l'altezza del canvas: tanHalfV(canvas) = tanV
    // la foto copre tutto lo schermo (come "cover"): si taglia il lato in eccesso
    const tanHalfH = tanV * Math.min(w / h, this.recon.camera.aspect);
    return sensor.width / (2 * tanHalfH);
  }

  // ---------------- ricostruzione ----------------
  loadRecon(recon: Reconstruction) {
    this.camera.near = 0.03; this.camera.far = 200; this.camera.updateProjectionMatrix();
    this.outdoor = null; this.sceneryLights = []; this.hemi.visible = false; this.sun.shadow.bias = -0.0004; this.skyView = 1;
    this.clearBuilt();
    this.picks = [];
    this.recon = recon;
    for (const c of [...this.room.children]) { this.room.remove(c); c.traverse((o: any) => { o.geometry?.dispose?.(); }); }
    this.surfaces = [];
    this.panes = [];
    this.maskLin.clear();

    const photoTex = new THREE.CanvasTexture(recon.photo);
    photoTex.colorSpace = THREE.SRGBColorSpace;
    photoTex.anisotropy = 8;
    const albedoTex = new THREE.CanvasTexture(recon.albedo);
    albedoTex.colorSpace = THREE.SRGBColorSpace;
    albedoTex.anisotropy = 8;

    // emissivo = foto lineare × quota residua (+ sorgenti lette)
    const EW = Math.min(1024, recon.photo.width), EH = Math.round((EW * recon.photo.height) / recon.photo.width);
    this.emW = EW; this.emH = EH;
    const ec = document.createElement('canvas'); ec.width = EW; ec.height = EH;
    const ectx = ec.getContext('2d', { willReadFrequently: true })!;
    ectx.drawImage(recon.photo, 0, 0, EW, EH);
    const pd = ectx.getImageData(0, 0, EW, EH).data;
    this.photoLin = new Float32Array(EW * EH * 3);
    for (let i = 0; i < EW * EH; i++) for (let c = 0; c < 3; c++) this.photoLin[i * 3 + c] = srgbToLin(pd[i * 4 + c] / 255);
    for (const m of recon.masks) {
      const mc = document.createElement('canvas'); mc.width = EW; mc.height = EH;
      const mctx = mc.getContext('2d', { willReadFrequently: true })!;
      mctx.drawImage(m.mask, 0, 0, EW, EH);
      const md = mctx.getImageData(0, 0, EW, EH).data;
      const arr = new Float32Array(EW * EH);
      for (let i = 0; i < EW * EH; i++) arr[i] = md[i * 4 + 3] / 255;
      this.maskLin.set(m.lightId, arr);
    }
    this.emissiveCanvas = ec;
    this.emissiveTex = new THREE.CanvasTexture(ec);
    this.emissiveTex.colorSpace = THREE.SRGBColorSpace;

    const mat = new THREE.MeshStandardMaterial({
      map: albedoTex, emissiveMap: this.emissiveTex, emissive: new THREE.Color(1, 1, 1), emissiveIntensity: 1,
      roughness: 0.82, metalness: 0, side: THREE.DoubleSide,
    });
    this.material = mat;
    this.albedoMean = meanLinear(recon.albedo);
    // materiale sfocato per le parti della stanza che la foto non vede
    this.blurAlbedo = blurCanvas(recon.albedo, 48);
    const blurAlbedoTex = new THREE.CanvasTexture(this.blurAlbedo);
    blurAlbedoTex.colorSpace = THREE.SRGBColorSpace;
    this.blurEmissive = blurCanvas(ec, 48);
    this.blurEmissiveTex = new THREE.CanvasTexture(this.blurEmissive);
    this.blurEmissiveTex.colorSpace = THREE.SRGBColorSpace;
    this.blurMaterial = new THREE.MeshStandardMaterial({
      map: blurAlbedoTex, emissiveMap: this.blurEmissiveTex, emissive: new THREE.Color(1, 1, 1), emissiveIntensity: 1,
      roughness: 0.9, metalness: 0, side: THREE.DoubleSide,
    });

    const { gw, gh, world, camDepth } = recon;
    // ---- mesh di profondità ----
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(world.slice(), 3));
    const uv = new Float32Array(gw * gh * 2);
    for (let j = 0; j < gh; j++) for (let i = 0; i < gw; i++) { const k = j * gw + i; uv[k * 2] = i / (gw - 1); uv[k * 2 + 1] = 1 - j / (gh - 1); }
    geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    const idx: number[] = [];
    const fill: number[] = []; // salti di profondità: superfici di raccordo sfocate al posto dei buchi
    const ta = new THREE.Vector3(), tb = new THREE.Vector3(), tc = new THREE.Vector3(), tn = new THREE.Vector3(), tv = new THREE.Vector3();
    const camP = new THREE.Vector3(...recon.camera.position);
    const inWindow = (u: number, v: number) => recon.windows.some((w) => u > w.bbox[0] - 0.004 && u < w.bbox[2] + 0.004 && v > w.bbox[1] - 0.004 && v < w.bbox[3] + 0.004);
    for (let j = 0; j < gh - 1; j++) for (let i = 0; i < gw - 1; i++) {
      const a = j * gw + i, b = a + 1, c = a + gw, d = c + 1;
      if (inWindow((i + 0.5) / (gw - 1), (j + 0.5) / (gh - 1))) continue;
      // per triangolo (bordi più fini): salti di profondità e triangoli stirati diventano buchi
      const tri = (p: number, q: number, r: number) => {
        const zp = camDepth[p], zq = camDepth[q], zr = camDepth[r];
        const mx = Math.max(zp, zq, zr), mn = Math.min(zp, zq, zr);
        if (mx / mn > 1.08 + 0.012 * mn) { if (mx / mn < 1.9) fill.push(p, q, r); return; }
        ta.set(world[p * 3], world[p * 3 + 1], world[p * 3 + 2]);
        tb.set(world[q * 3], world[q * 3 + 1], world[q * 3 + 2]);
        tc.set(world[r * 3], world[r * 3 + 1], world[r * 3 + 2]);
        tn.subVectors(tb, ta).cross(tc.sub(ta));
        const ln = tn.length();
        if (ln > 1e-9) {
          tv.copy(ta).sub(camP).normalize();
          if (Math.abs(tn.dot(tv) / ln) < 0.06) { fill.push(p, q, r); return; }
        }
        idx.push(p, q, r);
      };
      tri(a, c, b); tri(b, c, d);
    }
    geo.setIndex(idx);
    geo.computeVertexNormals();
    // raccordi: stessa griglia, nessuna ombra portata
    const fgeo = new THREE.BufferGeometry();
    fgeo.setAttribute('position', geo.attributes.position);
    fgeo.setAttribute('uv', geo.attributes.uv);
    fgeo.setIndex(fill);
    fgeo.computeVertexNormals();
    const fillMesh = new THREE.Mesh(fgeo, this.blurMaterial);
    fillMesh.name = 'raccordi';
    fillMesh.castShadow = false; fillMesh.receiveShadow = true;
    this.fillMesh = fillMesh;
    // pareti, pavimento e soffitto letti (vicini ai piani della stanza) non portano ombre:
    // l'involucro le porta già, e i loro bordi irregolari disegnavano strisce di luce e ombra
    const [rx0, ry0, rz0] = recon.room.min, [rx1, ry1] = recon.room.max;
    const near = (k: number) => {
      const x = world[k * 3], y = world[k * 3 + 1], z = world[k * 3 + 2];
      return Math.min(x - rx0, rx1 - x, y - ry0, ry1 - y, z - rz0) < 0.3;
    };
    const objIdx: number[] = [], shellIdx: number[] = [];
    for (let t = 0; t < idx.length; t += 3) {
      const [p, q, r] = [idx[t], idx[t + 1], idx[t + 2]];
      (near(p) && near(q) && near(r) ? shellIdx : objIdx).push(p, q, r);
    }
    const sgeo = new THREE.BufferGeometry();
    for (const k of ['position', 'uv', 'normal']) sgeo.setAttribute(k, geo.attributes[k]);
    sgeo.setIndex(shellIdx);
    (sgeo as any).computeBoundsTree();
    const shellMesh = new THREE.Mesh(sgeo, mat);
    shellMesh.name = 'stanza';
    shellMesh.castShadow = false; shellMesh.receiveShadow = true;
    geo.setIndex(objIdx);
    (geo as any).computeBoundsTree();
    const depthMesh = new THREE.Mesh(geo, mat);
    depthMesh.name = 'oggetti';
    depthMesh.castShadow = true; depthMesh.receiveShadow = true;
    this.room.add(depthMesh, shellMesh, fillMesh);
    this.surfaces.push(depthMesh, shellMesh);

    // ---- foto in più: le parti della stanza che la prima foto non vede ----
    this.extraMats = [];
    for (const ex of recon.extras || []) {
      if (!ex.index.length) continue;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(ex.world.slice(), 3));
      const euv = new Float32Array(ex.gw * ex.gh * 2);
      for (let j = 0; j < ex.gh; j++) for (let i = 0; i < ex.gw; i++) { const k = j * ex.gw + i; euv[k * 2] = i / (ex.gw - 1); euv[k * 2 + 1] = 1 - j / (ex.gh - 1); }
      g.setAttribute('uv', new THREE.BufferAttribute(euv, 2));
      g.setIndex(ex.index);
      g.computeVertexNormals();
      (g as any).computeBoundsTree();
      const at = new THREE.CanvasTexture(ex.albedo); at.colorSpace = THREE.SRGBColorSpace; at.anisotropy = 8;
      const et = new THREE.CanvasTexture(ex.photo); et.colorSpace = THREE.SRGBColorSpace;
      const em = new THREE.MeshStandardMaterial({ map: at, emissiveMap: et, emissive: new THREE.Color(1, 1, 1), emissiveIntensity: 0, roughness: 0.85, metalness: 0, side: THREE.DoubleSide });
      this.extraMats.push({ mat: em, gain: ex.gain });
      const mesh = new THREE.Mesh(g, em);
      mesh.name = 'foto in più';
      mesh.castShadow = true; mesh.receiveShadow = true;
      this.room.add(mesh);
      this.surfaces.push(mesh);
    }

    // ---- scatola della stanza (per girare liberamente) ----
    const box = this.buildBox(recon, mat);
    this.room.add(box);
    this.surfaces.push(box);

    // ---- finestre: vetro con la vista esterna della foto ----
    for (const w of recon.windows) {
      const pg = new THREE.PlaneGeometry(w.width, w.height);
      const [u0, v0, u1, v1] = w.bbox;
      const puv = pg.attributes.uv as THREE.BufferAttribute;
      for (let k = 0; k < puv.count; k++) {
        const uu = puv.getX(k), vv = puv.getY(k);
        // il piano guarda verso l'interno: la sua destra locale è -right della finestra vista da dentro
        puv.setXY(k, u0 + (1 - uu) * (u1 - u0), 1 - (v1 - (vv) * (v1 - v0)));
      }
      const pm = new THREE.MeshPhysicalMaterial({
        color: 0xffffff, emissive: 0xffffff, emissiveMap: photoTex, emissiveIntensity: 1,
        transmission: 1, roughness: 0, metalness: 0, ior: 1.5, thickness: 0, transparent: false, side: THREE.DoubleSide,
      });
      const pane = new THREE.Mesh(pg, pm);
      const n = new THREE.Vector3(...w.normal);
      pane.position.set(...w.center).addScaledVector(n, -0.005);
      pane.lookAt(pane.position.clone().sub(n)); // la faccia +Z guarda fuori, così la vista da dentro è la faccia posteriore
      pane.castShadow = false; pane.receiveShadow = false;
      pane.name = 'vetro';
      this.room.add(pane);
      this.panes.push({ mesh: pane, windowId: w.id });
    }

    this.homePose = {
      pos: new THREE.Vector3(...recon.camera.position),
      quat: new THREE.Quaternion(...recon.camera.quaternion),
      fov: recon.camera.fov,
    };
    this.resetView();
    this.setupRelight(recon);
    // ombre del sole: la camera d'ombra copre la stanza
    const size = new THREE.Vector3(recon.room.max[0] - recon.room.min[0], recon.room.max[1] - recon.room.min[1], recon.room.max[2] - recon.room.min[2]);
    const r = size.length() / 2 + 0.5;
    const sc = this.sun.shadow.camera as THREE.OrthographicCamera;
    sc.left = -r; sc.right = r; sc.top = r; sc.bottom = -r; sc.near = 0.1; sc.far = r * 4; sc.updateProjectionMatrix();
    this.dirty = true;
  }

  // ---------------- stanza costruita a mano ----------------
  get bounds(): { min: [number, number, number]; max: [number, number, number] } {
    if (this.built) return roomBounds(this.built);
    if (this.recon) return this.recon.room;
    return { min: [-3, 0, -3], max: [3, 2.8, 3] };
  }

  windowList(): WindowInfoLite[] {
    if (this.built) return windowInfos(this.built, true);
    return this.recon?.windows || [];
  }

  clearBuilt() {
    for (const [, o] of this.furn) this.scene.remove(o.obj);
    this.furn.clear();
    this.built = null;
  }

  loadRoom(spec: RoomSpec, resetView: boolean) {
    const first = !this.built;
    this.recon = null;
    for (const c of [...this.room.children]) { this.room.remove(c); c.traverse((o: any) => { o.geometry?.dispose?.(); }); }
    this.surfaces = []; this.panes = []; this.maskLin.clear(); this.extraMats = []; this.boxMats = [];
    this.fillMesh = null; this.material = null; this.blurMaterial = null; this.photoLin = null; this.emissiveCanvas = null;
    this.hasBase = false; this.quadMat.uniforms.relightW.value = 0;
    this.built = spec;
    this.outdoor = spec.outdoor ? buildOutdoor(spec) : null;
    const { group, surfaces, picks } = this.outdoor ? { ...this.outdoor, picks: [] as THREE.Mesh[] } : buildRoom(spec);
    this.room.add(group);
    this.surfaces = surfaces;
    this.picks = picks;
    this.K = 1;
    // vista iniziale: da un angolo verso l'angolo opposto, come si entra in una stanza
    // (in esterni: dal bordo del set verso il centro, all'altezza degli occhi)
    const W = spec.width, D = spec.depth;
    const m = Math.min(0.5, W * 0.1, D * 0.1);
    const pos = spec.outdoor ? new THREE.Vector3(0.7, 1.6, Math.min(D / 2 - 0.5, 4.5)) : new THREE.Vector3(W / 2 - m, Math.min(1.6, spec.height - 0.3), D / 2 - m);
    const dir = spec.outdoor ? new THREE.Vector3(0, 1.3, -1).sub(pos) : new THREE.Vector3(-W * 0.22, 1.05, -D * 0.3).sub(pos);
    this.homePose = {
      pos,
      quat: new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.atan2(dir.y, Math.hypot(dir.x, dir.z)), Math.atan2(-dir.x, -dir.z), 0, 'YXZ')),
      fov: 50,
    };
    if (resetView || first) this.resetView(); else { this.applyLook(); }
    const b = this.bounds;
    const size = new THREE.Vector3(b.max[0] - b.min[0], b.max[1] - b.min[1], b.max[2] - b.min[2]);
    const r = size.length() / 2 + 0.6;
    const sc = this.sun.shadow.camera as THREE.OrthographicCamera;
    // esterni: si vede fino all'orizzonte (dune, palazzi in fondo alla strada, promontori)
    this.camera.near = spec.outdoor ? 0.05 : 0.03; this.camera.far = spec.outdoor ? 4000 : 200; this.camera.updateProjectionMatrix();
    if (spec.outdoor) {
      // esterni: l'ombra copre il set e un po' attorno; parte da lontano, così anche i palazzi fanno ombra
      const ro = spec.outdoor === 'citta' ? 45 : Math.hypot(spec.width, spec.depth) / 2 + 8;
      sc.left = -ro; sc.right = ro; sc.top = ro; sc.bottom = -ro; sc.near = 1; sc.far = 700; sc.updateProjectionMatrix();
      this.sun.shadow.bias = -0.012 / 700;
      this.skyView = this.skyFraction(new THREE.Vector3(0, 1.5, 0), new THREE.Vector3(0, 1, 0), 128);
    } else {
      sc.left = -r; sc.right = r; sc.top = r; sc.bottom = -r; sc.near = 0.1; sc.far = r * 4; sc.updateProjectionMatrix();
      this.sun.shadow.bias = -0.0004;
      this.skyView = 1;
    }
    // le lampade appese seguono l'altezza del soffitto
    for (const [id, o] of this.furn) if (o.ceil !== spec.height) { this.scene.remove(o.obj); this.furn.delete(id); }
    if (this.snapshot) { this.syncLights(this.snapshot.lights, this.snapshot.sun); this.syncSun(this.snapshot.sun); }
    this.dirty = true;
  }

  // direzioni distribuite come il coseno attorno alla normale (sempre le stesse: letture stabili)
  cosineDirs(n: THREE.Vector3, N: number) {
    const t = Math.abs(n.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(1, 0, 0);
    const a = t.clone().cross(n).normalize(), b = n.clone().cross(a);
    const out: THREE.Vector3[] = [];
    for (let i = 0; i < N; i++) {
      const u = (i + 0.5) / N, phi = i * 2.399963;
      const sr = Math.sqrt(u), cz = Math.sqrt(1 - u);
      out.push(a.clone().multiplyScalar(sr * Math.cos(phi)).addScaledVector(b, sr * Math.sin(phi)).addScaledVector(n, cz));
    }
    return out;
  }

  // esterni: quanta parte di cielo vede un punto (pesata col coseno, come l'illuminamento)
  skyFraction(p: THREE.Vector3, n: THREE.Vector3, N = 64) {
    const rc = new THREE.Raycaster(); (rc as any).firstHitOnly = true; rc.far = 3000;
    let free = 0;
    for (const d of this.cosineDirs(n, N)) {
      if (d.y <= 0) continue;
      rc.set(p, d);
      if (!rc.intersectObjects(this.surfaces, false).length) free++;
    }
    return free / N;
  }

  // esterni: illuminamento dal cielo e dalla luce rimbalzata dal terreno e dai palazzi su un punto,
  // con le stesse radianze del cielo dello scatto (sono le direzioni libere a vedere il cielo)
  skyIrradiance(p: THREE.Vector3, n: THREE.Vector3, s: SunState) {
    const sk = sunSky(s);
    const skyLux = s.enabled ? sk.skyLux : 0.3;
    const skyNits = skyLux / Math.PI;
    const { dir: sunDir } = sunDirection(s);
    const sunOn = this.sun.visible ? this.sun.intensity : 0;
    const rc = new THREE.Raycaster(); (rc as any).firstHitOnly = true;
    const N = 48;
    let sum = 0;
    for (const d of this.cosineDirs(n, N)) {
      rc.set(p, d); rc.far = 3000;
      const h = rc.intersectObjects(this.surfaces, false)[0];
      if (!h) {
        sum += d.y > 0 ? skyNits * (0.75 + 0.5 * Math.pow(1 - d.y, 3)) : 0.18 * skyLux / Math.PI;
        continue;
      }
      // superficie vista: la sua luce riflessa (sole se la prende, più il cielo)
      const hn = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : new THREE.Vector3(0, 1, 0);
      if (hn.dot(d) > 0) hn.negate();
      let E = 0.8 * skyLux * 0.75;
      const c = hn.dot(sunDir);
      if (sunOn > 0 && c > 0) {
        rc.set(h.point.clone().addScaledVector(hn, 0.02), sunDir); rc.far = 600;
        if (!rc.intersectObjects(this.surfaces, false).length) E += sunOn * c;
      }
      sum += ((h.object.userData.albedo ?? 0.3) * E) / Math.PI;
    }
    return (Math.PI * sum) / N;
  }

  syncFurniture(list: FurnitureState[]) {
    const ids = new Set(list.map((f) => f.id));
    for (const [id, o] of this.furn) if (!ids.has(id)) { this.scene.remove(o.obj); this.furn.delete(id); }
    const ceil = this.built?.height || 2.8;
    for (const f of list) {
      let o = this.furn.get(f.id);
      if (!o || o.state.kind !== f.kind || o.state.color !== f.color || o.ceil !== ceil) {
        if (o) this.scene.remove(o.obj);
        const obj = buildFurniture(f, ceil);
        obj.userData.furnitureId = f.id;
        this.scene.add(obj);
        o = { state: f, obj, ceil };
        this.furn.set(f.id, o);
      }
      o.state = f;
      o.obj.position.set(...f.position);
      o.obj.rotation.set(0, THREE.MathUtils.degToRad(f.rotationY), 0);
      o.obj.updateMatrixWorld(true);
    }
    this.updateSelBox();
    this.updateGlow();
  }

  setSelected(id: string | null) {
    this.selId = id;
    this.updateSelBox();
    this.dirty = true;
  }

  updateSelBox() {
    const o = this.selId ? this.furn.get(this.selId) : null;
    if (o) { this.selBox.box.setFromObject(o.obj); this.selBox.visible = true; return; }
    // apertura (finestra, porta): il riquadro del suo telaio
    const box = new THREE.Box3();
    if (this.selId) this.room.traverse((m: any) => { if (m.isMesh && m.userData.openingId === this.selId) box.expandByObject(m); });
    if (!box.isEmpty()) { this.selBox.box.copy(box.expandByScalar(0.02)); this.selBox.visible = true; return; }
    this.selBox.visible = false;
  }

  // lampadine e paralumi accesi come la loro luce
  updateGlow() {
    if (!this.snapshot) return;
    const lights = this.snapshot.lights;
    for (const [id, o] of this.furn) {
      const L = lights.find((l) => l.attached === id);
      const lm = L && L.on ? effectiveLumens(L, 0) : 0;
      const col = L ? lightColor(L.kelvin, L.gel) : new THREE.Color(1, 1, 1);
      o.obj.traverse((m: any) => {
        if (!m.isMesh) return;
        if (m.userData.bulb) {
          const r = (m.geometry as THREE.SphereGeometry).parameters.radius;
          m.material.emissive.copy(col);
          m.material.emissiveIntensity = lm / (Math.PI * 4 * Math.PI * r * r);
        } else if (m.userData.glow) {
          const g = m.geometry as THREE.CylinderGeometry;
          const rr = (g.parameters.radiusTop + g.parameters.radiusBottom) / 2;
          // luce che attraversa il tessuto (circa un quarto), distribuita sul paralume
          m.material.emissive.copy(col).multiply(new THREE.Color(1, 0.93, 0.82));
          m.material.emissiveIntensity = (lm * 0.25) / (Math.PI * 2 * Math.PI * rr * g.parameters.height * 2);
        }
      });
    }
  }

  furnitureObjects() { return [...this.furn.values()].map((f) => f.obj); }

  // aggancio di una persona seduta o stesa a una seduta vicina (sedia, poltrona, divano, letto).
  // Solo entro R dal posto: con due sedie vicine vince la più vicina, lontano dagli arredi resta a terra.
  seatSnap(x: number, z: number, pose: string, R = 0.3, only?: string): { position: [number, number, number]; rotationY: number; furnitureId: string } | null {
    if (pose !== 'seduto' && pose !== 'steso') return null;
    let best: { position: [number, number, number]; rotationY: number; furnitureId: string } | null = null, bestD = R;
    const up = new THREE.Vector3(0, 1, 0);
    for (const [id, f] of this.furn) {
      if (only && id !== only) continue;
      const k = furnitureKind(f.state.kind);
      const cat = k.cat || '';
      const ok = pose === 'seduto' ? cat === 'sedute' || cat === 'divani' : cat === 'letti' || cat === 'divani';
      if (!ok || k.flat || k.wall != null || k.onTop || k.ceiling) continue;
      const r = THREE.MathUtils.degToRad(f.state.rotationY);
      const right = new THREE.Vector3(Math.cos(r), 0, -Math.sin(r)), fwd = new THREE.Vector3(Math.sin(r), 0, Math.cos(r));
      const c = new THREE.Vector3(f.state.position[0], 0, f.state.position[2]);
      const [W, D] = k.size;
      let target: THREE.Vector3, rotY: number, probe: THREE.Vector3;
      if (pose === 'seduto') {
        // lungo il divano ci sono più posti: il più vicino al punto
        const seat = c.clone().addScaledVector(fwd, D * 0.08);
        const half = Math.max(0, W / 2 - 0.32);
        const u = THREE.MathUtils.clamp(new THREE.Vector3(x, 0, z).sub(seat).dot(right), -half, half);
        probe = seat.clone().addScaledVector(right, u);
        target = probe.clone().addScaledVector(fwd, -0.04);
        rotY = f.state.rotationY;
      } else if (cat === 'letti') {
        probe = c.clone();
        target = c.clone().addScaledVector(fwd, 0.05);
        rotY = f.state.rotationY;
      } else {
        // steso sul divano: lungo il divano, testa verso il bracciolo destro
        probe = c.clone().addScaledVector(fwd, D * 0.08);
        target = probe.clone().addScaledVector(right, -0.28);
        rotY = f.state.rotationY - 90;
      }
      const d = Math.hypot(target.x - x, target.z - z);
      if (d >= bestD) continue;
      // altezza vera della seduta: dall'alto verso il basso sul mobile
      const rc = new THREE.Raycaster(new THREE.Vector3(probe.x, f.state.position[1] + Math.min(1.0, k.height + 0.05), probe.z), up.clone().negate(), 0, 2);
      const hit = rc.intersectObject(f.obj, true)[0];
      const top = hit ? hit.point.y : f.state.position[1] + (k.surface ?? (cat === 'letti' ? 0.55 : 0.45));
      const y = Math.max(0, top - (pose === 'seduto' ? 0.46 : 0.45));
      best = { position: [target.x, y, target.z], rotationY: ((rotY % 360) + 360) % 360, furnitureId: id };
      bestD = d;
    }
    return best;
  }

  buildBox(recon: Reconstruction, mat: THREE.MeshStandardMaterial) {
    const [x0, y0, z0] = recon.room.min, [x1, y1, z1] = recon.room.max;
    const camPos = new THREE.Vector3(...recon.camera.position);
    const camQ = new THREE.Quaternion(...recon.camera.quaternion);
    const inv = camQ.clone().invert();
    const tanV = Math.tan(THREE.MathUtils.degToRad(recon.camera.fov) / 2);
    const tanH = tanV * recon.camera.aspect;
    const inside = (p: THREE.Vector3) => {
      const c = p.clone().sub(camPos).applyQuaternion(inv);
      if (c.z > -0.05) return false;
      const u = (c.x / (-c.z * tanH) + 1) / 2, v = (c.y / (-c.z * tanV) + 1) / 2;
      if (!(u > 0.01 && u < 0.99 && v > 0.01 && v < 0.99)) return false;
      // la foto vede davvero questa parete solo se lì la profondità letta coincide:
      // altrimenti proietterebbe sulla scatola ciò che sta davanti (lampade, mobili) come strisce
      const gi = Math.min(recon.gw - 1, Math.max(0, Math.round(u * (recon.gw - 1))));
      const gj = Math.min(recon.gh - 1, Math.max(0, Math.round((1 - v) * (recon.gh - 1))));
      const dz = recon.camDepth[gj * recon.gw + gi];
      return Math.abs(dz + c.z) < Math.max(0.25, -c.z * 0.15);
    };
    const project = (p: THREE.Vector3) => {
      const c = p.clone().sub(camPos).applyQuaternion(inv);
      const z = Math.min(c.z, -0.25);
      const u = (c.x / (-z * tanH) + 1) / 2, v = (c.y / (-z * tanV) + 1) / 2;
      return [Math.min(0.998, Math.max(0.002, u)), Math.min(0.998, Math.max(0.002, v))];
    };
    const faces: { o: THREE.Vector3; a: THREE.Vector3; b: THREE.Vector3; back?: boolean }[] = [
      { o: new THREE.Vector3(x0, y0, z0), a: new THREE.Vector3(x1 - x0, 0, 0), b: new THREE.Vector3(0, y1 - y0, 0) }, // fondo
      { o: new THREE.Vector3(x0, y0, z1), a: new THREE.Vector3(0, 0, z0 - z1), b: new THREE.Vector3(0, y1 - y0, 0) }, // sinistra
      { o: new THREE.Vector3(x1, y0, z0), a: new THREE.Vector3(0, 0, z1 - z0), b: new THREE.Vector3(0, y1 - y0, 0) }, // destra
      { o: new THREE.Vector3(x0, y0, z1), a: new THREE.Vector3(x1 - x0, 0, 0), b: new THREE.Vector3(0, 0, z0 - z1) }, // pavimento
      { o: new THREE.Vector3(x0, y1, z0), a: new THREE.Vector3(x1 - x0, 0, 0), b: new THREE.Vector3(0, 0, z1 - z0) }, // soffitto
      { o: new THREE.Vector3(x1, y0, z1), a: new THREE.Vector3(x0 - x1, 0, 0), b: new THREE.Vector3(0, y1 - y0, 0), back: true }, // dietro la camera
    ];
    const N = 40;
    const pos: number[] = [], uvs: number[] = [], index: number[] = [];
    const backIndex: number[] = [], outIndex: number[] = [];
    const faceOut: number[] = [];
    let su = 0, sv = 0, sn = 0;
    const windows = recon.windows.map((w) => ({ w, c: new THREE.Vector3(...w.center) }));
    let base = 0;
    for (const f of faces) {
      const normal = f.a.clone().cross(f.b).normalize();
      // la normale deve guardare dentro la stanza
      const center = f.o.clone().addScaledVector(f.a, 0.5).addScaledVector(f.b, 0.5);
      const toIn = new THREE.Vector3((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2).sub(center);
      const flip = normal.dot(toIn) < 0;
      const planeD = -normal.dot(f.o);
      su = 0; sv = 0; sn = 0;
      base = pos.length / 3;
      for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
        const p = f.o.clone().addScaledVector(f.a, i / N).addScaledVector(f.b, j / N);
        pos.push(p.x, p.y, p.z);
        const [u, v] = project(p);
        uvs.push(u, v);
      }
      // finestre su questa faccia
      const winsHere = windows.filter(({ c }) => Math.abs(normal.dot(c) + planeD) < 1.2);
      for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
        const a = base + j * (N + 1) + i, b = a + 1, c = a + N + 1, d = c + 1;
        if (!f.back && winsHere.length) {
          const p = f.o.clone().addScaledVector(f.a, (i + 0.5) / N).addScaledVector(f.b, (j + 0.5) / N);
          const [u, v] = project(p);
          const vv = 1 - v;
          if (winsHere.some(({ w }) => u > w.bbox[0] && u < w.bbox[2] && vv > w.bbox[1] && vv < w.bbox[3])) continue;
        }
        const tri = flip ? [a, c, b, b, c, d] : [a, b, c, b, d, c];
        const pc = f.o.clone().addScaledVector(f.a, (i + 0.5) / N).addScaledVector(f.b, (j + 0.5) / N);
        if (f.back) backIndex.push(...tri);
        else if (inside(pc)) { index.push(...tri); const [u, v] = project(pc); su += u; sv += v; sn++; }
        else faceOut.push(...tri);
      }
      // parti che la foto non vede: un colore uniforme, preso dalla parte vista della stessa parete
      // (con le coordinate bloccate al bordo della foto venivano strisce)
      const mu = sn ? su / sn : 0.5, mv = sn ? sv / sn : 0.5;
      for (const k of faceOut) {
        outIndex.push(pos.length / 3);
        pos.push(pos[k * 3], pos[k * 3 + 1], pos[k * 3 + 2]);
        uvs.push(mu, mv);
      }
      faceOut.length = 0;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    g.setIndex([...index, ...outIndex, ...backIndex]);
    g.addGroup(0, index.length, 0);
    g.addGroup(index.length, outIndex.length, 2);
    g.addGroup(index.length + outIndex.length, backIndex.length, 1);
    g.computeVertexNormals();
    (g as any).computeBoundsTree();
    // parete dietro la camera: colore medio dell'albedo
    const avg = averageColor(recon.albedo);
    const backMat = new THREE.MeshStandardMaterial({ color: avg, roughness: 0.9, side: THREE.DoubleSide, emissive: avg, emissiveIntensity: 0 });
    // la scatola fa da sfondo: non copre mai la stanza ricostruita (dall'interno di una scatola
    // ogni direzione incontra una sola parete, quindi non serve la profondità)
    const front = mat.clone(), blur = this.blurMaterial!.clone();
    for (const m of [front, backMat, blur]) m.depthWrite = false;
    this.boxMats = [[front, mat], [blur, this.blurMaterial!]];
    const mesh = new THREE.Mesh(g, [front, backMat, blur]);
    mesh.renderOrder = -1;
    mesh.name = 'scatola';
    mesh.castShadow = true; mesh.receiveShadow = true;
    mesh.userData.backMat = backMat;
    return mesh;
  }

  // ---------------- stato -> scena ----------------
  apply(s: SceneSnapshot) {
    const prev = this.snapshot;
    this.snapshot = s;
    if (!prev || prev.cam !== s.cam) { this.updateLens(); this.updateExposure(); }
    if (!prev || prev.lights !== s.lights || prev.sun !== s.sun || prev.props !== s.props) this.syncLights(s.lights, s.sun);
    if (!prev || prev.sun !== s.sun || (this.built && prev.lights !== s.lights && this.windowGain(prev.lights) !== this.windowGain(s.lights))) this.syncSun(s.sun);
    if (!prev || prev.people !== s.people) this.syncPeople(s.people);
    if (!prev || prev.props !== s.props) this.syncProps(s.props);
    if (!prev || prev.props !== s.props || prev.lights !== s.lights) this.glowFrames(this.resolveLights(s.lights));
    if (s.room && (!prev || prev.room !== s.room || !this.built)) { this.loadRoom(s.room, false); this.updateSelBox(); }
    if (!prev || prev.furniture !== s.furniture || prev.room !== s.room) this.syncFurniture(s.furniture || []);
    if (!prev || prev.lights !== s.lights) this.updateGlow();
    if (!prev || prev.lights !== s.lights || prev.ambient !== s.ambient || prev.sun !== s.sun) this.updateEmissive();
    this.updateIndirect();
    this.syncPropLights();
    this.quadMat.uniforms.falseColor.value = s.cam.falseColor ? 1 : 0;
    this.quadMat.uniforms.look.value = Math.max(0, LOOKS.findIndex((l) => l.id === (s.cam.look || 'neutro')));
    this.dirty = true;
  }

  updateExposure() {
    const c = this.cam;
    if (!c) return;
    this.exposure = exposureFromEV100(ev100(c.fStop, c.shutter, c.iso));
    this.quadMat.uniforms.exposure.value = this.exposure;
    RIG_METAL.emissiveIntensity = 1.2 / Math.max(1e-6, this.exposure);
    // la profondità di campo si calcola dopo (uguale in anteprima e nello scatto)
    this.camera.fStop = 1e9;
  }

  skyLux() {
    return this.snapshot ? (this.snapshot.sun.enabled ? sunSky(this.snapshot.sun).skyLux : 0) : 10000;
  }

  // una luce che punta attraverso un telaio di diffusione diventa una sorgente grande e morbida
  // grande quanto il telaio (con la parte di flusso che lo colpisce, meno l'assorbimento del telo)
  diffused(L: LightState, props: PropState[]): LightState | null {
    if (L.origin === 'finestra' || L.attached) return null;
    const pos = new THREE.Vector3(...L.position), tgt = new THREE.Vector3(...L.target);
    const reach = pos.distanceTo(tgt);
    if (reach < 1e-3) return null;
    const dir = tgt.clone().sub(pos).normalize();
    const fx = fixtureById(L.fixtureId);
    let best: { t: number; L: LightState } | null = null;
    for (const p of props) {
      if (p.kind !== 'diffusore') continue;
      const rot = new THREE.Euler(THREE.MathUtils.degToRad(p.tilt), THREE.MathUtils.degToRad(p.rotationY), 0, 'YXZ');
      const n = new THREE.Vector3(0, 0, 1).applyEuler(rot), right = new THREE.Vector3(1, 0, 0).applyEuler(rot), up = new THREE.Vector3(0, 1, 0).applyEuler(rot);
      const c = new THREE.Vector3(...p.position);
      const den = dir.dot(n);
      if (Math.abs(den) < 0.05) continue;
      const t = c.clone().sub(pos).dot(n) / den;
      if (t < 0.05 || t > reach + 1) continue;
      const h = pos.clone().addScaledVector(dir, t).sub(c);
      const [w, hh] = p.size;
      if (Math.abs(h.dot(right)) > w * 0.65 || Math.abs(h.dot(up)) > hh * 0.65) continue;
      if (best && best.t < t) continue;
      const omega = Math.min(2 * Math.PI, (w * hh * Math.abs(den)) / (t * t));
      let frac: number;
      if (fx.kind === 'spot') { const { field } = spotAngles(L); frac = omega / (2 * Math.PI * (1 - Math.cos(THREE.MathUtils.degToRad(Math.min(170, field)) / 2))); }
      else if (fx.kind === 'area') frac = omega / Math.PI;
      else frac = omega / (4 * Math.PI);
      const out = den > 0 ? n : n.clone().negate();
      const ctr = c.clone().addScaledVector(out, 0.03);
      best = { t, L: {
        ...L, fixtureId: 'panel-120x60', position: ctr.toArray() as any, target: ctr.clone().addScaledVector(out, 2).toArray() as any,
        size: [w, hh], softness: 0, diffusion: 'none', virtualLm: effectiveLumens(L, 0) * Math.min(1, frac) * 0.7,
      } };
      (best.L as any).frameId = p.id;
    }
    return best?.L || null;
  }

  resolveLights(lights: LightState[]) {
    const props = this.snapshot?.props || [];
    if (!props.some((p) => p.kind === 'diffusore')) return lights;
    return lights.map((L) => this.diffused(L, props) || L);
  }

  // anteprima: il pannello bianco rimbalza la luce che lo colpisce, il pannello nero toglie il
  // riempimento della stanza dal suo lato (nello scatto lo fa da solo il path tracing)
  propLights = new Map<string, THREE.SpotLight>();
  syncPropLights() {
    const want = new Set<string>();
    const s = this.snapshot;
    if (s) for (const p of s.props) {
      if (p.kind !== 'bianco' && p.kind !== 'nero') continue;
      const rot = new THREE.Euler(THREE.MathUtils.degToRad(p.tilt), THREE.MathUtils.degToRad(p.rotationY), 0, 'YXZ');
      const n = new THREE.Vector3(0, 0, 1).applyEuler(rot);
      const c = new THREE.Vector3(...p.position);
      const A = p.size[0] * p.size[1];
      for (const side of [1, -1]) {
        const nn = n.clone().multiplyScalar(side);
        let I = 0;
        if (p.kind === 'bianco') {
          // luce che arriva su questa faccia (senza il riempimento stimato), riflessa all'85%
          const r = this.readingAt(c.clone().addScaledVector(nn, 0.02), nn);
          const E = r ? Math.max(0, r.lux - this.ambient.intensity) : 0;
          I = (0.85 * E * A) / Math.PI;
        } else {
          // superficie nera: dal suo lato manca la luce che la stanza rimbalzerebbe
          I = -(this.ambient.intensity / Math.PI) * A * 0.9;
        }
        if (Math.abs(I) < 1e-3) continue;
        const key = `${p.id}:${side}`;
        want.add(key);
        let l = this.propLights.get(key);
        if (!l) {
          l = new THREE.SpotLight();
          l.angle = THREE.MathUtils.degToRad(84); l.penumbra = 1; l.decay = 2; l.distance = 0;
          l.castShadow = true;
          l.shadow.mapSize.set(512, 512); l.shadow.bias = -0.0006; l.shadow.normalBias = 0.02;
          l.shadow.camera.near = 0.08; l.shadow.radius = 6; (l.shadow.camera as THREE.PerspectiveCamera).fov = 170;
          this.rasterLights.add(l, l.target);
          this.propLights.set(key, l);
        }
        l.color.setRGB(1, 1, 1);
        l.intensity = I;
        l.position.copy(c).addScaledVector(nn, 0.04);
        l.target.position.copy(c).addScaledVector(nn, 2);
        l.target.updateMatrixWorld();
      }
    }
    for (const [k, l] of this.propLights) if (!want.has(k)) { this.rasterLights.remove(l, l.target); l.shadow.map?.dispose(); l.dispose(); this.propLights.delete(k); }
    this.dirty = true;
  }

  // il telo del telaio si illumina (solo in anteprima: nello scatto la luce è la sorgente stessa)
  glowFrames(lights: LightState[]) {
    const lum = new Map<string, number>();
    for (const L of lights) {
      const id = (L as any).frameId;
      if (!id || !L.on) continue;
      lum.set(id, (lum.get(id) || 0) + effectiveLumens(L, 0) / (Math.PI * L.size[0] * L.size[1]));
    }
    for (const [id, o] of this.props) {
      if (o.state.kind !== 'diffusore') continue;
      const m = (o.obj.getObjectByName('pannello') as THREE.Mesh).material as THREE.MeshStandardMaterial;
      const v = lum.get(id) || 0;
      m.emissive.setRGB(1, 1, 1);
      m.emissiveIntensity = v;
      m.userData.glow = v;
    }
  }

  // lampioni della città: si accendono quando fa buio (luce vera, anche nell'esposimetro e nello scatto)
  sceneryLightsFor(sun: SunState): LightState[] {
    const lamps = this.outdoor?.lamps || [];
    if (!lamps.length || this.nightFactor(sun) < 0.3) return [];
    return lamps.map((l, i) => ({
      id: `lampione${i}`, name: 'Lampione', fixtureId: 'fresnel-led-60', position: l.pos, target: l.target, stops: 0, kelvin: 3000, gel: 'none', diffusion: 'none',
      beam: 75, softness: 1, size: [0.3, 0.3], barnDoors: { top: 0, bottom: 0, left: 0, right: 0 }, on: true, origin: 'aggiunta',
    }));
  }

  nightFactor(sun: SunState) {
    const { elevation } = sunDirection(sun);
    return !sun.enabled ? 1 : 1 - THREE.MathUtils.smoothstep(elevation, -4, 3);
  }

  syncLights(rawLights: LightState[], sun: SunState) {
    this.sceneryLights = this.sceneryLightsFor(sun);
    const lights = [...this.resolveLights(rawLights), ...this.sceneryLights];
    this.rigs.group.visible = !!this.built;
    if (this.built) { const b = this.built; this.rigs.floorY = this.bounds.min[1]; this.rigs.groundAt = b.outdoor ? (x, z) => terrainHeight(b, x, z) : null; this.rigs.sync(rawLights); }
    this.glowFrames(lights);
    const skyLux = sun.enabled ? sunSky(sun).skyLux : 0;
    const skyK = sunSky(sun).skyK;
    const ids = new Set(lights.map((l) => l.id));
    for (const [id, o] of this.lightObjs) if (!ids.has(id)) { this.removeLightObj(o); this.lightObjs.delete(id); }
    let shadowBudget = 10;
    for (const L of lights) {
      let o = this.lightObjs.get(L.id);
      const fx = fixtureById(L.fixtureId);
      const wantKind = L.origin === 'finestra' ? 'area' : fx.kind;
      const kindOf = (l: THREE.Light) => ((l as any).isPointLight ? 'point' : 'spot');
      const needKind = wantKind === 'point' ? 'point' : 'spot';
      if (o && kindOf(o.raster) !== needKind) { this.removeLightObj(o); this.lightObjs.delete(L.id); o = undefined; }
      if (!o) {
        const target = new THREE.Object3D();
        const raster = needKind === 'point' ? new THREE.PointLight() : new THREE.SpotLight();
        raster.castShadow = true;
        (raster as any).shadow.mapSize.set(1024, 1024);
        (raster as any).shadow.bias = -0.0006;
        (raster as any).shadow.normalBias = 0.02;
        (raster as any).shadow.camera.near = 0.05;
        if ((raster as any).isSpotLight) (raster as THREE.SpotLight).target = target;
        this.rasterLights.add(raster, target);
        o = { state: L, raster, target, doors: null };
        this.lightObjs.set(L.id, o);
      }
      o.state = L;
      const r = o.raster as any;
      r.position.set(...L.position);
      o.target.position.set(...L.target);
      o.target.updateMatrixWorld();
      const kelvin = L.origin === 'finestra' ? skyK : L.kelvin;
      r.color.copy(lightColor(kelvin, L.gel));
      const lm = L.on ? effectiveLumens(L, skyLux) : 0;
      r.visible = L.on && lm > 0;
      r.castShadow = r.visible && shadowBudget-- > 0;
      // le luci lette stanno dentro la forma della loro lampada (paralume, globo): senza un
      // margine la lampada stessa proietta raggi d'ombra su soffitto e pareti
      const nearShadow = L.origin === 'letta' ? 0.35 : 0.05;
      if (r.shadow.camera.near !== nearShadow) { r.shadow.camera.near = nearShadow; r.shadow.camera.updateProjectionMatrix(); }
      if (wantKind === 'point') {
        r.intensity = lm / (4 * Math.PI);
        r.decay = 2; r.distance = 0;
        r.shadow.radius = 2 + L.softness * 8 + diffusionById(L.diffusion).spread * 8;
      } else if (wantKind === 'area') {
        // emettitore lambertiano approssimato con uno spot morbido
        r.intensity = lm / Math.PI;
        r.angle = THREE.MathUtils.degToRad(84);
        r.penumbra = 1;
        r.decay = 2; r.distance = 0;
        const sz = Math.max(L.size[0], L.size[1]) * (1 + L.softness);
        r.shadow.radius = 3 + sz * 10;
        r.shadow.camera.fov = 170;
      } else {
        const { beam, field } = spotAngles(L);
        r.intensity = spotCandela(lm, beam);
        r.angle = THREE.MathUtils.degToRad(Math.min(170, field) / 2);
        r.penumbra = Math.min(1, Math.max(0.05, 1 - beam / field));
        r.decay = 2; r.distance = 0;
        r.shadow.radius = 1 + L.softness * 6 + diffusionById(L.diffusion).spread * 10;
      }
      // bandiere (alette) per gli spot
      const bd = L.barnDoors;
      const hasDoors = wantKind === 'spot' && (bd.top || bd.bottom || bd.left || bd.right);
      if (hasDoors) {
        if (!o.doors) { o.doors = makeDoors(); o.doors.traverse((q) => q.layers.enable(1)); this.scene.add(o.doors); }
        updateDoors(o.doors, L);
      } else if (o.doors) { this.scene.remove(o.doors); o.doors = null; }
    }
  }

  removeLightObj(o: LightObj) {
    this.rasterLights.remove(o.raster, o.target);
    (o.raster as any).shadow?.map?.dispose?.();
    o.raster.dispose?.();
    if (o.doors) this.scene.remove(o.doors);
  }

  // stanza costruita: il cursore della luce dalle finestre fa da filtro ND su tutte le finestre
  // (sole e cielo insieme, uguale in anteprima e nello scatto)
  windowGain(lights?: LightState[]) {
    if (!this.built) return 1;
    const ws = (lights || this.snapshot?.lights || []).filter((L) => L.origin === 'finestra');
    if (!ws.length) return 1;
    const on = ws.filter((L) => L.on);
    if (!on.length) return 0;
    return Math.pow(2, Math.max(...on.map((L) => L.stops)));
  }

  syncSun(s: SunState) {
    const { dir, elevation } = sunDirection(s);
    const sk = sunSky(s);
    const gain = this.windowGain();
    const on = s.enabled && elevation > 0 && sk.sunLux > 0 && (!!this.built?.outdoor || this.windowList().length > 0) && gain > 0;
    this.sun.visible = on;
    this.sun.intensity = on ? sk.sunLux * gain : 0;
    this.sun.color.copy(lightColor(sk.sunK, 'none'));
    const bb = this.bounds;
    const c = new THREE.Vector3((bb.min[0] + bb.max[0]) / 2, 1.2, (bb.min[2] + bb.max[2]) / 2);
    const sc = this.sun.shadow.camera as THREE.OrthographicCamera;
    this.sun.position.copy(c).addScaledVector(dir, sc.far / 2);
    this.sun.target.position.copy(c);
    this.sun.target.updateMatrixWorld();
    // vetri: luminosità della vista esterna segue il cielo
    const f = this.skyCal > 0 ? Math.min(8, (s.enabled ? sk.skyLux : 0) / this.skyCal) : 1;
    for (const p of this.panes) {
      (p.mesh.material as THREE.MeshPhysicalMaterial).emissiveIntensity = this.K * Math.max(0.002, f);
    }
    this.hemi.visible = false;
    // stanza costruita: cielo e terreno fuori dalle finestre
    if (this.built) {
      const skyLux = (s.enabled ? sk.skyLux : 0.3) * gain;
      const groundLux = (on ? sk.sunLux * gain * Math.max(0, Math.sin(THREE.MathUtils.degToRad(elevation))) : 0) + skyLux;
      const skyCol = lightColor(sk.skyK, 'none');
      // three converte lo sfondo equirettangolare in una cubemap e la tiene in cache per texture
      // (senza guardare la versione): liberarla fa ricostruire lo sfondo col cielo nuovo
      if (this.skyTex) this.skyTex.dispose();
      this.skyTex = skyTexture(skyLux / Math.PI, skyCol, (0.18 * groundLux) / Math.PI, this.skyTex || undefined);
      this.scene.background = this.skyTex;
      this.scene.backgroundIntensity = 1;
      if (this.outdoor) {
        // cielo dell'anteprima: emisfero col colore del cielo sopra e la luce del terreno sotto
        // (in alto: 0,8 × cielo, come la mappa dello scatto, ridotto da quanto cielo coprono i palazzi)
        const up = Math.max(0, Math.sin(THREE.MathUtils.degToRad(elevation)));
        const top = 0.8 * skyLux * this.skyView;
        const bottom = this.outdoor.groundRho * ((on ? this.sun.intensity * up * 0.85 : 0) + top);
        this.hemi.visible = true;
        this.hemi.intensity = 1;
        this.hemi.color.copy(skyCol).multiplyScalar(top);
        this.hemi.groundColor.setRGB(1, 0.92, 0.8).multiplyScalar(bottom);
        this.outdoor.setNight(this.nightFactor(s));
        if (this.outdoor.water) {
          // riflessi del cielo sul mare in anteprima (nello scatto li calcola il path tracing)
          this.waterEnv?.dispose();
          this.waterEnv = skyTexture(skyLux / Math.PI, skyCol, (0.18 * groundLux) / Math.PI);
          this.outdoor.water.envMap = this.waterEnv;
          this.outdoor.water.needsUpdate = true;
        }
      } else this.hemi.visible = false;
    } else if (this.scene.background === this.skyTex) {
      this.scene.background = new THREE.Color(0x050506);
    }
    this.dirty = true;
  }

  syncPeople(list: PersonState[]) {
    this.lastPeople = list;
    const ids = new Set(list.map((p) => p.id));
    for (const [id, o] of this.people) if (!ids.has(id)) { this.scene.remove(o.obj); this.people.delete(id); }
    for (const p of list) {
      const o = this.people.get(p.id);
      if (!o || o.state.skin !== p.skin) {
        if (o) this.scene.remove(o.obj);
        const obj = buildMannequin(p);
        obj.traverse((o) => o.layers.enable(1));
        this.scene.add(obj);
        this.people.set(p.id, { state: p, obj });
      } else {
        o.state = p;
        applyPose(o.obj, p);
      }
      // i piedi poggiano sul pavimento letto dalla foto (che può non stare esattamente a quota 0)
      const obj = this.people.get(p.id)!.obj;
      obj.position.y = p.position[1] + this.groundAt(p.position[0], p.position[2]);
      if (!poseFigure(obj, p)) {
        // la figura arriva poco dopo: intanto si vede il manichino
        const model = figureModel(p);
        if (!this.figureWait.has(model)) {
          this.figureWait.add(model);
          loadFigure(model).then((t) => { if (t && !this.disposed) { this.syncPeople(this.lastPeople); this.dirty = true; } });
        }
      }
    }
  }
  lastPeople: PersonState[] = [];
  figureWait = new Set<string>();

  groundAt(x: number, z: number) {
    if (this.built) return groundHeight(this.built, x, z);
    // quota del pavimento letto attorno ai piedi (mediana su una piccola griglia)
    const ys: number[] = [];
    const rc = new THREE.Raycaster();
    rc.far = 2.2;
    for (const dx of [-0.3, 0, 0.3]) for (const dz of [-0.3, 0, 0.3]) {
      rc.set(new THREE.Vector3(x + dx, 1.4, z + dz), new THREE.Vector3(0, -1, 0));
      for (const h of rc.intersectObjects(this.surfaces, false)) {
        if (h.object.name === 'scatola') break;
        const n = h.face?.normal;
        if (h.point.y < 0.5 && h.point.y > -0.4 && (!n || Math.abs(n.y) > 0.5)) { ys.push(h.point.y); break; }
      }
    }
    if (!ys.length) return 0;
    ys.sort((p, q) => p - q);
    return ys[Math.floor(ys.length / 2)];
  }


  syncProps(list: PropState[]) {
    const ids = new Set(list.map((p) => p.id));
    for (const [id, o] of this.props) if (!ids.has(id)) { this.scene.remove(o.obj); this.props.delete(id); }
    for (const p of list) {
      let o = this.props.get(p.id);
      if (!o || o.state.kind !== p.kind) {
        if (o) this.scene.remove(o.obj);
        o = { state: p, obj: buildProp(p) };
        o.obj.traverse((q) => q.layers.enable(1));
        this.scene.add(o.obj);
        this.props.set(p.id, o);
      }
      o.state = p;
      const panel = o.obj.getObjectByName('pannello')!;
      panel.scale.set(p.size[0], p.size[1], 1);
      panel.rotation.set(THREE.MathUtils.degToRad(p.tilt), 0, 0);
      const pole = o.obj.getObjectByName('palo')!;
      pole.scale.set(1, Math.max(0.01, p.position[1]), 1);
      pole.position.set(0, -p.position[1] / 2, 0);
      o.obj.position.set(...p.position);
      o.obj.rotation.set(0, THREE.MathUtils.degToRad(p.rotationY), 0);
    }
  }

  // emissivo: luce residua della foto + sorgenti lette accese
  updateEmissive() {
    if (!this.recon || !this.emissiveCanvas || !this.photoLin || !this.snapshot) return;
    const s = this.snapshot;
    const amb = s.ambient;
    const N = this.emW * this.emH;
    const gains: { m: Float32Array; g: number }[] = [];
    for (const L of s.lights) {
      const m = this.maskLin.get(L.id);
      if (!m || L.origin === 'finestra') continue;
      const g = L.on ? Math.min(1.6, Math.pow(2, L.stops)) : 0.0;
      gains.push({ m, g });
    }
    const ctx = this.emissiveCanvas.getContext('2d', { willReadFrequently: true })!;
    const img = ctx.createImageData(this.emW, this.emH);
    const d = img.data;
    const pl = this.photoLin;
    for (let i = 0; i < N; i++) {
      let f = amb;
      for (const { m, g } of gains) { const w = m[i]; if (w > 0) f = f * (1 - w) + w * g; }
      for (let c = 0; c < 3; c++) d[i * 4 + c] = Math.round(linToSrgb(Math.min(1, pl[i * 3 + c] * f)) * 255);
      d[i * 4 + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    if (this.emissiveTex) this.emissiveTex.needsUpdate = true;
    if (this.material) this.material.emissiveIntensity = this.K;
    if (this.blurEmissive && this.blurEmissiveTex && this.blurMaterial) {
      const b = blurCanvas(this.emissiveCanvas, 48);
      const bctx = this.blurEmissive.getContext('2d')!;
      bctx.clearRect(0, 0, b.width, b.height);
      bctx.drawImage(b, 0, 0);
      this.blurEmissiveTex.needsUpdate = true;
      this.blurMaterial.emissiveIntensity = this.K;
    }
    // foto in più: la loro luce, riportata all'esposizione della prima foto
    for (const x of this.extraMats) x.mat.emissiveIntensity = this.K * amb * x.gain;
    this.syncBox();
    const box = this.room.getObjectByName('scatola') as THREE.Mesh;
    if (box) {
      const bm = box.userData.backMat as THREE.MeshStandardMaterial;
      bm.emissiveIntensity = this.K * amb * 0.35;
    }
  }

  // luce indiretta stimata (sfera integratrice) per l'anteprima
  updateIndirect() {
    if ((!this.recon && !this.built) || !this.snapshot) return;
    // esterni: niente stanza che rimbalza la luce; il cielo e il terreno li dà l'emisfero
    if (this.outdoor) { this.ambient.intensity = 0; return; }
    const s = this.snapshot;
    const skyLux = s.sun.enabled ? sunSky(s.sun).skyLux : 0;
    let flux = 0;
    for (const L of s.lights) if (L.on) flux += effectiveLumens(L, skyLux) * (fixtureById(L.fixtureId).kind === 'spot' && L.origin !== 'finestra' ? 0.7 : 1);
    if (this.sun.visible) {
      const { dir } = sunDirection(s.sun);
      for (const w of this.windowList()) flux += this.sun.intensity * w.width * w.height * Math.max(0, -dir.dot(new THREE.Vector3(...w.normal))) * 0.85;
    }
    const [x0, y0, z0] = this.bounds.min, [x1, y1, z1] = this.bounds.max;
    const W = x1 - x0, H = y1 - y0, D = (this.built ? z1 : Math.min(z1, 0.5)) - z0;
    const A = 2 * (W * H + W * D + H * D);
    const rho = this.built ? builtReflectance(this.built) : 0.4;
    const E = (flux * rho) / (A * (1 - rho));
    // stanza costruita: tarata sullo scatto in path tracing (la luce rimbalzata è meno di una sfera ideale
    // e prende il colore del pavimento)
    this.ambient.intensity = E * (this.built ? 0.45 : 0.8);
    if (this.built) this.ambient.color.copy(FLOOR_TINT[this.built.floor] || new THREE.Color(1, 1, 1));
    else this.ambient.color.setRGB(1, 1, 1);
  }

  // ---------------- calibrazione dell'esposizione sulla foto ----------------
  calibrate(): { iso: number; fStop: number; shutter: number } {
    if (!this.recon || !this.material || !this.snapshot) return { iso: 800, fStop: 2.8, shutter: 1 / 50 };
    const w = 160, h = Math.round(160 / this.camera.aspect) || 90;
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType });
    const prevK = this.material.emissiveIntensity;
    this.material.emissiveIntensity = 0;
    const prevEx = this.extraMats.map((x) => x.mat.emissiveIntensity);
    this.extraMats.forEach((x) => (x.mat.emissiveIntensity = 0));
    this.syncBox();
    const panesVis = this.panes.map((p) => p.mesh.visible);
    this.panes.forEach((p) => (p.mesh.visible = false));
    this.renderer.setRenderTarget(rt);
    this.renderer.render(this.scene, this.camera);
    const buf = new Float32Array(w * h * 4);
    this.renderer.readRenderTargetPixels(rt, 0, 0, w, h, buf);
    this.renderer.setRenderTarget(null);
    rt.dispose();
    this.panes.forEach((p, i) => (p.mesh.visible = panesVis[i]));
    this.material.emissiveIntensity = prevK;
    this.extraMats.forEach((x, i) => (x.mat.emissiveIntensity = prevEx[i]));
    this.syncBox();
    // media robusta (escludo le sorgenti molto brillanti)
    const lums: number[] = [];
    for (let i = 0; i < w * h; i++) lums.push(0.2126 * buf[i * 4] + 0.7152 * buf[i * 4 + 1] + 0.0722 * buf[i * 4 + 2]);
    lums.sort((a, b) => a - b);
    const cut = lums.slice(0, Math.floor(lums.length * 0.97));
    const M = cut.reduce((a, b) => a + b, 0) / Math.max(1, cut.length);
    const P = Math.max(0.01, this.recon.photoMeanLum);
    const amb = this.snapshot.ambient;
    let e = M > 1e-6 ? ((1 - amb) * P) / M : 1 / 60;
    if (!isFinite(e) || e <= 0) e = 1 / 60;
    // impostazioni camera: diaframma 2.8, otturatore 1/50, ISO di conseguenza
    const shutter = 1 / 50;
    let fStop = 2.8;
    let ev = Math.log2(1 / (1.2 * e));
    let iso = (100 * (fStop * fStop) / shutter) / Math.pow(2, ev);
    if (iso > 12800) { fStop = FSTOPS.filter((f) => f >= 1.4).find((f) => (100 * f * f / shutter) / Math.pow(2, ev) <= 12800) || 1.4; iso = (100 * fStop * fStop / shutter) / Math.pow(2, ev); }
    if (iso < 100) { fStop = FSTOPS.find((f) => (100 * f * f / shutter) / Math.pow(2, ev) >= 100) || 22; iso = (100 * fStop * fStop / shutter) / Math.pow(2, ev); }
    const isoSnap = ISO_VALUES.reduce((a, b) => (Math.abs(Math.log2(b / iso)) < Math.abs(Math.log2(a / iso)) ? b : a));
    const eActual = exposureFromEV100(ev100(fStop, shutter, isoSnap));
    this.K = 1 / eActual;
    this.skyCal = this.snapshot.sun.enabled ? sunSky(this.snapshot.sun).skyLux : 10000;
    return { iso: isoSnap, fStop, shutter };
  }

  // luce sul volto della persona più vicina al centro dell'inquadratura (lato più illuminato verso la camera)
  faceLux() {
    let best = 0, bestD = Infinity;
    const W = this.container.clientWidth, H = this.container.clientHeight;
    for (const o of this.people.values()) {
      const j = (o.obj.userData.joints as Record<string, THREE.Object3D>)?.head;
      if (!j) continue;
      const c = j.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 0.08, 0));
      const pr = this.project(c);
      if (pr.behind || pr.x < 0 || pr.y < 0 || pr.x > W || pr.y > H) continue;
      const d = Math.hypot(pr.x - W / 2, pr.y - H / 2);
      if (d > bestD) continue;
      const toCam = this.camera.position.clone().sub(c).setY(0).normalize();
      let lux = 0;
      for (const a of [-50, -25, 0, 25, 50]) {
        const n = toCam.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), THREE.MathUtils.degToRad(a));
        const r = this.readingAt(c.clone().addScaledVector(n, 0.13), n);
        if (r) lux = Math.max(lux, r.lux);
      }
      best = lux; bestD = d;
    }
    return best;
  }

  // rapporto di contrasto sul volto: lato più illuminato contro lato in ombra (guance, attorno alla direzione dello sguardo)
  faceContrast(personId: string) {
    const o = this.people.get(personId);
    const j = (o?.obj.userData.joints as Record<string, THREE.Object3D>)?.head;
    if (!o || !j || !this.snapshot) return null;
    o.obj.updateMatrixWorld(true);
    const c = j.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 0.08, 0));
    const fwd = new THREE.Vector3(0, 0, 1).applyQuaternion(o.obj.getWorldQuaternion(new THREE.Quaternion())).setY(0).normalize();
    const lux = [-75, -40, 0, 40, 75].map((a) => {
      const n = fwd.clone().applyAxisAngle(new THREE.Vector3(0, 1, 0), THREE.MathUtils.degToRad(a));
      return this.readingAt(c.clone().addScaledVector(n, 0.12), n)?.lux || 0;
    });
    const key = Math.max(...lux), fill = Math.max(0.01, Math.min(lux[0], lux[4]));
    if (key < 0.5) return null;
    return { key, fill, ratio: key / fill, stops: Math.log2(key / fill), keySide: lux[0] > lux[4] ? 1 : -1 };
  }

  // esposizione automatica per l'interno (le finestre, molto più chiare, non contano)
  autoExposure(): { iso: number; fStop: number; shutter: number } | null {
    if (!this.snapshot) return null;
    const w = 160, h = Math.max(2, Math.round(160 / this.camera.aspect));
    const rt = new THREE.WebGLRenderTarget(w, h, { type: THREE.FloatType });
    const sel = this.selBox.visible;
    this.selBox.visible = false;
    this.camera.updateMatrixWorld();
    this.renderer.setRenderTarget(rt);
    this.renderer.render(this.scene, this.camera);
    const buf = new Float32Array(w * h * 4);
    this.renderer.readRenderTargetPixels(rt, 0, 0, w, h, buf);
    this.renderer.setRenderTarget(null);
    rt.dispose();
    this.selBox.visible = sel;
    const lums: number[] = [];
    for (let i = 0; i < w * h; i++) lums.push(0.2126 * buf[i * 4] + 0.7152 * buf[i * 4 + 1] + 0.0722 * buf[i * 4 + 2]);
    lums.sort((a, b) => a - b);
    const cut = lums.slice(Math.floor(lums.length * 0.05), Math.floor(lums.length * 0.85));
    const M = cut.reduce((a, b) => a + b, 0) / Math.max(1, cut.length);
    if (!(M > 1e-7)) return null;
    this.dirty = true;
    // con una persona in quadro si espone per il volto (cartoncino grigio dal lato della chiave)
    const face = this.built ? this.faceLux() : 0;
    // esterni di notte: si espone per una notte (volto 1,5 stop sotto il grigio medio, il buio resta buio)
    // (senza volto in quadro: 2,5 stop sotto la media, che di notte è fatta di lampioni e vetrine)
    const night = this.outdoor ? this.nightFactor(this.snapshot.sun) : 0;
    const eMean = Math.pow(2, -2.5 * night) * 0.2 / M;
    // di notte il volto non deve far bruciare lampioni e vetrine: mai più chiaro della media
    if (face > 0.5) return this.settingsFor(night > 0.5 ? Math.min(eMean, Math.pow(2, -1.5 * night) * 1.3 * Math.PI / face) : Math.pow(2, -1.5 * night) * 1.3 * Math.PI / face);
    return this.settingsFor(eMean);
  }

  settingsFor(e: number) {
    const shutter = 1 / 50;
    let fStop = 2.8;
    const ev = Math.log2(1 / (1.2 * e));
    let iso = (100 * (fStop * fStop) / shutter) / Math.pow(2, ev);
    if (iso > 12800) { fStop = FSTOPS.filter((f) => f >= 1.4).find((f) => (100 * f * f / shutter) / Math.pow(2, ev) <= 12800) || 1.4; iso = (100 * fStop * fStop / shutter) / Math.pow(2, ev); }
    if (iso < 100) { fStop = FSTOPS.find((f) => (100 * f * f / shutter) / Math.pow(2, ev) >= 100) || 22; iso = (100 * fStop * fStop / shutter) / Math.pow(2, ev); }
    const isoSnap = ISO_VALUES.reduce((a, b) => (Math.abs(Math.log2(b / iso)) < Math.abs(Math.log2(a / iso)) ? b : a));
    return { iso: isoSnap, fStop, shutter };
  }

  // ---------------- vista ----------------
  resetView() {
    if (!this.homePose) return;
    this.camera.position.copy(this.homePose.pos);
    this.camera.quaternion.copy(this.homePose.quat);
    const e = new THREE.Euler().setFromQuaternion(this.camera.quaternion, 'YXZ');
    this.yaw = e.y; this.pitch = e.x; this.homeRoll = e.z;
    // telefono in verticale: l'inquadratura alta mostrerebbe soprattutto il soffitto, si abbassa un poco lo sguardo
    if (this.container.clientHeight > this.container.clientWidth * 1.2) this.pitch -= 0.24;
    this.applyLook();
    this.dirty = true;
  }

  // vista iniziale scelta dal modello di partenza
  setHome(pos: THREE.Vector3, target: THREE.Vector3) {
    const d = target.clone().sub(pos);
    this.homePose = { pos: pos.clone(), quat: new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.atan2(d.y, Math.hypot(d.x, d.z)), Math.atan2(-d.x, -d.z), 0, 'YXZ')), fov: 50 };
  }

  // guarda verso un punto da una posizione (vista dalla luce, viste rapide)
  lookFrom(pos: THREE.Vector3, target: THREE.Vector3) {
    this.camera.position.copy(pos);
    const d = target.clone().sub(pos).normalize();
    this.yaw = Math.atan2(-d.x, -d.z);
    this.pitch = Math.asin(Math.max(-1, Math.min(1, d.y)));
    this.homeRoll = 0;
    this.applyLook();
    this.dirty = true;
  }

  // dalla luce: la camera al posto dell'apparecchio, puntata dove punta lui
  viewFromLight(L: LightState) {
    const p = new THREE.Vector3(...L.position), t = new THREE.Vector3(...L.target);
    if (t.distanceTo(p) < 0.05) t.copy(p).add(new THREE.Vector3(0, 0, -1));
    this.lookFrom(p.clone().addScaledVector(t.clone().sub(p).normalize(), 0.12), t);
  }

  // viste rapide: pianta dall'alto, viso di una persona
  topView() {
    const { min, max } = this.bounds;
    const cx = (min[0] + max[0]) / 2, cz = (min[2] + max[2]) / 2;
    const half = THREE.MathUtils.degToRad(this.camera.fov) / 2;
    const span = Math.max(max[2] - min[2], (max[0] - min[0]) / Math.max(0.3, this.camera.aspect)) + 1;
    const h = Math.min(max[1] + 8.5, span / 2 / Math.tan(half));
    const pitch = 1.45;
    this.lookFrom(new THREE.Vector3(cx, h, cz + h / Math.tan(pitch)), new THREE.Vector3(cx, 0, cz));
  }

  faceView(personId: string) {
    const o = this.people.get(personId);
    const head = this.jointWorld(personId, 'head');
    if (!o || !head) return false;
    const c = head.add(new THREE.Vector3(0, 0.06, 0));
    const fwd = new THREE.Vector3(0, 0, 1).applyQuaternion(o.obj.getWorldQuaternion(new THREE.Quaternion())).setY(0).normalize();
    this.lookFrom(c.clone().addScaledVector(fwd, 1.1), c);
    return true;
  }

  // a che ora il sole entra dalla finestra e arriva sul viso (nel giorno, stagione e meteo scelti)
  sunOnFace(personId: string, sun: SunState) {
    const o = this.people.get(personId);
    const head = this.jointWorld(personId, 'head');
    if (!o || !head) return null;
    const c = head.add(new THREE.Vector3(0, 0.06, 0));
    const fwd = new THREE.Vector3(0, 0, 1).applyQuaternion(o.obj.getWorldQuaternion(new THREE.Quaternion())).setY(0).normalize();
    const occ = [...this.surfaces, ...this.furnitureObjects(), ...[...this.people.values()].map((x) => x.obj), ...[...this.props.values()].map((x) => x.obj)];
    const rc = new THREE.Raycaster(); (rc as any).firstHitOnly = true; rc.far = 60;
    const hits: { h: number; s: number }[] = [];
    for (let h = 4; h <= 21; h += 1 / 12) {
      const { dir, elevation } = sunDirection({ ...sun, hour: h });
      if (elevation <= 1) continue;
      const front = new THREE.Vector3(dir.x, 0, dir.z).normalize().dot(fwd);
      if (front < 0.15) continue;
      rc.set(c.clone().addScaledVector(dir, 0.16), dir);
      if (rc.intersectObjects(occ, true).filter((x) => (x.object as any).visible !== false).length) continue;
      hits.push({ h, s: front * Math.min(1, Math.cos(THREE.MathUtils.degToRad(elevation)) + 0.2) });
    }
    if (!hits.length) return null;
    const best = hits.reduce((a, b) => (b.s > a.s ? b : a));
    // il tratto continuo attorno all'ora migliore
    let from = best.h, to = best.h;
    const has = (h: number) => hits.some((x) => Math.abs(x.h - h) < 1 / 24);
    while (has(from - 1 / 12)) from -= 1 / 12;
    while (has(to + 1 / 12)) to += 1 / 12;
    return { best: best.h, from, to };
  }

  applyLook() {
    this.pitch = Math.max(-1.45, Math.min(1.45, this.pitch));
    this.clampCamera();
    // la foto può essere storta (camera a mano): dal suo punto di vista si tiene la stessa
    // inclinazione, così la foto riempie lo schermo; allontanandosi l'orizzonte torna dritto
    const d = this.homePose ? this.camera.position.distanceTo(this.homePose.pos) : 1;
    const roll = this.homeRoll * (1 - THREE.MathUtils.smoothstep(d, 0.05, 0.8));
    this.camera.quaternion.setFromEuler(new THREE.Euler(this.pitch, this.yaw, roll, 'YXZ'));
    this.camera.updateMatrixWorld();
  }

  clampCamera() {
    if (!this.recon && !this.built) return;
    const { min, max } = this.bounds;
    const p = this.camera.position;
    if (this.built?.outdoor) {
      // esterni: liberi sul set e ben oltre, mai sotto il terreno (né sott'acqua), in città tra le facciate
      const r = this.built, m = 60;
      p.x = Math.min(max[0] + m, Math.max(min[0] - m, p.x));
      p.z = Math.min(max[2] + m, Math.max(min[2] - m, p.z));
      if (r.outdoor === 'citta') p.x = Math.min(CITY.facade - 0.25, Math.max(-CITY.facade + 0.25, p.x));
      p.y = Math.min(60, Math.max(terrainHeight(r, p.x, p.z) + 0.12, p.y));
      return;
    }
    if (this.built) {
      // stanza costruita: si può uscire dalla stanza (le pareti davanti alla camera spariscono)
      const m = 9;
      p.x = Math.min(max[0] + m, Math.max(min[0] - m, p.x));
      p.y = Math.min(max[1] + m, Math.max(0.15, p.y));
      p.z = Math.min(max[2] + m, Math.max(min[2] - m, p.z));
      return;
    }
    p.x = Math.min(max[0] - 0.15, Math.max(min[0] + 0.15, p.x));
    p.y = Math.min(max[1] - 0.1, Math.max(0.15, p.y));
    p.z = Math.min(max[2] - 0.15, Math.max(min[2] + 0.15, p.z));
  }

  // pareti "volanti": guardando da fuori, le pareti (e il soffitto) tra la camera e la stanza
  // non si vedono e non si toccano, ma continuano a fare ombra
  cutaway = new Set<string>();
  updateCutaway(on: boolean) {
    if (!this.built || this.built.outdoor) return;
    const r = this.built;
    const p = this.camera.position;
    const cut = new Set<string>();
    if (on) {
      for (const w of ['fondo', 'davanti', 'sinistra', 'destra'] as WallId[]) {
        const f = wallFrame(r, w);
        if (p.clone().sub(f.origin).dot(f.normal) < 0.02) cut.add(w);
      }
      if (p.y > r.height - 0.02) cut.add('soffitto');
    }
    if (cut.size === this.cutaway.size && [...cut].every((c) => this.cutaway.has(c))) return;
    this.cutaway = cut;
    this.room.traverse((o) => {
      const c = o.userData.cut;
      if (!c) return;
      if (cut.has(c)) o.layers.set(1); else o.layers.set(0);
    });
    this.scene.traverse((o: any) => { if (o.isLight && o.shadow) o.shadow.camera.layers.enable(1); });
  }

  isHome() {
    if (!this.homePose) return false;
    return this.camera.position.distanceTo(this.homePose.pos) < 0.02 && this.camera.quaternion.angleTo(this.homePose.quat) < 0.01;
  }

  // avanti/indietro lungo la direzione del puntatore
  dolly(amount: number, clientX?: number, clientY?: number) {
    let dir = new THREE.Vector3(0, 0, -1).applyQuaternion(this.camera.quaternion);
    if (clientX !== undefined && clientY !== undefined) {
      const rc = new THREE.Raycaster();
      rc.setFromCamera(this.ndc(clientX, clientY), this.camera);
      dir = rc.ray.direction.clone();
    }
    this.camera.position.addScaledVector(dir, Math.max(-1.2, Math.min(1.2, amount)));
    this.applyLook();
    this.dirty = true;
  }

  // rotella del mouse o pizzico sul trackpad (arriva come rotella con Ctrl)
  wheelZoom(e: WheelEvent) {
    if (!this.navEnabled) return;
    const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1;
    const k = e.ctrlKey ? 0.02 : 0.004;
    this.dolly(-e.deltaY * unit * k, e.clientX, e.clientY);
  }

  bindNav() {
    const el = this.renderer.domElement;
    let drag: { x: number; y: number; btn: number; moved: boolean; shift: boolean; alt?: boolean; grab?: Grab | null; touch?: boolean } | null = null;
    // dita sullo schermo: due dita = pizzico per avanzare/arretrare e trascinamento per spostarsi
    const touches = new Map<number, { x: number; y: number }>();
    let pinch: { d: number; x: number; y: number; a: number } | null = null;
    const pinchState = () => {
      const [a, b] = [...touches.values()];
      return { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, a: Math.atan2(b.y - a.y, b.x - a.x) };
    };
    // con le dita la visuale gira attorno a ciò che si sta guardando (perno al centro dell'inquadratura)
    let pivot: THREE.Vector3 | null = null;
    let wheelPivotT: any = 0;
    const findPivot = () => {
      const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(this.camera.quaternion);
      // una persona vicino al centro dell'inquadratura fa da perno (all'altezza del petto, sulla linea di vista)
      const W = this.container.clientWidth, H = this.container.clientHeight;
      let best: THREE.Vector3 | null = null, bd = Infinity;
      for (const o of this.people.values()) {
        const j = (o.obj.userData.joints as Record<string, THREE.Object3D>)?.chest;
        if (!j) continue;
        const c = j.getWorldPosition(new THREE.Vector3());
        const pr = this.project(c);
        if (pr.behind) continue;
        const d = Math.hypot(pr.x - W / 2, pr.y - H / 2);
        if (d < Math.min(W, H) * 0.4 && d < bd) { bd = d; best = c; }
      }
      if (best) {
        const along = best.clone().sub(this.camera.position).dot(fwd);
        if (along > 0.5) return this.camera.position.clone().addScaledVector(fwd, along);
      }
      const rc = new THREE.Raycaster(this.camera.position.clone(), fwd, 0.05, 30);
      (rc as any).firstHitOnly = true;
      const list = [...this.surfaces, ...this.furnitureObjects(), ...[...this.people.values()].map((p) => p.obj), ...[...this.props.values()].map((p) => p.obj)];
      const h = rc.intersectObjects(list, true).filter((x) => (x.object as any).visible !== false)[0];
      const d = Math.max(0.8, Math.min(8, h ? h.distance : 3));
      return this.camera.position.clone().addScaledVector(fwd, d);
    };
    const orbit = (dYaw: number, dPitch: number) => {
      if (!pivot) pivot = findPivot();
      const off = this.camera.position.clone().sub(pivot);
      off.applyAxisAngle(new THREE.Vector3(0, 1, 0), dYaw);
      const r = off.length();
      // inclinazione attorno al perno, senza passare sopra la verticale
      const el = Math.asin(Math.max(-1, Math.min(1, off.y / r)));
      const nel = Math.max(-1.2, Math.min(1.35, el + dPitch));
      const hz = Math.hypot(off.x, off.z) || 1e-6;
      off.set(off.x / hz * Math.cos(nel) * r, Math.sin(nel) * r, off.z / hz * Math.cos(nel) * r);
      this.camera.position.copy(pivot).add(off);
      const dir = pivot.clone().sub(this.camera.position).normalize();
      this.yaw = Math.atan2(-dir.x, -dir.z);
      this.pitch = Math.asin(Math.max(-1, Math.min(1, dir.y)));
      this.applyLook();
      this.dirty = true;
    };
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    el.addEventListener('pointerdown', (e) => {
      if (!this.navEnabled) return;
      if (e.pointerType === 'touch') {
        touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (touches.size === 2) {
          if (drag?.grab && drag.moved) drag.grab.end?.();
          drag = null;
          pinch = pinchState();
          pivot = null;
          el.setPointerCapture(e.pointerId);
          return;
        }
        if (touches.size > 2) return;
      }
      const grab = e.button === 0 && !e.altKey ? this.onGrab?.(e) : null;
      pivot = null;
      drag = { x: e.clientX, y: e.clientY, btn: e.button, moved: false, shift: e.shiftKey, alt: e.altKey, grab, touch: e.pointerType === 'touch' };
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener('pointermove', (e) => {
      if (e.pointerType === 'touch' && touches.has(e.pointerId)) {
        touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pinch && touches.size >= 2 && this.navEnabled) {
          const n = pinchState();
          const right = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion);
          this.camera.position.addScaledVector(right, -(n.x - pinch.x) * 0.006).addScaledVector(new THREE.Vector3(0, 1, 0), (n.y - pinch.y) * 0.006);
          this.dolly((n.d - pinch.d) * 0.009, n.x, n.y);
          // rotazione delle due dita: la visuale gira attorno al perno
          let da = n.a - pinch.a;
          if (da > Math.PI) da -= 2 * Math.PI; else if (da < -Math.PI) da += 2 * Math.PI;
          if (Math.abs(da) > 0.002) { pivot = null; orbit(-da, 0); pivot = null; }
          pinch = n;
          this.applyLook();
          return;
        }
      }
      if (!drag || !this.navEnabled) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 3) return;
      if (drag.grab) {
        if (!drag.moved) drag.grab.start?.();
        drag.moved = true;
        drag.grab.move(e);
        this.dirty = true;
        return;
      }
      drag.moved = true;
      drag.x = e.clientX; drag.y = e.clientY;
      if (drag.touch || drag.btn === 2 || (drag.alt && !drag.shift)) {
        // un dito, tasto destro o Alt: si gira attorno a ciò che si guarda, in orizzontale e in verticale
        const k = Math.PI / Math.max(320, this.container.clientWidth);
        orbit(-dx * k, dy * k * 0.6);
        return;
      }
      if (drag.btn === 1 || drag.shift) {
        const right = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion);
        const up = new THREE.Vector3(0, 1, 0);
        this.camera.position.addScaledVector(right, -dx * 0.006).addScaledVector(up, dy * 0.006);
      } else {
        const k = THREE.MathUtils.degToRad(this.camera.fov) / this.container.clientHeight;
        this.yaw += dx * k; this.pitch += dy * k;
      }
      this.applyLook();
      this.dirty = true;
    });
    const end = (e: PointerEvent) => {
      if (e.pointerType === 'touch') {
        touches.delete(e.pointerId);
        if (touches.size < 2) pinch = null;
      }
      if (drag && !drag.moved) this.onClick?.(e);
      if (drag?.grab && drag.moved) drag.grab.end?.();
      drag = null;
    };
    el.addEventListener('pointermove', (e) => {
      if (drag) return;
      const g = this.onHover?.(e);
      el.style.cursor = g ? 'grab' : '';
    });
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', (e) => { touches.delete(e.pointerId); if (touches.size < 2) pinch = null; drag = null; });
    el.addEventListener('wheel', (e) => {
      if (!this.navEnabled) return;
      e.preventDefault();
      // trackpad, due dita in orizzontale: si gira attorno a ciò che si guarda (asse verticale)
      if (!e.ctrlKey && Math.abs(e.deltaX) > Math.abs(e.deltaY) * 1.2) {
        const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? 400 : 1;
        if (!wheelPivotT) pivot = null;
        clearTimeout(wheelPivotT); wheelPivotT = setTimeout(() => { wheelPivotT = 0; pivot = null; }, 350);
        orbit(e.deltaX * unit * Math.PI / Math.max(320, this.container.clientWidth), 0);
        return;
      }
      this.wheelZoom(e);
    }, { passive: false });
    el.addEventListener('dblclick', (e) => this.onDoubleClick?.(e));
    window.addEventListener('keydown', (e) => {
      if ((e.target as HTMLElement)?.tagName === 'INPUT' || e.metaKey || e.ctrlKey) return;
      const k = e.key.toLowerCase();
      if (['w', 'a', 's', 'd', 'q', 'e', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) this.keys.add(k);
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.key.toLowerCase()));
    window.addEventListener('blur', () => this.keys.clear());
  }

  onClick: ((e: PointerEvent) => void) | null = null;
  onGrab: ((e: PointerEvent) => Grab | null) | null = null;
  onHover: ((e: PointerEvent) => boolean) | null = null;
  onDoubleClick: ((e: MouseEvent) => void) | null = null;

  // ---------------- picking ----------------
  ndc(clientX: number, clientY: number) {
    const r = this.renderer.domElement.getBoundingClientRect();
    return new THREE.Vector2(((clientX - r.left) / r.width) * 2 - 1, -((clientY - r.top) / r.height) * 2 + 1);
  }

  raycast(clientX: number, clientY: number, objects?: THREE.Object3D[]): Hit | null {
    const rc = new THREE.Raycaster();
    rc.setFromCamera(this.ndc(clientX, clientY), this.camera);
    (rc as any).firstHitOnly = true;
    const list = objects || [...this.picks, ...this.surfaces, ...this.furnitureObjects(), ...[...this.people.values()].map((p) => p.obj), ...[...this.props.values()].map((p) => p.obj)];
    const hits = rc.intersectObjects(list, true).filter((h) => (h.object as any).visible !== false);
    if (!hits.length) return null;
    const h = hits[0];
    const n = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : new THREE.Vector3(0, 1, 0);
    if (n.dot(rc.ray.direction) > 0) n.negate();
    return { point: h.point.clone(), normal: n, object: h.object };
  }

  rayPlane(clientX: number, clientY: number, plane: THREE.Plane) {
    const rc = new THREE.Raycaster();
    rc.setFromCamera(this.ndc(clientX, clientY), this.camera);
    return rc.ray.intersectPlane(plane, new THREE.Vector3());
  }

  ray(clientX: number, clientY: number) {
    const rc = new THREE.Raycaster();
    rc.setFromCamera(this.ndc(clientX, clientY), this.camera);
    return rc.ray;
  }

  project(p: THREE.Vector3 | [number, number, number]) {
    const v = Array.isArray(p) ? new THREE.Vector3(...p) : p.clone();
    const c = v.clone().applyMatrix4(this.camera.matrixWorldInverse);
    const behind = c.z > -0.05;
    v.project(this.camera);
    return { x: ((v.x + 1) / 2) * this.container.clientWidth, y: ((1 - v.y) / 2) * this.container.clientHeight, behind, dist: -c.z };
  }

  jointWorld(personId: string, joint: string) {
    const o = this.people.get(personId);
    if (!o) return null;
    const j = (o.obj.userData.joints as any)[joint] as THREE.Object3D;
    o.obj.updateMatrixWorld(true);
    return j.getWorldPosition(new THREE.Vector3());
  }

  /** come jointWorld, ma sul corpo che si vede: i pallini stanno sui gomiti veri della figura */
  boneWorld(personId: string, joint: string) {
    const o = this.people.get(personId), b = (o?.obj.userData.figure as THREE.Object3D | undefined)?.getObjectByName(MH_MAP[joint]);
    if (!o || !b) return this.jointWorld(personId, joint);
    o.obj.updateMatrixWorld(true);
    return b.getWorldPosition(new THREE.Vector3());
  }

  // ---------------- esposimetro ----------------
  measure(clientX: number, clientY: number) {
    const hit = this.raycast(clientX, clientY);
    if (!hit || !this.snapshot) return null;
    return this.readingAt(hit.point, hit.normal);
  }

  // lettura dell'esposimetro sulla superficie dove punta una luce (tutte le luci, con le ombre)
  // spazio libero da un punto in una direzione (pareti, arredi, persone): per spostare una luce lungo il fascio
  clearance(from: THREE.Vector3, dir: THREE.Vector3, max: number, skip = 0.15) {
    const rc = new THREE.Raycaster(from.clone().addScaledVector(dir, skip), dir.clone().normalize(), 0, max);
    (rc as any).firstHitOnly = true;
    const occ = [...this.surfaces, ...this.furnitureObjects(), ...[...this.people.values()].map((x) => x.obj), ...[...this.props.values()].map((x) => x.obj)];
    const hit = rc.intersectObjects(occ, true).sort((a, b) => a.distance - b.distance)[0];
    return hit ? hit.distance + skip : max;
  }

  aimReading(L: { position: [number, number, number]; target: [number, number, number]; attached?: string }) {
    if (!this.snapshot) return null;
    const from = new THREE.Vector3(...L.position), to = new THREE.Vector3(...L.target);
    const dir = to.clone().sub(from);
    const len = dir.length();
    if (len < 1e-3) return null;
    dir.normalize();
    const rc = new THREE.Raycaster(from.clone().addScaledVector(dir, 0.08), dir, 0, len + 6);
    (rc as any).firstHitOnly = true;
    const own = L.attached ? this.furn.get(L.attached)?.obj : null;
    const occ = [...this.surfaces, ...this.furnitureObjects().filter((o) => o !== own), ...[...this.people.values()].map((x) => x.obj), ...[...this.props.values()].map((x) => x.obj)];
    const hit = rc.intersectObjects(occ, true).sort((a, b) => a.distance - b.distance)[0];
    if (!hit || !hit.face) return this.readingAt(to, dir.clone().negate());
    // su una persona si legge come l'esposimetro a luce incidente: calotta verso la luce
    // (la normale del punto colpito, colletto o capelli di striscio, darebbe stop in meno)
    let o: THREE.Object3D | null = hit.object;
    while (o && !o.userData?.personId) o = o.parent;
    if (o) return this.readingAt(hit.point.clone().addScaledVector(dir, -0.02), dir.clone().negate());
    const n = hit.face.normal.clone().transformDirection(hit.object.matrixWorld);
    if (n.dot(dir) > 0) n.negate();
    return this.readingAt(hit.point, n);
  }

  readingAt(point: THREE.Vector3, normal: THREE.Vector3) {
    if (!this.snapshot) return null;
    const hit = { point, normal };
    const s = this.snapshot;
    const skyLux = s.sun.enabled ? sunSky(s.sun).skyLux : 0;
    const p = hit.point.clone().addScaledVector(hit.normal, 0.01);
    const occluders = [...this.surfaces, ...this.furnitureObjects(), ...[...this.people.values()].map((x) => x.obj), ...[...this.props.values()].map((x) => x.obj)];
    const rc = new THREE.Raycaster();
    (rc as any).firstHitOnly = true;
    let lux = 0;
    for (const L of [...this.resolveLights(s.lights), ...this.sceneryLights]) {
      const e = illuminanceAt(L, p, hit.normal, skyLux);
      if (e <= 0) continue;
      const lp = new THREE.Vector3(...L.position);
      const dir = lp.clone().sub(p);
      const dist = dir.length();
      rc.set(p, dir.normalize());
      rc.far = dist - 0.05;
      const fr = (L as any).frameId ? this.props.get((L as any).frameId)?.obj : null;
      if (L.origin !== 'finestra' && rc.intersectObjects(fr ? occluders.filter((o) => o !== fr) : occluders, true).length) continue;
      lux += e;
    }
    if (this.sun.visible) {
      const { dir } = sunDirection(s.sun);
      const cos = Math.max(0, dir.dot(hit.normal));
      if (cos > 0) {
        rc.set(p, dir); rc.far = 50;
        const blockers = rc.intersectObjects(occluders, true);
        if (!blockers.length) lux += this.sun.intensity * cos;
      }
    }
    lux += this.ambient.intensity;
    if (this.outdoor) lux += this.skyIrradiance(p, hit.normal, s.sun);
    const c = s.cam;
    const fs = fStopForLux(lux, c.shutter, c.iso);
    return { lux, fStop: fs, point: hit.point, normal: hit.normal, stops: Math.log2(fs / c.fStop) * 2 };
  }

  // ---------------- loop ----------------
  tick() {
    const now = performance.now();
    const dt = Math.min(0.05, (now - this.lastTime) / 1000);
    this.lastTime = now;
    if (this.keys.size && this.navEnabled && !this.shot) {
      const f = new THREE.Vector3(0, 0, -1).applyQuaternion(this.camera.quaternion); f.y = 0; f.normalize();
      const r = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion); r.y = 0; r.normalize();
      const sp = 1.6 * dt;
      const k = this.keys;
      if (k.has('w') || k.has('arrowup')) this.camera.position.addScaledVector(f, sp);
      if (k.has('s') || k.has('arrowdown')) this.camera.position.addScaledVector(f, -sp);
      if (k.has('a')) this.camera.position.addScaledVector(r, -sp);
      if (k.has('d')) this.camera.position.addScaledVector(r, sp);
      if (k.has('arrowleft')) this.yaw += dt * 1.2;
      if (k.has('arrowright')) this.yaw -= dt * 1.2;
      if (k.has('q')) this.camera.position.y -= sp;
      if (k.has('e')) this.camera.position.y += sp;
      this.applyLook();
      this.dirty = true;
    }
    if (this.shot) { this.tickShot(); this.onFrame?.(); return; }
    if (!this.dirty) return;
    this.dirty = false;
    // con più foto i raccordi tra primo piano e sfondo (stirati dalla prima foto) coprirebbero
    // ciò che le altre foto vedono: si mostrano solo vicino al punto di vista della prima
    if (this.fillMesh && this.recon?.extras.length && this.homePose) this.fillMesh.visible = this.camera.position.distanceTo(this.homePose.pos) < 0.35;
    this.camera.updateMatrixWorld();
    this.updateCutaway(true);
    this.renderer.setRenderTarget(this.rt);
    this.renderer.render(this.scene, this.camera);
    this.quadMat.uniforms.aoW.value = this.renderAO() ? this.aoStrength : 0;
    this.updateRelight();
    this.present(null);
    this.onFrame?.();
  }

  // occlusione ambientale in spazio schermo: angoli, piedi dei mobili, pieghe del corpo.
  // Solo nell'anteprima della stanza costruita; lo scatto in path tracing la calcola da sé.
  renderAO(): boolean {
    if (this.aoOff || !this.built) return false;
    // alla risoluzione dei pixel CSS: su schermi retina metà dei pixel del render, sugli altri tutti
    const k = 1 / Math.max(1, this.renderer.getPixelRatio());
    const w = Math.max(1, Math.round(this.rt.width * k)), h = Math.max(1, Math.round(this.rt.height * k));
    try {
      if (!this.gtao) {
        this.gtao = new GTAOPass(this.scene, this.camera, w, h);
        this.gtao.output = GTAOPass.OUTPUT.Off;
        // telefoni e tablet: meno campioni
        const n = matchMedia('(pointer: coarse)').matches ? 12 : 16;
        this.gtao.updateGtaoMaterial({ radius: 0.4, distanceExponent: 1.5, thickness: 1.2, scale: 1, samples: n });
        this.gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 8, rings: n === 16 ? 3 : 2, samples: n });
      } else if (this.gtao.width !== w || this.gtao.height !== h) this.gtao.setSize(w, h);
      // fuori: vetri, foglie ritagliate, bagliori e segni dell'interfaccia
      const hide: THREE.Object3D[] = [];
      this.scene.traverseVisible((o) => {
        if ((o as any).isSprite) { hide.push(o); return; }
        const m = (o as THREE.Mesh).material as THREE.Material | THREE.Material[] | undefined;
        if (!(o as THREE.Mesh).isMesh || !m) return;
        const list = Array.isArray(m) ? m : [m];
        if (list.some((x: any) => x.transparent || x.alphaTest > 0 || x.transmission > 0 || x.alphaMap || !x.depthWrite || x.colorWrite === false)) hide.push(o);
      });
      for (const o of hide) o.visible = false;
      const bg = this.scene.background;
      this.scene.background = null;
      this.gtao.render(this.renderer, null as any, null as any, 0, false);
      this.scene.background = bg;
      for (const o of hide) o.visible = true;
      this.quadMat.uniforms.tAO.value = this.gtao.pdRenderTarget.texture;
      return true;
    } catch (e) {
      console.warn('AO', e);
      this.aoOff = true;
      return false;
    }
  }

  // distanza di messa a fuoco: quella scelta, oppure la prima persona inquadrata, oppure il centro
  focusDistance(): number {
    const c = this.cam;
    if (c?.focus && c.focus > 0) return c.focus;
    this.camera.updateMatrixWorld();
    for (const p of this.people.values()) {
      const j = (p.obj.userData.joints as any)?.head as THREE.Object3D | undefined;
      if (!j) continue;
      const hp = j.getWorldPosition(new THREE.Vector3());
      const v = hp.clone().project(this.camera);
      const inFront = hp.clone().applyMatrix4(this.camera.matrixWorldInverse).z < 0;
      if (inFront && Math.abs(v.x) < 0.9 && Math.abs(v.y) < 0.9) return hp.distanceTo(this.camera.position);
    }
    const rc = new THREE.Raycaster();
    rc.setFromCamera(new THREE.Vector2(0, 0), this.camera);
    (rc as any).firstHitOnly = true;
    const h = rc.intersectObjects([...this.surfaces, ...this.furnitureObjects(), ...[...this.people.values()].map((p) => p.obj), ...[...this.props.values()].map((p) => p.obj)], true)[0];
    return h ? Math.max(0.3, h.distance) : 3;
  }

  // parametri della profondità di campo; false se tutto è a fuoco
  setupDof(target: { width: number; height: number }): boolean {
    const c = this.cam;
    if (!c || (!this.recon && !this.built)) return false;
    const sensor = SENSORS.find((x) => x.id === c.sensor) || SENSORS[0];
    const f = c.focal, N = c.fStop;
    const S = Math.max(this.focusDistance() * 1000, f * 1.5);
    this.focusM = S / 1000;
    const A = (f * f) / (N * (S - f));
    const fw = (this.frameRect.x1 - this.frameRect.x0) * target.width;
    const pxPerMM = fw / sensor.width;
    // sfocatura massima possibile (sfondo all'infinito): se è sotto mezzo pixel non serve
    if (0.5 * A * pxPerMM < 0.5) return false;
    const u = this.dofMat.uniforms;
    u.A.value = A; u.S.value = S; u.pxPerMM.value = pxPerMM;
    u.maxR.value = Math.max(4, Math.round(target.width / 80));
    u.texel.value.set(1 / target.width, 1 / target.height);
    return true;
  }

  // compone l'immagine finale (foto, luci, esposizione) e la profondità di campo
  present(target: THREE.WebGLRenderTarget | null) {
    const size = target || this.rt;
    if (!this.setupDof(size)) {
      this.renderer.setRenderTarget(target);
      this.renderer.render(this.quadScene, this.quadCam);
      return;
    }
    if (this.postRT.width !== size.width || this.postRT.height !== size.height) { this.postRT.setSize(size.width, size.height); this.distRT.setSize(size.width, size.height); }
    this.renderer.setRenderTarget(this.postRT);
    this.renderer.render(this.quadScene, this.quadCam);
    // distanza per pixel
    const prevBg = this.scene.background, prevOv = this.scene.overrideMaterial;
    const prevClear = this.renderer.getClearColor(new THREE.Color()), prevAlpha = this.renderer.getClearAlpha();
    this.scene.background = null; this.scene.overrideMaterial = this.distMat;
    this.renderer.setClearColor(new THREE.Color(1000, 0, 0), 1);
    this.renderer.setRenderTarget(this.distRT);
    this.renderer.render(this.scene, this.camera);
    this.scene.background = prevBg; this.scene.overrideMaterial = prevOv;
    this.renderer.setClearColor(prevClear, prevAlpha);
    const u = this.dofMat.uniforms;
    u.tColor.value = this.postRT.texture; u.tDist.value = this.distRT.texture;
    this.renderer.setRenderTarget(target);
    this.renderer.render(this.dofScene, this.quadCam);
  }

  setupRelight(recon: Reconstruction) {
    const pw = Math.min(1280, recon.photo.width), ph = Math.max(2, Math.round(pw / recon.camera.aspect));
    const mk = () => new THREE.WebGLRenderTarget(pw, ph, { type: THREE.HalfFloatType, colorSpace: THREE.LinearSRGBColorSpace });
    for (const t of [this.baseRT, this.curRT, this.maskRT]) t?.dispose();
    this.baseRT = mk(); this.curRT = mk(); this.maskRT = mk();
    this.relightPhotoTex?.dispose();
    const t = new THREE.CanvasTexture(recon.photo);
    t.colorSpace = THREE.SRGBColorSpace;
    this.relightPhotoTex = t;
    const pc = this.photoCam;
    pc.position.set(...recon.camera.position);
    pc.quaternion.set(...recon.camera.quaternion);
    pc.fov = recon.camera.fov; pc.aspect = recon.camera.aspect;
    pc.updateProjectionMatrix(); pc.updateMatrixWorld();
    const u = this.quadMat.uniforms;
    u.tPhoto.value = t; u.tBase.value = this.baseRT.texture; u.tCur.value = this.curRT.texture; u.tMask.value = this.maskRT.texture;
    u.photoProj.value.copy(pc.projectionMatrix);
    u.texel.value.set(1 / pw, 1 / ph);
    u.photoRotInv.value.setFromMatrix4(pc.matrixWorld).transpose();
    this.hasBase = false;
    u.relightW.value = 0;
  }

  // riferimento: la scena con le luci lette, come nella foto
  captureBase() {
    if (!this.baseRT) return;
    this.renderer.setRenderTarget(this.baseRT);
    this.renderer.render(this.scene, this.photoCam);
    this.renderer.setRenderTarget(null);
    this.hasBase = true;
    this.dirty = true;
  }

  updateRelight() {
    const u = this.quadMat.uniforms;
    let w = 0;
    if (this.hasBase && this.homePose && this.curRT && this.maskRT && !this.shot) {
      const d = this.camera.position.distanceTo(this.homePose.pos);
      w = 1 - THREE.MathUtils.smoothstep(d, 0.03, 0.4);
    }
    u.relightW.value = w;
    if (w <= 0) return;
    const r = this.renderer;
    r.setRenderTarget(this.curRT);
    r.render(this.scene, this.photoCam);
    // maschera: persone e oggetti aggiunti coprono la foto
    const prevBg = this.scene.background, prevOv = this.scene.overrideMaterial;
    this.scene.background = new THREE.Color(0, 0, 0);
    r.setRenderTarget(this.maskRT);
    this.scene.overrideMaterial = this.maskBlack;
    r.render(this.scene, this.photoCam);
    this.scene.overrideMaterial = this.maskWhite;
    const ac = r.autoClear; r.autoClear = false;
    this.photoCam.layers.set(1);
    r.render(this.scene, this.photoCam);
    this.photoCam.layers.set(0);
    r.autoClear = ac;
    this.scene.overrideMaterial = prevOv; this.scene.background = prevBg;
    u.photoK.value = this.K;
    u.invProj.value.copy(this.camera.projectionMatrixInverse);
    u.camRot.value.setFromMatrix4(this.camera.matrixWorld);
  }

  // ---------------- scatto ----------------
  // Lo scatto è l'anteprima a piena qualità: la foto (o la stanza ricostruita) con le luci
  // lette regolate come nell'anteprima, più le luci aggiunte calcolate in path tracing
  // (ombre morbide, rimbalzi sui colori veri della stanza). Così lo scatto ha gli stessi colori,
  // la stessa esposizione e lo stesso bilanciamento dell'anteprima, solo più pulito.
  async shoot(onProgress: (p: number) => void, samples = 384): Promise<HTMLCanvasElement | null> {
    if (this.shot || !this.snapshot) return null;
    this.setViewShift(0);
    if (this.built) { await furnitureReady(); return this.shootBuilt(onProgress, 600); }
    const s = this.snapshot;
    const added = s.lights.filter((L) => L.on && L.origin === 'aggiunta' && effectiveLumens(L, 0) > 0);
    if (!added.length) {
      onProgress(1);
      await new Promise((r) => setTimeout(r, 30));
      return this.composeShot(null);
    }
    const ptLights = this.buildPtLights(added);
    this.scene.remove(this.rasterLights);
    this.scene.add(ptLights);
    ptLights.updateMatrixWorld(true);
    this.initPT();
    this.pt.bounces = 4;
    this.pt.transmissiveBounces = 24; // capelli a carte: ogni strato ritagliato consuma un passaggio
    // solo la luce delle sorgenti aggiunte: la stanza non emette (la sua luce è già nella foto)
    const saved: [THREE.MeshStandardMaterial, number][] = [];
    const roomMats = [this.material, this.blurMaterial, (this.room.getObjectByName('scatola') as THREE.Mesh)?.userData.backMat, ...this.panes.map((p) => p.mesh.material), ...this.extraMats.map((x) => x.mat), ...this.boxMats.map((x) => x[0])].filter(Boolean) as THREE.MeshStandardMaterial[];
    for (const m of roomMats) { saved.push([m, m.emissiveIntensity]); m.emissiveIntensity = 0; }
    this.shotRestore = () => { for (const [m, ei] of saved) m.emissiveIntensity = ei; };
    const prevBg = this.scene.background;
    this.scene.background = new THREE.Color(0, 0, 0);
    this.scene.environment = null;
    return this.startPT(onProgress, samples, ptLights, prevBg);
  }

  // stanza costruita: tutta la scena in path tracing (luci, lampade, sole e cielo dalle finestre)
  async shootBuilt(onProgress: (p: number) => void, samples: number): Promise<HTMLCanvasElement | null> {
    const s = this.snapshot!;
    const list = [...s.lights.filter((L) => L.on && L.origin !== 'finestra' && effectiveLumens(L, 0) > 0), ...this.sceneryLights];
    const ptLights = this.buildPtLights(list);
    if (this.sun.visible && this.sun.intensity > 0) {
      const d = new THREE.DirectionalLight(this.sun.color.clone(), this.sun.intensity);
      d.position.copy(this.sun.position);
      const t = new THREE.Object3D(); t.position.copy(this.sun.target.position);
      ptLights.add(t); d.target = t;
      ptLights.add(d);
    }
    this.scene.remove(this.rasterLights);
    this.scene.add(ptLights);
    ptLights.updateMatrixWorld(true);
    this.initPT();
    this.pt.bounces = 4;
    this.pt.transmissiveBounces = 24; // capelli a carte: ogni strato ritagliato consuma un passaggio
    // le lampadine stanno dentro la loro luce: nel path tracing la nasconderebbero
    const hidden: THREE.Object3D[] = [];
    for (const o of this.furn.values()) o.obj.traverse((m: any) => { if (m.userData.bulb && m.visible) { m.visible = false; hidden.push(m); } });
    // paralumi: nel path tracing il bagliore emissivo darebbe macchie (lo trova solo per caso);
    // il tessuto lascia invece passare un quarto della luce della lampadina, e il bagliore visibile
    // si aggiunge alla fine come le lampadine
    const shades: { m: THREE.MeshStandardMaterial; t: boolean; o: number }[] = [];
    for (const o of this.furn.values()) o.obj.traverse((x: any) => {
      if (!x.isMesh || !x.userData.glow) return;
      const m = x.material as THREE.MeshStandardMaterial;
      if (shades.some((q) => q.m === m)) return;
      shades.push({ m, t: m.transparent, o: m.opacity });
      m.userData.glowI = m.emissiveIntensity;
      m.emissiveIntensity = 0; m.transparent = true; m.opacity = 0.75;
    });
    // i teli di diffusione: la loro luce è già la sorgente virtuale
    const frameMats: THREE.MeshStandardMaterial[] = [];
    for (const o of this.props.values()) if (o.state.kind === 'diffusore') { const m = (o.obj.getObjectByName('pannello') as THREE.Mesh).material as THREE.MeshStandardMaterial; m.emissiveIntensity = 0; frameMats.push(m); }
    // fotografando da fuori, le pareti tra camera e stanza si tolgono (come le pareti mobili sul set)
    this.camera.updateMatrixWorld();
    this.updateCutaway(true);
    // ma restano lì per la luce: invisibili solo ai raggi della camera (altrimenti il cielo entra
    // da dove manca la parete e la stanza chiusa diventa luminosa come fuori)
    const matte: { m: any; mat: any }[] = [];
    this.room.traverse((m: any) => {
      if (!m.isMesh || !m.userData.cut || !this.cutaway.has(m.userData.cut)) return;
      if (!m.visible) { m.visible = true; m.userData.wasHidden = true; }
      matte.push({ m, mat: m.material });
      const c = (Array.isArray(m.material) ? m.material : [m.material]).map((x: any) => { const k = x.clone(); k.matte = true; return k; });
      m.material = Array.isArray(m.material) ? c : c[0];
    });
    const selVis = this.selBox.visible;
    this.selBox.visible = false;
    const rigVis = this.rigs.group.visible;
    this.rigs.group.visible = false;
    const prevBg = this.scene.background;
    this.scene.environment = this.skyTex;
    this.scene.environmentIntensity = 1;
    // il riflesso del cielo sul mare dell'anteprima non va nel path tracing (lì il cielo è la mappa
    // d'ambiente; la texture in più confondeva le texture degli altri materiali: rocce bianche, mare abbagliante)
    // la mappa del cielo è sempre lo stesso oggetto, aggiornato con l'ora: il path tracer va
    // obbligato a rileggerla (altrimenti di notte usava ancora il cielo di giorno dello scatto prima)
    (this.pt as any)._previousEnvironment = null;
    const water = this.outdoor?.water || null, waterEnv = water?.envMap || null;
    if (water) { water.envMap = null; water.needsUpdate = true; }
    this.shotRestore = () => {
      if (water) { water.envMap = waterEnv; water.needsUpdate = true; }
      for (const m of hidden) m.visible = true;
      for (const q of matte) {
        (Array.isArray(q.m.material) ? q.m.material : [q.m.material]).forEach((x: any) => x.dispose());
        q.m.material = q.mat;
        if (q.m.userData.wasHidden) { q.m.visible = false; delete q.m.userData.wasHidden; }
      }
      for (const m of frameMats) m.emissiveIntensity = m.userData.glow || 0;
      for (const q of shades) { q.m.emissiveIntensity = q.m.userData.glowI || 0; q.m.transparent = q.t; q.m.opacity = q.o; }
      this.scene.environment = null;
      this.selBox.visible = selVis;
      this.rigs.group.visible = rigVis;
    };
    return this.startPT(onProgress, samples, ptLights, prevBg);
  }

  initPT() {
    if (!this.pt) {
      this.pt = new WebGLPathTracer(this.renderer);
      this.pt.tiles.set(2, 2);
      this.pt.minSamples = 1;
      this.pt.renderDelay = 0;
      this.pt.fadeDuration = 0;
      this.pt.dynamicLowRes = false;
      this.pt.filterGlossyFactor = 0.5;
      this.pt.textureSize.set(2048, 2048);
      // durante il calcolo resta a schermo l'anteprima
      this.pt.renderToCanvas = false;
      this.pt.rasterizeScene = false;
    }
    this.pt.multipleImportanceSampling = true;
    // materiale "matte": invisibile alla camera ma solido per la luce (le pareti tolte per guardare dentro)
    const ptm = (this.pt as any)._pathTracer.material;
    if (!ptm.userData.mattePatched) {
      const fs = ptm.fragmentShader.replace(/if \( material\.matte && state\.firstRay \) \{\s*gl_FragColor = vec4\( 0\.0 \);\s*break;\s*\}/,
        'if ( material.matte && state.firstRay ) { ray.origin = stepRayOrigin( ray.origin, ray.direction, - surfaceHit.faceNormal, surfaceHit.dist ); if ( matteSkips < 16 ) { matteSkips ++; i --; } continue; }')
        // attraversare una parete tolta non conta come rimbalzo: il raggio resta "primo" anche per la
        // superficie dopo (l'altra faccia della parete, il telaio di una porta). Prima la seconda
        // superficie si vedeva: stipiti e bordi delle pareti tolte comparivano come colonne bianche.
        .replace('for ( int i = 0; i < bounces; i ++ ) {', 'int matteSkips = 0;\n\t\t\t\t\tfor ( int i = 0; i < bounces; i ++ ) {');
      if (fs === ptm.fragmentShader || !fs.includes('int matteSkips = 0;')) console.warn('matte patch non applicata');
      // luce diretta: la libreria la cercava partendo dal lato del rimbalzo scelto a caso; quando il
      // rimbalzo (lucido, ruvido) finisce sotto la superficie, il raggio verso la lampada partiva da
      // dentro la superficie stessa e risultava in ombra. Superfici opache: circa il 20% di luce
      // diretta in meno (misurato su un piano bianco: 0,77 invece di 0,97 per lampadine, spot,
      // pannelli e sole). Il raggio verso la luce parte sempre dal lato da cui si guarda.
      const fs2 = fs.replace('directLightContribution( - ray.direction, surf, state, hitPoint )',
        'directLightContribution( - ray.direction, surf, state, isBelowSurface && surf.transmission == 0.0 ? stepRayOrigin( ray.origin, ray.direction, surf.faceNormal, surfaceHit.dist ) : hitPoint )');
      if (fs2 === fs) console.warn('patch luce diretta non applicata');
      // pelle (segnata con SKIN_MARK in attenuationDistance, che sui materiali opachi non serve): la luce entra
      // sotto la superficie e riesce poco più in là, il rosso più lontano del blu. Il passaggio tra luce e ombra
      // diventa più morbido e caldo, come sulla pelle vera; l'energia totale resta la stessa
      // (l'integrale di cos^p * (p+1)/2 sull'emisfero vale quanto quello del coseno).
      const fs3 = fs2.replace('color = ( 1.0 - F ) * transFactor * metalFactor * wi.z * surf.color * ( retro + lambert ) / PI;',
        `vec3 cosw = vec3( wi.z );
        if ( surf.attenuationDistance > ${SKIN_MARK * 0.5} && surf.attenuationDistance < ${SKIN_MARK * 2} ) {
          vec3 sp = vec3( 0.72, 0.88, 0.94 );
          cosw = pow( vec3( max( wi.z, 1e-4 ) ), sp ) * ( sp + 1.0 ) * 0.5;
        }
        color = ( 1.0 - F ) * transFactor * metalFactor * cosw * surf.color * ( retro + lambert ) / PI;`);
      if (fs3 === fs2) console.warn('patch pelle non applicata');
      // un campione rovinato (NaN o infinito, raro ma possibile) restava nel pixel per sempre e il filtro
      // del rumore lo allargava in un riquadro nero: lo si scarta
      const fs4 = fs3.replace('gl_FragColor.a *= opacity;',
        'if ( any( isnan( gl_FragColor ) ) || any( isinf( gl_FragColor ) ) ) gl_FragColor = vec4( 0.0, 0.0, 0.0, 1.0 );\n\t\t\t\t\tgl_FragColor.a *= opacity;');
      if (fs4 === fs3) console.warn('patch campioni rovinati non applicata');
      // lampade dei modelli (castShadow = false): il raggio verso la lampadina le attraversa senza
      // consumare i passaggi del percorso. Prima un lampione o una lanterna con molte facce (vetro,
      // cappello, staffa) esauriva i passaggi e la lampadina restava "in ombra" dentro il suo stesso
      // corpo: sul muro comparivano grandi coni scuri e la sagoma della staffa
      const fs5 = fs4.replace('for ( int i = 0; i < traversals; i ++ ) {', 'int shadowSkips = 0;\n\t\tfor ( int i = 0; i < traversals; i ++ ) {')
        .replace(/if \( ! material\.castShadow && isShadowRay \) \{\s*continue;\s*\}/,
          'if ( ! material.castShadow && isShadowRay ) { if ( shadowSkips < 32 ) { shadowSkips ++; i --; } continue; }');
      if (!fs5.includes('shadowSkips ++')) console.warn('patch lampade trasparenti all\'ombra non applicata');
      ptm.fragmentShader = fs5; ptm.needsUpdate = true; ptm.userData.mattePatched = true;
    }
    // leggero per la scheda video: al massimo ~0,9 megapixel calcolati (il resto lo fa il filtro
    // del rumore e l'ingrandimento), a pezzetti piccoli così il computer resta reattivo
    const W = this.rt.width, H = this.rt.height;
    this.pt.renderScale = Math.min(1, Math.sqrt(900000 / Math.max(1, W * H)));
    const px = W * H * this.pt.renderScale * this.pt.renderScale;
    const t = px > 500000 ? 4 : px > 200000 ? 3 : 2;
    this.pt.tiles.set(t, t);
    this.renderer.toneMapping = THREE.NoToneMapping;
  }

  async startPT(onProgress: (p: number) => void, samples: number, ptLights: THREE.Group, prevBg: any): Promise<HTMLCanvasElement | null> {
    this.ambient.visible = false;
    try {
      await new Promise((r) => setTimeout(r, 30));
      // il path tracer mette tutte le texture in una pila di fogli della stessa misura: a 2048 px
      // ogni foglio pesa 16 MB e con molti arredi (ognuno porta 3-4 texture) la pila superava il
      // giga e non si creava più: arredi neri nello scatto. Fogli più piccoli quando sono tanti
      // (le texture del catalogo sono comunque da 1024 px)
      const tex = new Set<string>();
      this.scene.traverse((o: any) => {
        if (!o.isMesh || !o.visible) return;
        for (const m of [].concat(o.material) as any[]) for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'alphaMap', 'transmissionMap', 'clearcoatMap', 'clearcoatNormalMap', 'clearcoatRoughnessMap', 'iridescenceMap', 'sheenColorMap', 'sheenRoughnessMap', 'specularColorMap', 'specularIntensityMap', 'thicknessMap']) if (m && m[k]) tex.add(m[k].uuid);
      });
      const ts = tex.size <= 20 ? 2048 : tex.size <= 90 ? 1024 : 512;
      this.pt.textureSize.set(ts, ts);
      // nello scatto i capelli a carte sfumano davvero: niente ritaglio netto, che farebbe blocchi su ciglia e sopracciglia
      // (il velo che ammorbidisce i bordi nell'anteprima qui sarebbe un doppione)
      const veli: THREE.Object3D[] = [];
      this.scene.traverse((o) => { if (o.userData.velo && o.visible) { o.visible = false; veli.push(o); } });
      const carte = new Map<THREE.MeshStandardMaterial, [number, boolean, THREE.Color]>();
      this.scene.traverse((o: any) => { const m = o.material; if (o.isMesh && m?.userData?.carta && !carte.has(m)) { carte.set(m, [m.alphaTest, m.transparent, m.color.clone()]); m.alphaTest = 0; m.transparent = true;
        // la luce che attraversa i capelli il path tracer non la calcola: la chioma uscirebbe quasi nera
        m.color.multiplyScalar(schiarita(m.color)); } });
      try { this.pt.setScene(this.scene, this.camera); } finally { carte.forEach(([a, t, c], m) => { m.alphaTest = a; m.transparent = t; m.color.copy(c); }); veli.forEach((o) => { o.visible = true; }); }
    } catch (e) {
      console.error(e);
      this.finishShot(ptLights, prevBg);
      return this.composeShot(null);
    }
    this.pt.reset();
    return new Promise((resolve) => {
      this.shot = { target: samples, start: performance.now(), onProgress, resolve, ptLights };
      (this.shot as any).prevBg = prevBg;
    });
  }

  buildPtLights(raw: LightState[]) {
    const ptLights = new THREE.Group();
    const list = this.resolveLights(raw);
    for (const L of list) {
      const fx = fixtureById(L.fixtureId);
      const lm = effectiveLumens(L, 0);
      const color = lightColor(L.kelvin, L.gel);
      const pos = new THREE.Vector3(...L.position), tgt = new THREE.Vector3(...L.target);
      if (fx.kind === 'area') {
        const w = L.size[0] * (1 + L.softness), h = L.size[1] * (1 + L.softness);
        const al = new THREE.RectAreaLight(color, lm / (Math.PI * w * h), w, h);
        al.position.copy(pos);
        al.lookAt(tgt);
        ptLights.add(al);
        // telo di diffusione: illuminato da dietro brilla anche verso la lampada (la parte riflessa)
        if ((L as any).frameId) {
          const back = new THREE.RectAreaLight(color, (lm * 0.4) / (Math.PI * w * h), w, h);
          const out = tgt.clone().sub(pos).normalize();
          back.position.copy(pos).addScaledVector(out, -0.06);
          back.lookAt(back.position.clone().sub(out));
          ptLights.add(back);
        }
      } else if (fx.kind === 'spot') {
        const { beam, field } = spotAngles(L);
        const sl = new PhysicalSpotLight(color, spotCandela(lm, beam));
        sl.angle = THREE.MathUtils.degToRad(Math.min(170, field) / 2);
        sl.penumbra = Math.min(1, Math.max(0.05, 1 - beam / field));
        sl.decay = 2; sl.distance = 0;
        // la diffusione sulla lente rende la sorgente grande quanto la lente
        sl.radius = (fx.radius || 0.05) * (1 + L.softness * 3) + diffusionById(L.diffusion).spread * 0.15;
        sl.position.copy(pos);
        const t = new THREE.Object3D(); t.position.copy(tgt); ptLights.add(t); sl.target = t;
        ptLights.add(sl);
      } else {
        const pl = new THREE.PointLight(color, lm / (4 * Math.PI), 0, 2);
        (pl as any).radius = (fx.radius || 0.03) * (1 + L.softness * 3) + diffusionById(L.diffusion).spread * 0.08;
        pl.position.copy(pos);
        ptLights.add(pl);
      }
    }
    return ptLights;
  }

  tickShot() {
    const sh = this.shot!;
    this.pt.renderSample();
    const smp = this.pt.samples;
    const elapsed = (performance.now() - sh.start) / 1000;
    const cap = Number(new URLSearchParams(location.search).get('cap')) || (this.built ? 45 : 120);
    // mai chiudere prima di un passaggio completo: con i riquadri a metà resterebbero zone nere
    const p = smp < 1 ? Math.min(0.98, elapsed / cap) : Math.min(1, Math.max(smp / sh.target, elapsed / cap));
    (window as any).__ptSamples = smp;
    sh.onProgress(Math.min(0.99, p));
    if (p >= 1) {
      const add = this.built ? this.denoisedShot() : this.readAdded();
      const resolve = sh.resolve;
      this.finishShot(sh.ptLights, (sh as any).prevBg);
      resolve(this.composeShot(add));
    }
  }

  // stanza costruita: path tracing ripulito dal rumore con l'aiuto di colore, normali e distanze
  denoisedShot(): THREE.Texture | null {
    let restoreMattes = () => {};
    try {
      const tgt = this.pt.target as THREE.WebGLRenderTarget;
      const W = tgt.width, H = tgt.height;
      if (!W || !H) return null;
      const mk = () => new THREE.WebGLRenderTarget(W, H, { type: THREE.FloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, colorSpace: THREE.LinearSRGBColorSpace });
      const alb = mk(), nrm = mk(), dist = mk();
      const prevBg = this.scene.background, prevEnv = this.scene.environment, prevOv = this.scene.overrideMaterial;
      const prevClear = this.renderer.getClearColor(new THREE.Color()), prevAlpha = this.renderer.getClearAlpha();
      this.scene.background = null; this.scene.environment = null;
      this.camera.updateMatrixWorld();
      // le pareti "matte" (tolte per guardare dentro) non si vedono neanche qui
      const mattes: THREE.Object3D[] = [];
      this.scene.traverse((o: any) => { if (o.isMesh && o.visible && o.material?.matte) { o.visible = false; mattes.push(o); } });
      // vetri e oggetti molto trasparenti (doccia, vetrine, bicchieri): nello scatto si vede quello che
      // c'è dietro, quindi anche le guide del filtro devono vedere dietro. Prima il vetro entrava come
      // superficie piena e il filtro spalmava la luce dietro di lui in una lastra uniforme (doccia opaca)
      this.scene.traverse((o: any) => {
        if (!o.isMesh || !o.visible || Array.isArray(o.material) || o.userData.bulb || o.userData.glow || o.name === 'vetro') return;
        const m = o.material as any;
        // capelli, ciglia e sopracciglia: peli più sottili di un pixel, nelle guide darebbero puntini neri e macchie
        if (m.userData?.carta) { o.visible = false; mattes.push(o); return; }
        if ((m.transmission > 0 && !m.emissiveMap) || (m.transparent && m.opacity < 0.6)) { o.visible = false; mattes.push(o); }
      });
      restoreMattes = () => { for (const o of mattes) o.visible = true; };
      // colore delle superfici
      // i capelli entrano solo qui, sfumati sopra la pelle: le ciocche restano nitide e il filtro liscia solo la luce
      const hairs = new Set(mattes.filter((o: any) => o.material?.userData?.carta));
      for (const o of hairs) o.visible = true;
      const swapped: [THREE.Mesh, THREE.Material | THREE.Material[]][] = [];
      const basics: THREE.Material[] = [];
      this.scene.traverse((o: any) => {
        if (!o.isMesh || Array.isArray(o.material)) return;
        const m = o.material as THREE.MeshStandardMaterial;
        // alphaTest: i buchi delle reti e delle foglie restano buchi anche nella guida del colore
        const b = new THREE.MeshBasicMaterial({ color: m.color ? m.color.clone() : new THREE.Color(1, 1, 1), map: m.map || null, side: m.side, visible: m.visible, alphaTest: m.alphaTest || 0, vertexColors: m.vertexColors });
        if (hairs.has(o)) {
          b.color.multiplyScalar(schiarita(b.color)); b.transparent = m.transparent; b.depthWrite = m.depthWrite;
          b.onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>', 'gl_FragColor = vec4(diffuseColor.rgb, ' + (m.transparent ? 'diffuseColor.a' : '1.0') + ');'); };
          b.customProgramCacheKey = () => 'guida' + m.transparent;
        }
        if (m.emissiveIntensity > 0 && !m.map && (m.color?.r ?? 1) > 0.8) b.color.setRGB(1, 1, 1);
        swapped.push([o, o.material]); basics.push(b);
        o.material = b;
      });
      this.renderer.setClearColor(new THREE.Color(1, 1, 1), 1);
      this.renderer.setRenderTarget(alb); this.renderer.render(this.scene, this.camera);
      for (const [o, m] of swapped) o.material = m;
      for (const o of hairs) o.visible = false;
      basics.forEach((b) => b.dispose());
      // sorgenti visibili che il path tracing non vede direttamente (lampadine, teli di diffusione illuminati)
      const emit = mk();
      const swapped2: [THREE.Mesh, THREE.Material | THREE.Material[], boolean][] = [];
      const black = new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.DoubleSide });
      const emitMats: THREE.Material[] = [black];
      this.scene.traverse((o: any) => {
        if (!o.isMesh || Array.isArray(o.material)) return;
        const m = o.material as THREE.MeshStandardMaterial;
        const wasVis = o.visible;
        let mat: THREE.Material = black;
        if (o.userData.bulb) { o.visible = true; mat = new THREE.MeshBasicMaterial({ color: m.emissive.clone().multiplyScalar(m.emissiveIntensity) }); emitMats.push(mat); }
        else if (o.userData.glow && m.userData?.glowI) { mat = new THREE.MeshBasicMaterial({ color: m.emissive.clone().multiplyScalar(m.userData.glowI) }); emitMats.push(mat); }
        else if (o.parent?.userData?.propId && o.name === 'pannello' && m.userData?.glow) { mat = new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1).multiplyScalar(m.userData.glow), side: THREE.DoubleSide }); emitMats.push(mat); }
        swapped2.push([o, o.material, wasVis]);
        o.material = mat;
      });
      this.renderer.setClearColor(new THREE.Color(0, 0, 0), 1);
      this.renderer.setRenderTarget(emit); this.renderer.render(this.scene, this.camera);
      for (const [o, m, v] of swapped2) { o.material = m; o.visible = v; }
      emitMats.forEach((b) => b.dispose());
      // quanto ogni pixel è coperto da capelli e peli (sfumato), con davanti e dietro giusti
      const cov = mk();
      const veli: THREE.Material[] = [];
      const swapped3: [THREE.Mesh, THREE.Material | THREE.Material[], boolean][] = [];
      const coverMat = (map: THREE.Texture | null) => {
        const b = new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, side: THREE.DoubleSide });
        b.onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <opaque_fragment>', 'gl_FragColor = vec4(vec3(1.0), diffuseColor.a);'); };
        veli.push(b); return b;
      };
      const solid = new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.DoubleSide }); veli.push(solid);
      this.scene.traverse((o: any) => {
        if (!o.isMesh || Array.isArray(o.material)) return;
        swapped3.push([o, o.material, o.visible]);
        if (hairs.has(o)) { o.visible = !o.userData.velo; o.material = coverMat(o.material.map); } else o.material = solid;
      });
      this.renderer.setRenderTarget(cov); this.renderer.render(this.scene, this.camera);
      for (const [o, m, v] of swapped3) { o.material = m; o.visible = v; }
      veli.forEach((b) => b.dispose());
      // normali e distanze
      const nm = new THREE.MeshNormalMaterial({ side: THREE.DoubleSide });
      this.scene.overrideMaterial = nm;
      this.renderer.setClearColor(new THREE.Color(0.5, 0.5, 1), 1);
      this.renderer.setRenderTarget(nrm); this.renderer.render(this.scene, this.camera);
      this.scene.overrideMaterial = this.distMat;
      this.renderer.setClearColor(new THREE.Color(1e7, 0, 0), 1);
      this.renderer.setRenderTarget(dist); this.renderer.render(this.scene, this.camera);
      nm.dispose();
      restoreMattes();
      this.scene.overrideMaterial = prevOv; this.scene.background = prevBg; this.scene.environment = prevEnv;
      this.renderer.setClearColor(prevClear, prevAlpha);
      const out = denoise(this.renderer, tgt.texture, alb.texture, nrm.texture, dist.texture, W, H, emit.texture, cov.texture, this.pt.samples);
      cov.dispose(); alb.dispose(); nrm.dispose(); dist.dispose(); emit.dispose();
      this.tmpRT = out;
      return out.texture;
    } catch (e) {
      console.warn(e);
      restoreMattes();
      this.renderer.setRenderTarget(null);
      return this.readAdded();
    }
  }

  // contributo delle luci aggiunte (lineare), ripulito dai puntini isolati
  readAdded(): THREE.DataTexture | null {
    try {
      const tgt = this.pt.target as THREE.WebGLRenderTarget;
      const W = tgt.width, H = tgt.height;
      if (!W || !H) return null;
      const buf = new Float32Array(W * H * 4);
      this.renderer.readRenderTargetPixels(tgt, 0, 0, W, H, buf);
      defirefly(buf, W, H);
      const tex = new THREE.DataTexture(buf, W, H, THREE.RGBAFormat, THREE.FloatType);
      tex.colorSpace = THREE.LinearSRGBColorSpace;
      tex.minFilter = THREE.LinearFilter; tex.magFilter = THREE.LinearFilter;
      tex.needsUpdate = true;
      return tex;
    } catch (e) {
      console.warn(e);
      return null;
    }
  }

  // compone lo scatto: anteprima senza le luci aggiunte + luci aggiunte in path tracing
  composeShot(add: THREE.Texture | null): HTMLCanvasElement | null {
    const s = this.snapshot;
    if (!s) return null;
    const hidden: THREE.Light[] = [];
    const builtPT = !!(this.built && add);
    if (add && !builtPT) {
      for (const o of this.lightObjs.values()) if (o.state.origin === 'aggiunta' && o.raster.visible) { o.raster.visible = false; hidden.push(o.raster); }
      // luce indiretta stimata solo dalle luci rimaste (quella delle aggiunte è nel path tracing)
      this.snapshot = { ...s, lights: s.lights.filter((L) => L.origin !== 'aggiunta') };
      this.updateIndirect();
      this.snapshot = s;
    }
    const u = this.quadMat.uniforms;
    const W = this.rt.width, H = this.rt.height;
    const out = new THREE.WebGLRenderTarget(W, H, { type: THREE.UnsignedByteType });
    let canvas: HTMLCanvasElement | null = null;
    try {
      this.camera.updateMatrixWorld();
      if (builtPT) {
        // l'immagine è tutta nel path tracing
        u.tDiffuse.value = add;
      } else {
        this.renderer.setRenderTarget(this.rt);
        this.renderer.render(this.scene, this.camera);
        this.updateRelight();
        u.tAdd.value = add; u.addW.value = add ? 1 : 0;
      }
      const prevMask = u.maskAlpha.value; u.maskAlpha.value = 1;
      const prevFc = u.falseColor.value; u.falseColor.value = 0;
      const prevAo = u.aoW.value; u.aoW.value = builtPT ? 0 : (this.renderAO() ? this.aoStrength : 0);
      this.present(out);
      u.maskAlpha.value = prevMask; u.falseColor.value = prevFc; u.aoW.value = prevAo;
      const px = new Uint8Array(W * H * 4);
      this.renderer.readRenderTargetPixels(out, 0, 0, W, H, px);
      const fr = this.frameRect;
      const x0 = Math.round(fr.x0 * W), y0 = Math.round(fr.y0 * H);
      const w = Math.max(1, Math.round((fr.x1 - fr.x0) * W)), h = Math.max(1, Math.round((fr.y1 - fr.y0) * H));
      canvas = document.createElement('canvas');
      canvas.width = w; canvas.height = h;
      const ctx = canvas.getContext('2d')!;
      const img = ctx.createImageData(w, h);
      // il buffer è dal basso verso l'alto; il rettangolo del formato è in coordinate UV (y in basso)
      for (let y = 0; y < h; y++) {
        const src = ((y0 + h - 1 - y) * W + x0) * 4;
        img.data.set(px.subarray(src, src + w * 4), y * w * 4);
      }
      for (let i = 3; i < img.data.length; i += 4) img.data[i] = 255;
      ctx.putImageData(img, 0, 0);
    } catch (e) {
      console.warn(e);
    } finally {
      this.renderer.setRenderTarget(null);
      out.dispose();
      u.tAdd.value = null; u.addW.value = 0;
      u.tDiffuse.value = this.rt.texture;
      if (this.tmpRT) { this.tmpRT.dispose(); this.tmpRT = null; } else add?.dispose();
      for (const l of hidden) l.visible = true;
      if (add && !builtPT) this.updateIndirect();
      this.dirty = true;
    }
    return canvas;
  }

  cancelShot() {
    if (!this.shot) return;
    const sh = this.shot;
    this.finishShot(sh.ptLights, (sh as any).prevBg);
    sh.resolve(null);
  }

  finishShot(ptLights: THREE.Group, prevBg: any) {
    this.shotRestore?.(); this.shotRestore = null;
    this.scene.remove(ptLights);
    ptLights.traverse((o: any) => o.dispose?.());
    this.scene.add(this.rasterLights);
    this.scene.background = prevBg;
    this.ambient.visible = true;
    this.renderer.toneMapping = THREE.NoToneMapping;
    this.renderer.toneMappingExposure = 1;
    this.shot = null;
    this.dirty = true;
  }

  // regia: com'è l'inquadratura di adesso (taglio sulla persona, altezza, obiettivo)
  describeShot(): { size: string; angle: string; lens: string; text: string } {
    const c = this.cam;
    const sensor = SENSORS.find((x) => x.id === (c?.sensor || 's35')) || SENSORS[0];
    const focal = Math.round(c?.focal || 24);
    const eq = focal * (36 / sensor.width);
    const lens = `${focal} mm${eq < 27 ? ' grandangolo' : eq > 80 ? ' tele' : ''}`;
    this.camera.updateMatrixWorld();
    const fr = this.frameRect;
    const fy0 = fr.y0 * 2 - 1, fy1 = fr.y1 * 2 - 1, fx0 = fr.x0 * 2 - 1, fx1 = fr.x1 * 2 - 1;
    const ndc = (v: THREE.Vector3) => v.clone().project(this.camera);
    const inFront = (v: THREE.Vector3) => v.clone().applyMatrix4(this.camera.matrixWorldInverse).z < -0.05;
    // la persona inquadrata più vicina
    let best: { id: string; d: number } | null = null;
    for (const [id] of this.people) {
      const h = this.jointWorld(id, 'head');
      if (!h || !inFront(h)) continue;
      const n = ndc(h);
      if (n.x < fx0 || n.x > fx1 || n.y < fy0 - 0.25 || n.y > fy1 + 0.6) continue;
      const d = h.distanceTo(this.camera.position);
      if (!best || d < best.d) best = { id, d };
    }
    const pitch = THREE.MathUtils.radToDeg(this.pitch);
    let size = '', angle = '';
    if (best) {
      const J = (n: string) => this.jointWorld(best!.id, n);
      const head = J('head')!, chest = J('chest'), hips = J('hips'), knee = J('knee_l'), ankle = J('ankle_l');
      const top = head.clone().add(new THREE.Vector3(0, 0.14, 0));
      const chin = head.clone().add(new THREE.Vector3(0, -0.07, 0));
      const lows = [ankle, J('ankle_r'), J('knee_r'), knee, hips].filter(Boolean) as THREE.Vector3[];
      const feet = new THREE.Vector3(head.x, Math.max(0, Math.min(...lows.map((v) => v.y)) - 0.08), head.z);
      const y = (v: THREE.Vector3 | null) => (v && inFront(v) ? ndc(v).y : -9);
      const yb = fy0;
      const yt = y(top), yf = y(feet);
      if (yb <= yf) {
        const frac = (yt - yf) / (fy1 - fy0);
        size = frac > 0.55 ? 'Figura intera' : frac > 0.22 ? 'Campo medio' : 'Campo lungo';
      } else if (yb < y(knee)) size = 'Piano americano';
      else if (yb < y(hips ? hips.clone().add(new THREE.Vector3(0, 0.08, 0)) : null)) size = 'Mezza figura';
      else if (yb < y(chest)) size = 'Primo piano';
      else if (yb < y(chin) || yt < fy1) size = 'Primissimo piano';
      else size = 'Dettaglio';
      const eye = head.y + 0.03;
      const dy = this.camera.position.y - eye;
      angle = pitch < -55 ? 'a picco' : dy > 0.35 || pitch < -18 ? "dall'alto" : dy < -0.35 || pitch > 15 ? 'dal basso' : 'altezza occhi';
    } else angle = pitch < -55 ? 'a picco' : pitch < -18 ? "dall'alto" : pitch > 15 ? 'dal basso' : '';
    const text = [size, angle, lens].filter(Boolean).join(' · ');
    return { size, angle, lens, text };
  }

  // regia: la stessa inquadratura vista con obiettivi diversi (anteprima veloce)
  lensStrip(focals: number[], width = 360): { focal: number; url: string; text: string }[] {
    const s = this.snapshot;
    if (!s || this.shot) return [];
    const prev = s.cam;
    const out: { focal: number; url: string; text: string }[] = [];
    try {
      for (const f of focals) {
        s.cam = { ...prev, focal: f };
        this.updateLens();
        const cv = this.grabPreview();
        const t = document.createElement('canvas');
        t.width = width; t.height = Math.max(2, Math.round((width * cv.height) / cv.width));
        t.getContext('2d')!.drawImage(cv, 0, 0, t.width, t.height);
        out.push({ focal: f, url: t.toDataURL('image/jpeg', 0.82), text: this.describeShot().size });
      }
    } finally {
      s.cam = prev;
      this.updateLens();
      this.dirty = true;
    }
    return out;
  }

  // anteprima: copia il canvas corrente (inquadratura)
  grabPreview(): HTMLCanvasElement {
    this.dirty = true;
    this.tick();
    const cv = this.renderer.domElement;
    const fr = this.frameRect;
    const sx = Math.round(fr.x0 * cv.width), sy = Math.round(fr.y0 * cv.height);
    const sw = Math.round((fr.x1 - fr.x0) * cv.width), sh = Math.round((fr.y1 - fr.y0) * cv.height);
    const out = document.createElement('canvas');
    out.width = sw; out.height = sh;
    out.getContext('2d')!.drawImage(cv, sx, sy, sw, sh, 0, 0, sw, sh);
    return out;
  }

  dispose() {
    this.disposed = true;
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}

function blurCanvas(src: HTMLCanvasElement, w: number) {
  const h = Math.max(2, Math.round((w * src.height) / src.width));
  const small = document.createElement('canvas'); small.width = w; small.height = h;
  const sctx = small.getContext('2d')!;
  sctx.filter = 'blur(2.5px)';
  // margine per evitare bordi scuri della sfocatura
  sctx.drawImage(src, -4, -4, w + 8, h + 8);
  return small;
}

function averageColor(c: HTMLCanvasElement) {
  const s = document.createElement('canvas'); s.width = 8; s.height = 8;
  const ctx = s.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(c, 0, 0, 8, 8);
  const d = ctx.getImageData(0, 0, 8, 8).data;
  let r = 0, g = 0, b = 0;
  for (let i = 0; i < 64; i++) { r += srgbToLin(d[i * 4] / 255); g += srgbToLin(d[i * 4 + 1] / 255); b += srgbToLin(d[i * 4 + 2] / 255); }
  return new THREE.Color(r / 64, g / 64, b / 64);
}

// ---------------- alette (bandiere) ----------------
// media robusta della luminanza (senza il 3% più brillante)
function robustMean(buf: Float32Array, n: number) {
  const l = new Float32Array(n);
  for (let i = 0; i < n; i++) l[i] = 0.2126 * buf[i * 4] + 0.7152 * buf[i * 4 + 1] + 0.0722 * buf[i * 4 + 2];
  l.sort();
  const m = Math.floor(n * 0.97);
  let a = 0;
  for (let i = 0; i < m; i++) a += l[i];
  return m ? a / m : 0;
}

// Khronos PBR Neutral, come nell'anteprima
function neutralTM(r: number, g: number, b: number): [number, number, number] {
  const startCompression = 0.8 - 0.04, desaturation = 0.15;
  const x = Math.min(r, g, b);
  const offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
  r -= offset; g -= offset; b -= offset;
  const peak = Math.max(r, g, b);
  if (peak < startCompression) return [r, g, b];
  const d = 1 - startCompression;
  const newPeak = 1 - (d * d) / (peak + d - startCompression);
  r *= newPeak / peak; g *= newPeak / peak; b *= newPeak / peak;
  const f = 1 - 1 / (desaturation * (peak - newPeak) + 1);
  return [r * (1 - f) + newPeak * f, g * (1 - f) + newPeak * f, b * (1 - f) + newPeak * f];
}
function linToSrgb8(v: number) {
  v = Math.min(1, Math.max(0, v));
  return Math.round((v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055) * 255);
}

// toglie i puntini isolati (fireflies) rimasti dal path tracing, sul buffer lineare
function defirefly(buf: Float32Array, W: number, H: number) {
  for (let i = 0; i < buf.length; i++) if (!Number.isFinite(buf[i])) buf[i] = 0; // campioni rovinati
  const lum = new Float32Array(W * H);
  for (let i = 0; i < W * H; i++) lum[i] = 0.2126 * buf[i * 4] + 0.7152 * buf[i * 4 + 1] + 0.0722 * buf[i * 4 + 2];
  const nb = new Float32Array(8);
  for (let y = 1; y < H - 1; y++) for (let x = 1; x < W - 1; x++) {
    const i = y * W + x;
    let n = 0;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) if (dx || dy) nb[n++] = lum[i + dy * W + dx];
    nb.sort();
    const med = (nb[3] + nb[4]) / 2;
    if (lum[i] > med * 3 + 1e-4 && lum[i] > nb[6] * 1.5) {
      const k = lum[i] > 0 ? (nb[6] / lum[i]) : 0;
      for (let c = 0; c < 3; c++) buf[i * 4 + c] *= k;
    }
  }
}

// luminanza lineare media di una tela (miniatura)
function meanLinear(cv: HTMLCanvasElement) {
  const c = document.createElement('canvas'); c.width = 32; c.height = 24;
  const x = c.getContext('2d', { willReadFrequently: true })!;
  x.drawImage(cv, 0, 0, 32, 24);
  const d = x.getImageData(0, 0, 32, 24).data;
  const lin = (v: number) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  let m = 0;
  for (let i = 0; i < 32 * 24; i++) m += 0.2126 * lin(d[i * 4]) + 0.7152 * lin(d[i * 4 + 1]) + 0.0722 * lin(d[i * 4 + 2]);
  return m / (32 * 24);
}

const doorMat = new THREE.MeshStandardMaterial({ color: 0x0b0b0b, roughness: 0.6, metalness: 0.2, side: THREE.DoubleSide });
function makeDoors() {
  const g = new THREE.Group();
  g.name = 'alette';
  for (const name of ['top', 'bottom', 'left', 'right']) {
    const hinge = new THREE.Group(); hinge.name = name;
    const leaf = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), doorMat);
    leaf.castShadow = true; leaf.receiveShadow = false;
    leaf.name = 'leaf';
    hinge.add(leaf);
    g.add(hinge);
  }
  return g;
}

function updateDoors(g: THREE.Group, L: LightState) {
  const pos = new THREE.Vector3(...L.position), tgt = new THREE.Vector3(...L.target);
  g.position.copy(pos);
  // +Z locale verso il bersaglio
  const m = new THREE.Matrix4().lookAt(tgt, pos, new THREE.Vector3(0, 1, 0));
  g.quaternion.setFromRotationMatrix(m);
  const fx = fixtureById(L.fixtureId);
  const r = Math.max(0.08, (fx.radius || 0.06) * 1.6); // mezza apertura del frontale
  const d = 0.1;               // distanza del frontale dalla sorgente
  const len = r * 1.5;          // lunghezza dell'aletta
  const conf: Record<string, { axis: 'x' | 'y'; sign: number; v: number }> = {
    top: { axis: 'x', sign: 1, v: L.barnDoors.top },
    bottom: { axis: 'x', sign: -1, v: L.barnDoors.bottom },
    left: { axis: 'y', sign: 1, v: L.barnDoors.left },
    right: { axis: 'y', sign: -1, v: L.barnDoors.right },
  };
  for (const hinge of g.children) {
    const c = conf[hinge.name];
    const leaf = hinge.getObjectByName('leaf') as THREE.Mesh;
    // apertura: 0 = aperta a 55° verso l'esterno, 90 = chiusa davanti al fascio
    const open = THREE.MathUtils.degToRad(55);
    const closed = THREE.MathUtils.degToRad(-88);
    const a = open + (closed - open) * (c.v / 90);
    hinge.rotation.set(0, 0, 0);
    if (c.axis === 'x') {
      hinge.position.set(0, c.sign * r, d);
      hinge.rotation.x = -c.sign * a;
      leaf.scale.set(2 * r, len, 1);
      leaf.position.set(0, 0, len / 2);
      leaf.rotation.set(Math.PI / 2, 0, 0);
    } else {
      hinge.position.set(c.sign * r, 0, d);
      hinge.rotation.y = c.sign * a;
      leaf.scale.set(len, 2 * r, 1);
      leaf.position.set(0, 0, len / 2);
      leaf.rotation.set(0, Math.PI / 2, 0);
    }
  }
}

// ---------------- oggetti di scena ----------------
export const PROP_KINDS: { id: PropState['kind']; name: string; size: [number, number] }[] = [
  { id: 'bandiera', name: 'Bandiera', size: [0.6, 0.9] },
  { id: 'bianco', name: 'Pannello bianco', size: [1.2, 1.2] },
  { id: 'nero', name: 'Pannello nero', size: [1.2, 1.2] },
  { id: 'diffusore', name: 'Telaio diffusione', size: [1.2, 1.2] },
];

function buildProp(p: PropState) {
  const g = new THREE.Group();
  g.userData.propId = p.id;
  let mat: THREE.Material;
  if (p.kind === 'bianco') mat = new THREE.MeshStandardMaterial({ color: 0xf2f2ef, roughness: 1, side: THREE.DoubleSide });
  else if (p.kind === 'diffusore') mat = new THREE.MeshStandardMaterial({ color: 0xf4f4f2, roughness: 1, side: THREE.DoubleSide, transparent: true, opacity: 0.8 });
  else mat = new THREE.MeshStandardMaterial({ color: 0x0a0a0a, roughness: 0.95, side: THREE.DoubleSide });
  const panel = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
  panel.name = 'pannello';
  panel.castShadow = p.kind !== 'diffusore';
  panel.receiveShadow = true;
  panel.userData.propId = p.id;
  g.add(panel);
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 1, 8), new THREE.MeshStandardMaterial({ color: 0x333333, metalness: 0.6, roughness: 0.4 }));
  pole.name = 'palo';
  pole.castShadow = true;
  pole.userData.propId = p.id;
  g.add(pole);
  return g;
}

// riflettanza media della stanza costruita (per la luce indiretta stimata dell'anteprima)
const WALL_RHO: Record<string, number> = { bianco: 0.72, grigio: 0.42, sabbia: 0.55, salvia: 0.36, terracotta: 0.2, notte: 0.05, nero: 0.03, mattoni: 0.18 };
const FLOOR_RHO: Record<string, number> = { rovere: 0.35, noce: 0.1, cemento: 0.3, piastrelle: 0.6, marmo: 0.7, moquette: 0.15 };
const FLOOR_TINT: Record<string, THREE.Color> = {
  rovere: new THREE.Color(1.08, 0.97, 0.85), noce: new THREE.Color(1.06, 0.97, 0.9), moquette: new THREE.Color(1, 1, 1),
  cemento: new THREE.Color(1, 1, 0.98), piastrelle: new THREE.Color(1.02, 1, 0.97), marmo: new THREE.Color(1, 1, 1),
};
function builtReflectance(r: RoomSpec) {
  const Aw = 2 * (r.width + r.depth) * r.height, Af = r.width * r.depth;
  return Math.min(0.75, ((WALL_RHO[r.wall] ?? 0.5) * Aw + (FLOOR_RHO[r.floor] ?? 0.3) * Af + 0.78 * Af) / (Aw + 2 * Af));
}
