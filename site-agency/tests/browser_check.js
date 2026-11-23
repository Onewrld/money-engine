// Renders every generated page at 3 widths in Chromium and fails on any defect.
//   python3 -m agency.pipeline leads/sample_leads.csv --min-tier C && node tests/browser_check.js output/site
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const root = path.resolve(process.argv[2] || 'output/site');
let BASE = null; // set once the built-in server is listening
const urlFor = f => BASE && f.startsWith(root) ? BASE + '/' + path.relative(root, f).split(path.sep).join('/') : 'file://' + f;
const pages = [];
(function walk(d) { for (const f of fs.readdirSync(d)) { const p = path.join(d, f);
  fs.statSync(p).isDirectory() ? walk(p) : f === 'index.html' && pages.push(p); } })(root);
pages.push(path.resolve('playbook.html'));
(async () => {
  // Serve the site folder over HTTP (like Netlify) from inside this process: nothing left running afterwards.
  const http = require('http');
  const types = { '.html': 'text/html', '.png': 'image/png', '.js': 'text/javascript', '.css': 'text/css' };
  const srv = http.createServer((req, res) => {
    let p = path.join(root, decodeURIComponent(req.url.split('?')[0]));
    if (!p.startsWith(root)) { res.writeHead(403); return res.end(); }
    if (fs.existsSync(p) && fs.statSync(p).isDirectory()) p = path.join(p, 'index.html');
    if (!fs.existsSync(p)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': types[path.extname(p)] || 'application/octet-stream' });
    fs.createReadStream(p).pipe(res);
  });
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  BASE = 'http://127.0.0.1:' + srv.address().port;
  const b = await chromium.launch(); const problems = [];
  for (const file of pages) for (const [w, h] of [[390, 844], [820, 1180], [1440, 900]]) {
    const pg = await b.newPage({ viewport: { width: w, height: h } });
    const errs = [];
    pg.on('pageerror', e => errs.push('JS error: ' + e.message));
    pg.on('console', m => m.type() === 'error' && !/fonts\.(googleapis|gstatic)|net::ERR/.test(m.text()) && errs.push('console: ' + m.text()));
    await pg.goto(urlFor(file)); await pg.waitForTimeout(700);
    const r = await pg.evaluate(() => {
      const out = [];
      if (document.documentElement.scrollWidth > innerWidth + 1) out.push(`horizontal scroll ${document.documentElement.scrollWidth}px`);
      if (!document.title.trim()) out.push('missing <title>');
      document.querySelectorAll('img:not([alt])').forEach(() => out.push('img without alt'));
      document.querySelectorAll('input:not([type=hidden]),select,textarea').forEach(el => {
        if (!el.closest('label') && !el.getAttribute('aria-label') && !(el.id && document.querySelector(`label[for="${el.id}"]`)) && el.offsetParent) out.push('unlabelled form field ' + (el.name || el.id));
      });
      const ifr = [...document.querySelectorAll('iframe')].map(f => { try { return f.contentDocument && f.contentDocument.title; } catch (e) { return 'cross-origin'; } });
      ifr.forEach((t, i) => { if (!t) out.push('iframe ' + i + ' did not load a page'); });
      document.querySelectorAll('a[href^="#"]').forEach(a => { const id = a.getAttribute('href').slice(1); if (id && !document.getElementById(id)) out.push('broken anchor #' + id); });
      return out;
    });
    [...errs, ...r].forEach(x => problems.push(`${path.relative(process.cwd(), file)} @${w}px: ${x}`));
    await pg.close();
  }
  await b.close(); srv.close();
  console.log(`${pages.length} pages × 3 widths checked`);
  if (problems.length) { console.log([...new Set(problems)].join('\n')); process.exit(1); }
  console.log('No problems found');
})();
