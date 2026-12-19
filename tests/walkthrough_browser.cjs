// Use an existing Playwright and Chrome. Run only on the trusted synthetic walkthrough output.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

async function main(dir) {
  const file = name => path.resolve(dir, name);
  const proof = JSON.parse(await fs.readFile(file('proof.json'), 'utf8'));
  const browser = await chromium.launch({executablePath: process.env.AOIS_CHROME || undefined});
  try {
    const page = await browser.newPage({offline: true});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', () => errors.push('page error'));
    await page.route(/^https?:/, route => {
      errors.push('external request');
      return route.abort();
    });
    async function open(name) {
      await page.goto(pathToFileURL(file(name + '.html')).href);
    }
    async function csv(button, expected) {
      const [download] = await Promise.all([
        page.waitForEvent('download'), page.locator(button).press('Enter')
      ]);
      const rows = await fs.readFile(await download.path(), 'utf8');
      for (const value of expected) assert(rows.includes(value), 'CSV field ' + value);
    }
    await open('portfolio');
    await page.locator('#list .uni').first().press('Enter');
    assert.match(await page.textContent('#name'), /Fictional North University/);
    assert.match(await page.textContent('article'), /North directory note.*Stale assessment/);
    await csv('#export', [proof.observed.cases[0].revision, 'North directory note']);
    await page.selectOption('#jump', '1');
    assert.match(await page.textContent('#name'), /Fictional South University/);
    assert.match(await page.textContent('article'), /South directory note/);
    assert.doesNotMatch(await page.textContent('article'), /North|Stale assessment/);
    await csv('#export', [proof.observed.cases[1].revision, 'South directory note']);
    for (const school of ['north', 'south']) {
      await open(school);
      await page.locator('#calls button').press('Enter');
      assert.match(await page.textContent('#calls'), /uncertain.*timezone unknown/);
      assert.match(await page.textContent('#unitCoverage'), school === 'north'
        ? /partial.*unfinished pages/ : /coverage-complete.*1\/1 inspected/);
      assert.match(await page.textContent('#detail'), /Funding unknown/);
      await page.locator('#detail summary').first().press('Enter');
      assert.equal(await page.locator('#detail a:visible').first().getAttribute('href'),
        'https://' + school + '.example.org/lab');
      await page.locator('#ledger>summary').press('Enter');
      assert.match(await page.textContent('#ledger'), /12000.00/);
      await csv('#evidenceCSV', [proof.observed.dossiers[school], 'Applications close', 'uncertain']);
    }
    await open('health');
    await page.locator('#health').waitFor();
    assert.match(await page.textContent('#health'), /Offline simulation only/);
    assert.match(await page.textContent('#services'), /signed-out.*revoked/);
    await csv('#healthCSV', ['signed-out', 'revoked']);
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({...proof.pin, browser: browser.version(), offline: true,
      portfolio: 'passed', evidence: 'passed', health: 'passed', csv: 'passed'}));
  } finally {
    await browser.close();
  }
}

main(process.argv[2]).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
