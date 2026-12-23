const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 400, height: 400 } });
  p.on('pageerror', (e) => console.log('ERR', e.message));
  await p.goto('http://localhost:5173/?noao&cap=20');
  await p.getByText('Teatro di posa').click();
  await p.waitForTimeout(2000);
  const out = {};
  for (const f of ['donna', 'uomo']) for (const pose of ['piedi', 'seduto']) {
    await p.evaluate(async ([f, pose]) => {
      const m = await import('/src/engine/mannequin.ts');
      const h = await import('/src/engine/human.ts');
      const s = window.__store.getState(), P = s.people[0];
      s.updatePerson(P.id, { figure: f, pose, joints: m.poseJoints(pose), position: [0, 0, 0], rotationY: 0, look: h.defaultLook(f, 'chiara') });
    }, [f, pose]);
    await p.waitForTimeout(7000);
    out[f + '-' + pose] = await p.evaluate(() => {
      const [, v] = [...window.__engine.people.entries()][0];
      const r = {}, info = {};
      v.obj.updateMatrixWorld(true);
      v.obj.traverse((o) => {
        if (!o.isSkinnedMesh || !o.visible) return;
        info[o.name || o.uuid.slice(0, 4)] = o.skeleton.bones.length;
        const M = o.matrixWorld.clone();
        o.skeleton.bones.forEach((k, i) => {
          if (!k || r[k.name]) return;
          const A = k.matrixWorld.clone().multiply(o.skeleton.boneInverses[i]).multiply(o.bindMatrix);
          r[k.name] = A.toArray();
        });
      });
      return { r, info };
    });
    console.log(f, pose, Object.keys(out[f + '-' + pose].r).length, JSON.stringify(out[f + '-' + pose].info).slice(0, 300));
  }
  fs.writeFileSync('/tmp/work/pose.json', JSON.stringify(out));
  await b.close();
})();
