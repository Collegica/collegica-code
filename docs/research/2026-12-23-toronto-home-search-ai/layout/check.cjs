// Run with Node and Playwright. Pass the editorial and listed rehearsal output directories.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const slug = 'toronto-home-search-ai';

async function check(browser, kind, root, width, height) {
  const page = await browser.newPage({ viewport: { width, height }, serviceWorkers: 'block' });
  // Serve rendered files from disk. Never send browser requests to external sites.
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    const file = path.resolve(root, '.' + url.pathname);
    if (url.origin !== 'http://127.0.0.1' || !file.startsWith(path.resolve(root) + path.sep)
        || !fs.existsSync(file) || !fs.statSync(file).isFile()) return route.abort();
    return route.fulfill({ path: file });
  });
  const card = kind === 'card';
  await page.goto('http://127.0.0.1/' + (card ? 'ai.html' : 'ai/' + slug + '/index.html'));
  const img = page.locator(card ? 'a.quarto-grid-link[href*="' + slug + '"] img' : '.cg-banner');
  await img.scrollIntoViewIfNeeded();
  await img.evaluate(async (el, card) => {
    if (!card && innerWidth < 900) window.scrollTo({top: 0, behavior: 'instant'});
    else el.scrollIntoView({ block: 'center', behavior: 'instant' });
    await el.decode();
    await document.fonts.ready;
  }, card);
  const info = await img.evaluate(el => {
    const { width, height } = el.getBoundingClientRect();
    return { src: new URL(el.currentSrc).pathname, width, height, alt: el.alt,
      overflow: document.documentElement.scrollWidth - innerWidth };
  });
  console.log(kind, width, JSON.stringify(info));
  await page.screenshot({ path: path.join(__dirname, kind + '-' + width + '.jpg'), quality: 85 });
  assert.equal(info.overflow, 0);
  assert.equal(info.src, '/ai/' + slug + (card || width > 900 ? '/hero.jpg' : '/hero-900.jpg'));
  assert(info.width > 0 && Math.abs(info.width - 2 * info.height) < 2);
  if (!card) assert.match(info.alt, /paper house/);
  await page.close();
}

(async () => {
  assert.equal(process.argv.length, 4, 'Pass editorial and listed output directories');
  const browser = await chromium.launch({ channel: 'chrome', args: ['--disable-gpu'] });
  try {
    console.log(process.version, require('playwright/package.json').version, browser.version());
    for (const [i, root] of process.argv.slice(2).entries()) {
      for (const size of [[390, 844], [1280, 900]]) {
        await check(browser, i ? 'card' : 'article', root, ...size);
      }
    }
  } finally { await browser.close(); }
})();
