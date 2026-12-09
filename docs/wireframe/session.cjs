// A scripted wireframe session on the running app (dev build, fresh Model B document); screenshots each step.
// Usage: NODE_PATH=$(npm root -g) node docs/wireframe/session.cjs docs/wireframe/evidence
const { chromium } = require('playwright');
(async () => {
  const out = process.argv[2] || '.';
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1200, height: 800 }, deviceScaleFactor: 2 });
  const errs = []; p.on('console', m => m.type() === 'error' && errs.push(m.text())); p.on('pageerror', e => errs.push(e.message));
  await p.goto('http://127.0.0.1:5173/');
  await p.waitForSelector('#views button');
  await p.waitForTimeout(800);
  const at = (xyz) => p.evaluate((q) => { const s = window.oak.screen(q); return [s.x, s.y]; }, xyz);
  const click = async (xyz) => { const [x, y] = await at(xyz); await p.mouse.move(x, y, { steps: 3 }); await p.mouse.click(x, y); await p.waitForTimeout(250); };
  const settle = () => p.waitForResponse(r => r.url().includes('/api/') && r.request().method() !== 'GET').then(() => p.waitForTimeout(400));
  const shot = async (n) => { await p.waitForTimeout(300); await p.screenshot({ path: `${out}/${n}.png` }); console.log(n, '|', await p.textContent('#status'), '|', (await p.textContent('#panel')).replace(/\s+/g, ' ')); };
  const button = (t) => p.click(`button:text-is("${t}"), button[aria-label="${t} view"], button[aria-label="${t}"]`);
  const type = async (name, v) => { const r = settle(); await p.fill(`#panel input[aria-label^="${name}"]`, String(v)); await p.press(`#panel input[aria-label^="${name}"]`, 'Enter'); await r; };

  await shot('0_views_toolbar');
  await button('Front'); await p.waitForTimeout(400);
  await shot('1_wireframe');
  await button('Draw timber');
  await click([0, 0, 1900]);                    // on P1, 600 below the corner N1
  const [mx, my] = await at([600, 0, 2500]); await p.mouse.move(mx, my, { steps: 5 });
  await shot('2_drawing_brace');
  let r = settle(); await p.mouse.click(mx, my); await r;   // on B1, 600 from N1
  await button('Select');
  await click([300, 0, 2200]);                  // the brace
  await shot('3_brace_selected');
  await type('angle', 60);                      // drop is locked: the run follows
  await shot('4_angle_60_drop_locked');
  r = settle(); await p.click('#panel button[aria-label="lock run"]'); await r;
  await type('drop', 800);                      // run is locked now: the angle follows
  await shot('5_run_locked_drop_800');
  await click([0, 0, 1000]);                    // P1
  await type('thickness', 250);
  await shot('6_P1_thickness_250');
  await click([1500, 0, 2500]);                 // B1
  await type('length', 3500);                   // the open end N3 goes out; the corner stays
  await shot('6b_B1_length_3500');
  await button('Measure');
  await click([0, 0, 0]);                       // N2, the post's foot
  await click([0, 0, 2500]);                    // N1, the corner
  await shot('6c_measure_N2_N1');
  await type('distance', 2700);                 // N1 rises: the plates stay level and come with it
  await shot('6d_measure_typed_2700');
  await button('Select');
  await button('Draw timber');                  // a rafter: sloping, but not a corner triangle
  await click([1500, 0, 2700]);                 // on B1
  r = settle(); await click([2500, 0, 3400]); await r;
  await button('Select');
  await click([2000, 0, 3050]);
  await type('pitch', 45);                      // run locked: the rise follows
  await shot('6e_rafter_pitch_45');
  await button('Top'); await p.waitForTimeout(400);
  await button('Draw timber');
  await click([3500, 0, 2700]);                 // N3, the end of B1: sets the plane at the plates' height
  r = settle(); await click([0, 3000, 2700]); await r;   // N4, the end of B2: a tie across the corner
  await button('Select');
  await shot('7_top_tie_N3_N4');
  await button('3D'); await p.waitForTimeout(400); await shot('8_3D');
  console.log('errors:', JSON.stringify(errs));
  await b.close();
})();
