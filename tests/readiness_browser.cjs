// Optional local smoke check. Use an existing Playwright installation and browser.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

async function test() {
  const fixtures = path.join(__dirname, 'fixtures', 'readiness');
  const browser = await chromium.launch({executablePath: process.env.AOIS_CHROME || undefined});
  try {
    const page = await browser.newPage({viewport: {width: 1280, height: 900}});
    page.setDefaultTimeout(5000);
    const problems = [];
    page.on('pageerror', () => problems.push('script error'));
    await page.route(/^https?:/, route => {
      problems.push('external request');
      return route.abort();
    });
    const panel = path.join(__dirname, '..', 'panel', 'index.html');
    await page.goto(pathToFileURL(panel).href);
    const input = page.locator('#file');
    const title = page.locator('article h3');
    const populated = path.join(fixtures, 'aois-i01-r1.json');
    await page.locator('#blank').waitFor();
    await input.setInputFiles(populated);
    await title.waitFor();
    assert.equal(await title.textContent(), 'Example researcher · نمونه');
    await page.fill('#search', 'missing');
    assert.equal(await title.count(), 0);
    await page.fill('#search', 'نمونه');
    assert.equal(await title.count(), 1);
    await input.setInputFiles(path.join(fixtures, 'aois-i01-r2.json'));
    await page.locator('#blank').waitFor();
    const data = JSON.parse(await fs.readFile(populated, 'utf8'));
    const record = data.universities[0].findings[0];
    record.title = '=1+1</script><img src=x onerror=alert(1)>';
    const upload = () => input.setInputFiles({
      name: 'case.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(data))
    });
    await upload();
    await title.waitFor();
    assert.equal(await title.textContent(), record.title);
    assert.equal(await page.locator('article img').count(), 0);
    const [download] = await Promise.all([page.waitForEvent('download'), page.click('#export')]);
    assert((await fs.readFile(await download.path(), 'utf8')).includes("'=1+1"));
    record.url = 'javascript:alert(1)';
    await upload();
    await page.locator('#notice').waitFor();
    assert.match(await page.textContent('#notice'), /Invalid portfolio/);
    assert.equal(await title.textContent(), record.title);
    await page.setViewportSize({width: 375, height: 820});
    assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    assert.deepEqual(problems, []);
    console.log('PASS offline panel, empty, search, Unicode, text, URL, CSV and phone width');
  } finally {
    await browser.close();
  }
}
test().catch(error => {
  console.error('Browser check failed', error.name, 'Check local Playwright, Chrome and panel behavior.');
  process.exitCode = 1;
});
