// Avvia con il server di sviluppo acceso (npx vite --port 5199)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage();
  p.on('console', (m) => console.log(m.text()));
  await p.goto(process.env.DEV || 'http://localhost:5199/');
  const res = await p.evaluate(async () => (await import('/tools/thumbs/thumbs.ts')).renderAll());
  const dir = path.join(__dirname, '../../public/catalog/th');
  for (const [id, url] of Object.entries(res)) fs.writeFileSync(path.join(dir, `p-${id}.webp`), Buffer.from(url.split(',')[1], 'base64'));
  console.log(Object.keys(res).length, 'miniature');
  await b.close();
})();
