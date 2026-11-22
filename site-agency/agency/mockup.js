// node agency/mockup.js <site_dir> <out_dir> slug1 slug2 ...
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [siteDir, outDir, ...slugs] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1400, height: 1100 }, deviceScaleFactor: 1 });
  for (const s of slugs) {
    await p.goto('file://' + path.resolve(siteDir, 'pitch', s, 'index.html'));
    await p.waitForTimeout(2500);
    await (await p.$('.stage')).screenshot({ path: path.join(outDir, s + '.png') });
  }
  await b.close();
})();
