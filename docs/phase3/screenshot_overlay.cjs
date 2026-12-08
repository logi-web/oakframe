// Screenshots the reference-side overlay on the running viewport (see docs/phase2/FINDINGS.md "Run it").
// Usage: NODE_PATH=$(npm root -g) node docs/phase3/screenshot_overlay.cjs docs/phase3/evidence
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2] || '.';
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 2 });
  const errs = []; p.on('console', m => m.type() === 'error' && errs.push(m.text())); p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://127.0.0.1:5173/');
  await p.waitForSelector('#views button');
  await p.waitForTimeout(800);
  await p.click('#views button:text-is("Reference sides")');
  await p.waitForTimeout(400);
  await p.screenshot({ path: `${out}/rs_whole.png` });
  const shot = async (name, x, y, steps) => {
    await p.mouse.move(x, y);
    for (let i = 0; i < steps; i++) { await p.mouse.wheel(0, -100); await p.waitForTimeout(40); }
    await p.waitForTimeout(400);
    await p.screenshot({ path: `${out}/${name}.png` });
  };
  await shot('rs_corner_above', 533, 345, 16); // the corner, from the default view
  await p.mouse.move(600, 300); await p.mouse.down(); await p.mouse.move(600, 210, { steps: 10 }); await p.mouse.up(); // orbit to look up from below
  await p.waitForTimeout(400);
  await p.screenshot({ path: `${out}/rs_corner_below.png` });
  await p.click('#views button:text-is("wall X")');
  await p.waitForTimeout(400);
  await p.screenshot({ path: `${out}/rs_wall_X.png` });
  console.log('rs still on:', await p.getAttribute('#views button:text-is("Reference sides")', 'aria-pressed'), 'errors:', JSON.stringify(errs));
  await b.close();
})();
