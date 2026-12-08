// Screenshots every view of the running viewport (backend/tools/serve_model_b.py + `npm run dev` in frontend/).
// Usage: NODE_PATH=$(npm root -g) node docs/phase2/screenshot_views.cjs docs/phase2/evidence
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2] || '.';
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 2 });
  const errs = []; p.on('console', m => m.type() === 'error' && errs.push(m.text())); p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://127.0.0.1:5173/');
  await p.waitForSelector('#views button');
  await p.waitForTimeout(800);
  for (const name of await p.$$eval('#views button', bs => bs.map(b => b.textContent))) {
    await p.click(`#views button:text-is("${name}")`);
    await p.waitForTimeout(500);
    await p.screenshot({ path: `${out}/view_${name.replace(' ', '_')}.png` });
  }
  console.log('status:', JSON.stringify(await p.textContent('#status')), 'errors:', JSON.stringify(errs));
  await b.close();
})();
