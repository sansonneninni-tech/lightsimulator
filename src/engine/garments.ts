// Corpo e abiti dei personaggi realistici: maglie .capo (tools/metahuman/garments.py) già adattate a
// donna e uomo, tessuti composti nell'app dal colore e dalla fantasia scelti.
import * as THREE from 'three';
import type { Look } from './human';

type Fig = 'uomo' | 'donna';
export type Capo = { n: number; pos: Float32Array; nor: Float32Array; uv: Float32Array; idx: Uint32Array; ji: Uint8Array; jw: Uint8Array; joints: string[]; metri: number; mask: Uint8Array; weld: Int32Array; near?: Int32Array };

export async function gunzip(b: ArrayBuffer): Promise<ArrayBuffer> {
  const h = new Uint8Array(b, 0, 2);
  if (h[0] !== 0x1f || h[1] !== 0x8b) return b; // qualche server la decomprime da sé
  return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}

export function readCapo(b: ArrayBuffer): Capo {
  const hl = new DataView(b).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, hl)));
  const n = h.n as number, up = (x: number) => Math.ceil(x / 4) * 4;
  let at = 4 + hl;
  const qp = new Uint16Array(b, at, n * 3); at += up(n * 6);
  const qu = new Uint16Array(b, at, n * 2); at += n * 4;
  const di = new Int32Array(b, at, h.t * 3); at += h.t * 12;
  const qn = new Int8Array(b, at, n * 3); at += up(n * 3);
  const qj = new Uint8Array(b, at, n * 4); at += n * 4;
  const qw = new Uint8Array(b, at, n * 4); at += n * 4;
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), uv = new Float32Array(n * 2), ji = new Uint8Array(n * 4), jw = new Uint8Array(n * 4), idx = new Uint32Array(h.t * 3);
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++) { pos[i * 3 + c] = h.lo[c] + (qp[c * n + i] / 65535) * (h.hi[c] - h.lo[c]); nor[i * 3 + c] = qn[c * n + i] / 127; }
    for (let c = 0; c < 2; c++) uv[i * 2 + c] = h.ulo[c] + (qu[c * n + i] / 65535) * (h.uhi[c] - h.ulo[c]);
    for (let c = 0; c < 4; c++) { ji[i * 4 + c] = qj[c * n + i]; jw[i * 4 + c] = qw[c * n + i]; }
  }
  let a = 0;
  for (let i = 0; i < idx.length; i++) idx[i] = a += di[i];
  // i punti doppi delle cuciture contano come uno solo nel rifare le normali
  const weld = new Int32Array(n), seen = new Map<string, number>();
  for (let i = 0; i < n; i++) { const k = `${qp[i]},${qp[n + i]},${qp[2 * n + i]}`; let v = seen.get(k); if (v === undefined) seen.set(k, v = seen.size); weld[i] = v; }
  return { n, pos, nor, uv, idx, ji, jw, joints: h.joints, metri: h.metri, mask: new Uint8Array(b, at), weld };
}

// ---------------------------------------------------------------- catalogo
export type Fantasia = 'unita' | 'jeans' | 'righe' | 'quadri' | 'melange' | 'pelle';
/** f: file della maglia; t: file delle texture; dentro: si infila nei pantaloni */
type Voce = { id: string; name: string; f?: string; t?: string; color: string; pat?: Fantasia; col?: boolean; dentro?: boolean; solo?: Fig; /** texture solo per l'uomo: alla donna il capo ha un'altra maglia */ tu?: boolean; rough?: number };
export const SOPRA: Voce[] = [
  { id: '', name: 'Senza', color: '#fff' },
  { id: 'maglietta', name: 'T-shirt', t: 'maglietta', tu: true, color: '#e8e6e1' }, { id: 'camicia', name: 'Camicia', t: 'camicia', color: '#dfe6ee', dentro: true }, { id: 'camicia-corta', name: 'Camicia corta', t: 'camicia', color: '#c9d3c4', dentro: true },
  { id: 'canotta', name: 'Canotta', color: '#2b2b2e', dentro: true }, { id: 'aderente', name: 'Maglia aderente', color: '#3a3f4a', dentro: true }, { id: 'sport', name: 'Top sportivo', color: '#26272b', solo: 'donna', dentro: true },
  { id: 'felpa', name: 'Felpa', t: 'giacca', color: '#7d8087', pat: 'melange' }, { id: 'giacca', name: 'Giacca tecnica', t: 'giacca', color: '#3d4a3c', col: true, rough: 0.6 }, { id: 'blazer', name: 'Giacca elegante', t: 'blazer', color: '#23252b', col: true },
];
export const SOTTO: Voce[] = [
  { id: '', name: 'Senza', color: '#fff' },
  { id: 'jeans', name: 'Jeans', f: 'pantaloni', t: 'pantaloni', color: '#33496a', pat: 'jeans' }, { id: 'pantaloni', name: 'Pantaloni', t: 'pantaloni', color: '#2c2d33' }, { id: 'cargo', name: 'Cargo', t: 'cargo', color: '#4b4a3c' }, { id: 'leggings', name: 'Leggings', color: '#1d1e22', rough: 0.62 },
  { id: 'bermuda', name: 'Bermuda', t: 'pantaloni', color: '#a8977c' }, { id: 'pantaloncini', name: 'Pantaloncini', t: 'pantaloncini', color: '#34415a' }, { id: 'ciclisti', name: 'Ciclisti', color: '#1d1e22', rough: 0.62 },
  { id: 'minigonna', name: 'Minigonna', color: '#5a2730', solo: 'donna' }, { id: 'gonna', name: 'Gonna', color: '#38424f', solo: 'donna' }, { id: 'gonna-lunga', name: 'Gonna lunga', color: '#6d5a4d', solo: 'donna' },
];
export const SCARPE: Voce[] = [
  { id: '', name: 'Piedi nudi', color: '#fff' },
  { id: 'stringate', name: 'Stringate', t: 'stringate', color: '#5b3522', pat: 'pelle' }, { id: 'ballerine', name: 'Basse', t: 'ballerine', color: '#1d1c1e', pat: 'pelle' }, { id: 'scarponi', name: 'Scarponi', t: 'scarponi', color: '#54402c', col: true, pat: 'pelle' },
];
export const FANTASIE: [Fantasia, string][] = [['unita', 'Tinta unita'], ['righe', 'Righe'], ['quadri', 'Quadri'], ['melange', 'Melange'], ['jeans', 'Denim']];
export const COLORI: [string, string][] = [['#efede8', 'Bianco'], ['#1b1c1f', 'Nero'], ['#7d8087', 'Grigio'], ['#26324a', 'Blu notte'], ['#33496a', 'Denim'], ['#8fb0cf', 'Celeste'], ['#7a2430', 'Bordeaux'], ['#b8433a', 'Rosso'], ['#4b5a3c', 'Verde oliva'], ['#c9a24a', 'Senape'], ['#b99a78', 'Cammello'], ['#5b3a28', 'Marrone'], ['#d9a9a4', 'Rosa'], ['#6b5a86', 'Viola']];

// aspetti salvati con gli abiti di prima: ognuno trova il capo nuovo più vicino
const V_SOPRA: Record<string, string> = { male_casualsuit01: 'camicia', male_casualsuit02: 'aderente', male_casualsuit03: 'camicia', male_casualsuit04: 'maglietta', male_casualsuit05: 'giacca', male_casualsuit06: 'maglietta', male_elegantsuit01: 'blazer', male_worksuit01: 'felpa', female_casualsuit01: 'maglietta', female_casualsuit02: 'canotta', female_elegantsuit01: 'camicia', female_sportsuit01: 'sport' };
const V_SOTTO: Record<string, string> = { male_elegantsuit01: 'pantaloni', female_casualsuit02: 'pantaloncini', female_elegantsuit01: 'gonna', female_sportsuit01: 'leggings' };
const V_SCARPE: Record<string, string> = { shoes01: 'stringate', shoes02: 'scarponi', shoes03: 'scarponi', shoes04: 'stringate', shoes05: 'ballerine', shoes06: 'ballerine' };
const pick = (l: Voce[], id: string, fig: Fig) => l.find((v) => v.id === id && (!v.solo || v.solo === fig)) || l[0];
/** i capi scelti, anche per i progetti salvati prima */
export function outfitOf(look: Look, fig: Fig) {
  const t = look.top ?? look.outfit ?? '', b = look.bottom ?? look.outfit ?? '', whole = t === 'male_worksuit01';
  const top = pick(SOPRA, V_SOPRA[t] ?? t, fig), bot = pick(SOTTO, V_SOTTO[b] ?? (/suit0/.test(b) || whole ? 'jeans' : b), fig), shoes = pick(SCARPE, V_SCARPE[look.shoes] ?? look.shoes, fig);
  const shift = (c: string) => { // tinta e chiarezza dei vecchi cursori
    if (!look.outfitHue && !look.outfitLight) return c;
    const o = new THREE.Color(c), h = { h: 0, s: 0, l: 0 }; o.getHSL(h, THREE.SRGBColorSpace);
    return '#' + o.setHSL((h.h + look.outfitHue / 360 + 1) % 1, look.outfitHue ? Math.max(h.s, 0.25) : h.s, Math.min(0.92, Math.max(0.05, h.l * (1 + look.outfitLight * 0.75))), THREE.SRGBColorSpace).getHexString();
  };
  return {
    top, bot, shoes,
    topColor: look.topColor || shift(t === 'male_casualsuit03' ? '#c9d2df' : top.color), botColor: look.bottomColor || shift(bot.color), shoesColor: look.shoesColor || (look.shoes === 'shoes04' || look.shoes === 'shoes03' ? '#1a1a1c' : shoes.color),
    topPat: (look.topPat as Fantasia) || (t === 'male_casualsuit03' ? 'righe' : top.pat || 'unita'), botPat: (look.bottomPat as Fantasia) || bot.pat || 'unita', shoesPat: 'pelle' as Fantasia,
  };
}

// ---------------------------------------------------------------- tessuti
const rnd = (() => { let s = 7; return () => ((s = (s * 16807) % 2147483647) / 2147483647); })();
let grain: Float32Array | null = null;
const GR = 512;
const noise = () => { if (!grain) { grain = new Float32Array(GR * GR); for (let i = 0; i < grain.length; i++) grain[i] = rnd() * 2 - 1; } return grain; };
const smooth = (g: Float32Array, x: number, y: number) => { const i = Math.floor(x), j = Math.floor(y), f = x - i, h = y - j, at = (a: number, b: number) => g[((b % GR) + GR) % GR * GR + ((a % GR) + GR) % GR], u = f * f * (3 - 2 * f), v = h * h * (3 - 2 * h); return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v; };
const hex = (h: string) => { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };

/** colore del capo: tinta scelta, disegno del tessuto (in misure vere) e ombre delle cuciture dal file */
export function fabric(color: string, pat: Fantasia, metri: number, size: number, detail: ImageData | null, orig: ImageData | null, blazer: boolean) {
  const cv = document.createElement('canvas'); cv.width = cv.height = size;
  const x = cv.getContext('2d')!, im = x.createImageData(size, size), a = im.data, g = noise(), c = hex(color), lum = (c[0] * 0.3 + c[1] * 0.59 + c[2] * 0.11) / 255;
  const alt = lum > 0.5 ? c.map((v) => v * 0.42) : c.map((v) => v + (235 - v) * 0.72);
  const righe = Math.max(2, Math.round(metri / 0.022)), quadri = Math.max(1, Math.round(metri / 0.075)), k = GR / size;
  for (let j = 0, p = 0; j < size; j++) for (let i = 0; i < size; i++, p += 4) {
    const u = i / size, v = j / size;
    let f = 1 + g[(j % GR) * GR + (i % GR)] * 0.035, mix = 0;
    if (pat === 'righe') { const q = (u * righe) % 1; mix = q < 0.16 ? 0.85 : 0; }
    else if (pat === 'quadri') { const q = (u * quadri) % 1, w = (v * quadri) % 1; mix = (q < 0.42 ? 0.42 : 0) + (w < 0.42 ? 0.42 : 0) + (Math.abs(q - 0.71) < 0.02 || Math.abs(w - 0.71) < 0.02 ? 0.3 : 0); mix = Math.min(0.9, mix); }
    else if (pat === 'melange') f += g[(((j >> 1) * 7) % GR) * GR + ((i >> 2) * 3) % GR] * 0.13 + smooth(g, i * k * 0.25, j * k * 0.25) * 0.05;
    else if (pat === 'jeans') f += ((i + j) % 4 < 2 ? 0.07 : -0.07) + g[((j >> 3) * 5 % GR) * GR + (i % GR)] * 0.1 + smooth(g, u * 8, v * 8) * 0.14;
    else if (pat === 'pelle') f += smooth(g, u * 64, v * 64) * 0.035 + smooth(g, u * 16, v * 16) * 0.03;
    if (detail) f *= detail.data[p] / 200;
    let dark = 1, keep = 0;
    if (orig) {
      const L = orig.data[p] * 0.3 + orig.data[p + 1] * 0.59 + orig.data[p + 2] * 0.11;
      if (blazer) keep = Math.min(1, Math.max(0, (L - 62) / 24)); else if (L < 95) dark = 0.42;
    }
    for (let q = 0; q < 3; q++) { let w = (c[q] + (alt[q] - c[q]) * mix) * f * dark; if (keep) w += (orig!.data[p + q] - w) * keep; a[p + q] = w; }
    a[p + 3] = 255;
  }
  x.putImageData(im, 0, 0);
  const t = new THREE.CanvasTexture(cv);
  t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
  return t;
}

// ---------------------------------------------------------------- strati: chi sta sopra nasconde chi sta sotto
const bins = 48;
const ang = (x: number, z: number) => Math.floor(((Math.atan2(x, z) / (2 * Math.PI) + 1) % 1) * bins) % bins;
/** quota del bordo di un capo a ogni angolo attorno al busto (dir 1 = in alto, -1 = in basso) */
export function rim(c: Capo, dir: 1 | -1, cz: number, half: number) {
  const r = new Float32Array(bins).fill(-Infinity * dir);
  for (let i = 0; i < c.n; i++) { const x = c.pos[i * 3]; if (Math.abs(x) > half) continue; const k = ang(x, c.pos[i * 3 + 2] - cz), y = c.pos[i * 3 + 1]; if (y * dir > r[k] * dir) r[k] = y; }
  const med = [...r].filter(isFinite).sort((a, b) => a - b)[Math.floor(bins / 2)] ?? 0;
  return r.map((v) => (isFinite(v) ? v : med));
}
/** infila un capo dentro la vita dell'altro: la stoffa si stringe fino a stare sotto la cintura */
export function tuck(c: Capo, b: Capo, half: number): Capo {
  const top = rim(b, 1, 0, half), rad = new Float32Array(bins).fill(Infinity);
  for (let i = 0; i < b.n; i++) {
    const x = b.pos[i * 3], z = b.pos[i * 3 + 2]; if (Math.abs(x) > half) continue;
    const k = ang(x, z), d = top[k] - b.pos[i * 3 + 1]; if (d < 0.03) rad[k] = Math.min(rad[k], Math.hypot(x, z));
  }
  const fin = [...rad].filter(isFinite), med = fin.sort((p, q) => p - q)[fin.length >> 1] ?? 0.15;
  for (let k = 0; k < bins; k++) if (!isFinite(rad[k])) rad[k] = med;
  { const r0 = rad.slice(), t0 = top.slice(); for (let k = 0; k < bins; k++) for (const d of [-1, 1]) { const q = (k + d + bins) % bins; rad[k] = Math.min(rad[k], r0[q]); top[k] = Math.min(top[k], t0[q]); } }
  const pos = c.pos.slice(), at = (r: Float32Array, u: number) => { const i = Math.floor(u), f = u - i; return r[(i + bins) % bins] * (1 - f) + r[(i + 1 + bins) % bins] * f; };
  for (let i = 0; i < c.n; i++) {
    const x = pos[i * 3], z = pos[i * 3 + 2]; if (Math.abs(x) > half) continue;
    const u = ((Math.atan2(x, z) / (2 * Math.PI) + 1) % 1) * bins - 0.5, up = pos[i * 3 + 1] - at(top, u); if (up > 0.05) continue;
    const r = Math.hypot(x, z), lim = at(rad, u) - 0.008 + Math.max(0, up) * 0.55; if (r > lim) { pos[i * 3] = (x * lim) / r; pos[i * 3 + 2] = (z * lim) / r; }
  }
  return { ...c, pos, near: undefined };
}
/** toglie i triangoli oltre il bordo dell'altro capo (above: quelli sopra la quota) */
export function trim(c: Capo, idx: Uint32Array, edge: Float32Array, above: boolean, cz: number, half: number) {
  const out: number[] = [];
  const hid = (i: number) => { const x = c.pos[i * 3], y = c.pos[i * 3 + 1]; if (Math.abs(x) > half) return false; const e = edge[ang(x, c.pos[i * 3 + 2] - cz)]; return above ? y > e : y < e; };
  for (let t = 0; t < idx.length; t += 3) if (!(hid(idx[t]) && hid(idx[t + 1]) && hid(idx[t + 2]))) out.push(idx[t], idx[t + 1], idx[t + 2]);
  return new Uint32Array(out);
}
