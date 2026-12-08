// A scripted drawing session on the running app (dev build, fresh Model B document); screenshots each step.
// Usage: NODE_PATH=$(npm root -g) node docs/phase4/draw_session.cjs docs/phase4/evidence
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2] || '.';
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 2 });
  const errs = []; p.on('console', m => m.type() === 'error' && errs.push(m.text())); p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://127.0.0.1:5173/');
  await p.waitForSelector('#views button');
  await p.waitForTimeout(800);
  const at = (xyz, dx = 0, dy = 0) => p.evaluate(([q, dx, dy]) => { const s = window.oak.screen(q); return [s.x + dx, s.y + dy]; }, [xyz, dx, dy]);
  const click = async (xyz, dx = 0, dy = 0) => { const [x, y] = await at(xyz, dx, dy); await p.mouse.move(x, y, { steps: 3 }); await p.mouse.click(x, y); await p.waitForTimeout(250); };
  const settle = () => p.waitForResponse(r => r.url().includes('/api/members')).then(() => p.waitForTimeout(400));
  const shot = async (n) => { await p.waitForTimeout(300); await p.screenshot({ path: `${out}/${n}.png` }); console.log(n, '|', await p.textContent('#status')); };
  const button = (t) => p.click(`button:text-is("${t}")`);

  await button('wall X'); await p.waitForTimeout(400);
  await button('Draw timber');
  await click([3000, 0, 0], 3, -2);            // a little off the grid point: it should land on 3000, 0
  let r = settle(); await click([3000, 0, 2400], -2, 3); await r;
  await click([0, 0, 1600]);                   // brace: on the post's axis ...
  const [mx, my] = await at([900, 0, 2400]); await p.mouse.move(mx, my, { steps: 5 }); await shot('1_drawing_brace');
  r = settle(); await p.mouse.click(mx, my); await r;   // ... to the plate's underside
  await shot('2_post_and_brace_drawn');

  await button('Select');
  await click([1500, 0, 2500]);               // B1
  await shot('3_B1_selected');
  const [ex, ey] = await at([3000, 0, 2500]); const [tx, ty] = await at([3600, 0, 2500]);
  r = settle();
  await p.mouse.move(ex, ey); await p.mouse.down(); await p.mouse.move(tx, ty, { steps: 8 }); await p.mouse.up();
  await r; await shot('4_B1_end_dragged_600');

  await click([450, 0, 2000]);                // the brace
  r = settle(); await button('150 × 100'); await r;
  await shot('5_brace_150x100');

  await button('Draw timber');
  await click([1000, 0, 500]); r = settle(); await click([2000, 0, 500]); await r;
  await button('Select'); await click([1500, 0, 500]);
  r = settle(); await p.keyboard.press('Delete'); await r;
  await shot('6_stray_timber_deleted');

  await button('3D'); await p.waitForTimeout(400); await shot('7_3D');
  console.log('errors:', JSON.stringify(errs));
  await b.close();
})();
