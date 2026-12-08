const { chromium } = require('playwright');
const zlib = require('zlib');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 1 });
  let body = null;
  page.on('request', r => { if (r.url().includes('/build')) body = r.postDataBuffer(); });
  await page.goto('https://btlwebviewer.lignocam.com/', { waitUntil: 'networkidle', timeout: 60000 });
  await (await page.$('input[type=file]')).setInputFiles(process.argv[2]);
  await page.waitForTimeout(6000);
  if (body) { const txt = zlib.gunzipSync(body).toString(); console.log('BUILD BODY (' + txt.length + ' chars):\n' + txt.slice(0, 3000)); }
  // expand tree nodes
  for (const n of ['0 Beam', '1 Beam', '2 Beam']) {
    const el = page.getByText(n, { exact: true }).first();
    const box = await el.boundingBox(); await page.mouse.click(box.x - 30, box.y + box.height / 2); await page.waitForTimeout(500);
  }
  await page.screenshot({ path: 'tree.png' });
  // zoom on corner
  await page.mouse.move(470, 378);
  for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, -300); await page.waitForTimeout(150); }
  await page.waitForTimeout(1500);
  await page.screenshot({ path: 'corner_zoom.png' });
  await browser.close();
})();
