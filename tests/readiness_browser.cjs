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
    // Python str.strip() treats U+FEFF as content but strips these controls.
    async function checkWhitespace(snapshot) {
      const results = await page.evaluate(doc =>
        ['\ufeff', '\u0085', '\u001c', '\u001d', '\u001e', '\u001f'].map(value => {
          doc.universities[0].name = value;
          return valid(doc);
        }), snapshot);
      assert.deepEqual(results, [true, false, false, false, false, false]);
    }
    record.url = '';
    await checkWhitespace(data);
    const university = {
      name: 'نمونه'.repeat(80), revision: 'a'.repeat(64), revisions: 2,
      savedProfileRevision: 'b'.repeat(64), writable: true, queue: ['directory'],
      findings: [{id: 'note', text: record.title, stale: true}]
    };
    Object.assign(data, {
      schema: 'aois-portfolio/1', profileRevision: 'c'.repeat(64), revision: 'd'.repeat(64),
      universities: [1, 2].map(i => ({...university, institution: 'a'.repeat(31) + i}))
    });
    data.universities[1].queue = [];
    await checkWhitespace(data);
    await upload();
    await page.locator('#list .uni').nth(1).waitFor();
    await page.locator('#list .uni').first().press('Enter');
    assert(await page.locator('#name').evaluate(e => e === document.activeElement));
    assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
    await page.fill('#search', 'note');
    await page.selectOption('#jump', '1');
    assert.equal(await page.inputValue('#search'), '');
    await page.selectOption('#activity', 'pending');
    assert.equal(await page.inputValue('#search'), 'note');
    assert.equal(await page.locator('#list .uni').count(), 1);
    await page.click('#demo');
    assert.match(await page.textContent('#notice'), /Fictional/);
    await page.click('#demo');
    assert.equal(await page.inputValue('#activity'), 'pending');
    assert.equal(await title.textContent(), record.title);
    const [csv] = await Promise.all([page.waitForEvent('download'), page.click('#export')]);
    const body = await fs.readFile(await csv.path(), 'utf8');
    assert(body.includes("'=1+1") && body.includes(data.universities[0].institution));
    data.universities[0].findings[0].secret = 'private';
    await upload();
    await page.locator('#notice').waitFor();
    assert.match(await page.textContent('#notice'), /Invalid portfolio/);
    await page.click('#clear');
    assert(!(await page.textContent('body')).includes(university.name));
    await page.locator('#blank').waitFor();
    const home = await fs.mkdtemp(path.join(require('node:os').tmpdir(), 'aois-dossier-'));
    try {
      const graph = JSON.parse(await fs.readFile(path.join(fixtures, '../research-example.json')));
      const personName = '\u200b ＝1+1</script><img src=x>' + 'نمونه'.repeat(80);
      graph.records.person1.name = graph.records.person2.name = personName;
      graph.records.constructor = {...graph.records.role, end: '2026-01-01'};
      graph.records['0'] = {...graph.records.lab, parent: 'lab'};
      graph.records.constructor.unit = '0';
      const source = path.join(home, 'source.json'), view = path.join(home, 'view.json');
      const html = path.join(home, 'view.html');
      await fs.writeFile(source, JSON.stringify(graph), {mode: 0o600});
      for(const args of [['dossier', source, view], ['panel', view, html]]) {
        require('node:child_process').execFileSync('python3',
          ['-B', path.join(__dirname, '../scripts/aois.py'), ...args]);
      }
      await page.goto(pathToFileURL(html).href);
      await page.locator('#directory button').first().waitFor();
      const snap = JSON.parse(await fs.readFile(view));
      assert.equal(await page.textContent('#directoryRevision'), snap.revision);
      await page.selectOption('#directoryKind', 'person');
      await page.fill('#directorySearch', 'نمونه');
      const people = page.locator('#directory button');
      assert.equal(await people.count(), 2);
      const downloadCSV = async selector => {
        const [file] = await Promise.all([page.waitForEvent('download'), page.click(selector)]);
        return fs.readFile(await file.path(), 'utf8');
      };
      const filtered = await downloadCSV('#directoryCSV');
      assert(filtered.includes(snap.revision) && filtered.includes("'" + personName));
      assert(!filtered.includes('"call"'));
      await people.filter({hasText:'person2'}).press('Enter');
      assert.equal(await page.locator('#detail button').count(), 0);
      await page.click('#toDirectory');
      await people.filter({hasText:'person1'}).press('Enter');
      assert(await page.locator('#detail h2').evaluate(e => e === document.activeElement));
      assert.equal(await page.locator('#detail img').count(), 0);
      assert.match(await page.textContent('#detail'), /Listed contact for/);
      for(const width of [1280,375,320]){
        await page.setViewportSize({width,height:820});
        assert(await page.evaluate(() => document.body.scrollWidth <= innerWidth));
      }
      const researcher = await downloadCSV('#personCSV');
      for(const id of ['role','constructor','0','lab','call','cycle','programme'])assert(researcher.includes('"'+id+'"'));
      assert(!researcher.includes('"person2"'));
      await page.locator('#detail button').filter({hasText:'call'}).press('Enter');
      assert.match(await page.textContent('#detail'), /Contact/);
      await page.click('#toDirectory');
      assert.equal(await page.inputValue('#directoryKind'), 'person');
      await page.click('#demo');
      await page.click('#demo');
      assert.equal(await people.count(), 2);
      snap.findings.find(f=>f.id==='call').contacts=['lab'];
      assert.equal(await page.evaluate(doc=>valid(doc),snap), false);
      await page.evaluate(doc=>read(JSON.stringify(doc)), {...snap,findings:[]});
      assert.match(await page.textContent('#notice'), /Invalid portfolio/);
      assert.equal(await people.count(), 2);
      await page.click('#clear');
      assert(!(await page.textContent('body')).includes(personName));
      await input.setInputFiles(view);
      await page.locator('#directory button').first().waitFor();
    } finally {
      await fs.rm(home,{recursive:true,force:true});
    }
    assert.deepEqual(problems, []);
    console.log('PASS offline panel, empty, search, Unicode, text, URL, CSV, dossiers and phone width');
  } finally {
    await browser.close();
  }
}
test().catch(error => {
  console.error('Browser check failed', error.name, 'Check local Playwright, Chrome and panel behavior.');
  process.exitCode = 1;
});
