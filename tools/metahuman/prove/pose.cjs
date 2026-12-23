// il personaggio nell'app vera: in piedi, a braccia alzate, a braccia conserte, seduto. Salva <nome>-0.png ... <nome>-3.png
// uso (con npm run dev acceso): node tools/metahuman/prove/pose.cjs nome '{"figure":"donna","skin":"media","top":"camicia","bottom":"jeans","hair":"lunghi"}'
const { chromium } = require('playwright');
const POSE = [['piedi', {}, 0.3], ['piedi', { shoulder_l: [0, 0, 140], shoulder_r: [0, 0, -140] }, 0.4], ['conserte', {}, 0.4], ['seduto', {}, 0.7]];
(async () => {
  const [, , nome = 'posa', look = '{}'] = process.argv; const L = JSON.parse(look);
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 600, height: 840 } }); let errori = 0;
  p.on('pageerror', (e) => { errori++; console.log('ERRORE', e.message); });
  await p.goto(`${process.env.URL_APP || 'http://localhost:5173'}/?noao&cap=20`);
  await p.getByText('Teatro di posa').click(); await p.waitForTimeout(1500);
  await p.addStyleTag({ content: 'body>*:not(#root){display:none} #root *:not(:has(canvas)):not(canvas){visibility:hidden}' });
  for (const [k, [posa, giunti, giro]] of POSE.entries()) {
    await p.evaluate(async ([posa, giunti, L]) => {
      const m = await import('/src/engine/mannequin.ts'), h = await import('/src/engine/human.ts'), s = window.__store.getState(), f = L.figure || 'donna', sk = L.skin || 'chiara';
      s.updatePerson(s.people[0].id, { figure: f, skin: sk, pose: posa, joints: { ...m.poseJoints(posa), ...giunti }, look: { ...h.defaultLook(f, sk), ...L } });
    }, [posa, giunti, L]);
    await p.waitForTimeout(k ? 2500 : 9000);
    await p.evaluate(([giro]) => {
      const e = window.__engine, V = e.camera.position.constructor, v = [...e.people.values()][0]; let h; v.obj.traverse((o) => { if (o.isBone && o.name === 'pelvis') h = o; });
      const c = new V(); h.getWorldPosition(c); c.y += 0.15; const r = v.obj.rotation.y + giro, l = window.__store.getState().lights[0], P = (a, d, y) => [c.x + Math.sin(r + a) * d, y, c.z + Math.cos(r + a) * d];
      window.__store.setState({ lights: [{ ...l, stops: 1.2, position: P(-0.7, 2.6, 2.4), target: [c.x, c.y, c.z] }, { ...l, id: 'fl', name: 'f', stops: -0.3, position: P(0.9, 2.6, 1.9), target: [c.x, c.y, c.z] }] });
      e.lookFrom(c.clone().add(new V(Math.sin(r) * 1.5, 0.1, Math.cos(r) * 1.5)), c);
    }, [giro]);
    await p.waitForTimeout(1500); await p.screenshot({ path: `${nome}-${k}.png` });
  }
  console.log(nome, errori ? `${errori} errori` : 'senza errori'); await b.close(); process.exit(errori ? 1 : 0);
})();
