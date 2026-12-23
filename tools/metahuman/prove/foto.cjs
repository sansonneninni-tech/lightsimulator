// foglio di prova: ogni riga un personaggio visto davanti, di tre quarti, di profilo e da dietro.
// uso (con npm run dev acceso): node tools/metahuman/prove/foto.cjs foglio.png '[{"f":"donna","top":"felpa","bottom":"gonna","hair":"medi"}]' [testa]
// campi: f donna|uomo, k chiara|media|scura, top, bottom, shoes, hair, hairColor, beard, race, age, weight, muscle ... (tipo Look in src/engine/human.ts)
const { chromium } = require('playwright');
(async () => {
  const [, , out = 'foglio.png', l = '[{"f":"donna"}]', testa] = process.argv;
  const L = JSON.parse(l).flatMap((o) => [0, 0.75, 1.57, 3.14].map((a) => ({ shoes: 'sneakers', ...o, a })));
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1000, height: 700 } });
  let errori = 0;
  p.on('pageerror', (e) => { errori++; console.log('ERRORE', e.message); });
  p.on('response', (r) => { if (r.status() >= 400 && !/favicon/.test(r.url())) { errori++; console.log(r.status(), r.url()); } });
  await p.goto(`${process.env.URL_APP || 'http://localhost:5173'}/tools/metahuman/prove/figure.html?s=${testa ? 480 : 420}&c=4${testa ? '' : '&body=1'}&l=${encodeURIComponent(JSON.stringify(L))}`);
  await p.waitForFunction(() => document.title === 'ok', null, { timeout: 240000 });
  await (await p.$('canvas')).screenshot({ path: out });
  console.log(out, errori ? `${errori} errori` : 'senza errori');
  await b.close(); process.exit(errori ? 1 : 0);
})();
