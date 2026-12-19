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
      const r=graph.records,day=r.run1.as_of;
      r.visit.retrieved=r.opening.verified=r.available.verified=day;
      r.ad.passage='=1+1</script><img src=x>'+'نمونه'.repeat(80);
      r.date={...r.opening,predicate:'deadline',value:'2027-01-02'};
      r.call.funding=['fund'];
      r.opposed={...r.available,status:'disputed',refutes:['bio']};
      r['0'].name='Unchecked unit';
      const rich=path.join(home,'evidence.json'),report=path.join(home,'evidence.html');
      await fs.writeFile(source,JSON.stringify(graph));
      for(const args of [['dossier','--evidence',source,rich],['panel',rich,report]]){
        require('node:child_process').execFileSync('python3',
          ['-B',path.join(__dirname,'../scripts/aois.py'),...args]);
      }
      const doc=JSON.parse(await fs.readFile(rich));
      await input.setInputFiles(rich);
      await page.locator('#calls button').first().waitFor();
      assert.match(await page.textContent('#calls'),/actionable.*timezone unknown/);
      assert.match(await page.textContent('#unitCoverage'),/0\/2 inspected.*Missing coverage record/);
      await page.selectOption('#callState','historical');
      assert.equal(await page.locator('#calls button').count(),0);
      await page.selectOption('#callState','actionable');
      await page.locator('#calls button').press('Enter');
      assert.match(await page.textContent('#detail'),/12000.00/);
      await page.locator('#detail summary').first().press('Enter');
      const a=page.locator('#detail a:visible').first();
      assert.equal(await a.getAttribute('rel'),'noopener noreferrer');
      assert.equal(await a.getAttribute('href'),r.source.url);
      assert.equal(await page.locator('#detail img').count(),0);
      await page.locator('#ledger>summary').press('Enter');
      assert.match(await page.textContent('#ledger'),/Refutes.*bio/);
      for(const width of [1280,375,320]){
        await page.setViewportSize({width,height:820});
        assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
      }
      const evidence=await downloadCSV('#evidenceCSV');
      for(const field of [doc.revision,"'"+r.ad.passage,'missing','actionable','refutes','0/2 inspected']){
        assert(evidence.includes(field));
      }
      for(const change of ['state','url','subject','extra']){
        const bad=structuredClone(doc);
        const find=id=>bad.evidenceRows.find(x=>x.id===id);
        if(change==='state')bad.calls[0].state='historical';
        if(change==='url')find('source').url='javascript:alert(1)';
        if(change==='subject')find('ad').subjects=['person1'];
        if(change==='extra')find('branch').cursor='private';
        assert.equal(await page.evaluate(x=>valid(x),bad),false);
      }
      await page.goto(pathToFileURL(report).href);
      await page.locator('#calls button').waitFor();
      assert.equal(await page.textContent('#directoryRevision'),doc.revision);
      const safe='https://www.example.org:8443/نمونه/%E5%AD%A6%20course';
      const unsafe=['https://bad%zz.example.org/lab','https://example.org/lab\ufeff',
        'https://999.1.1.1','https://example.org:','https://example.org:65536',
        'https://example.org/%ef%bb%bf','https://example.org/path\u200d','https://example.org/%zz'];
      const rehash=x=>{
        const {revision,...snapshot}=x;
        const text=JSON.stringify(snapshot,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
          Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v)
          .replace(/[\u007f-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))+'\n';
        x.revision=require('node:crypto').createHash('sha256').update(text).digest('hex');
        return x;
      };
      for(const [key,field] of [['source','url'],['visit','resolved']]){
        for(const url of [safe,...unsafe]){
          const candidate=structuredClone(doc);
          candidate.evidenceRows.find(x=>x.id===key)[field]=url;
          await page.evaluate(async x=>{
            if(!await checkRevision(x))throw Error('Invalid test digest');
            await read(JSON.stringify(x));
          },rehash(candidate));
          assert.equal(await page.isVisible('#notice'),url!==safe);
          if(url===safe)assert.equal(await page.textContent('#directoryRevision'),candidate.revision);
        }
      }
      const reversed=structuredClone(doc);
      reversed.findings.unshift({...doc.findings.find(x=>x.id==='call'),id:'other'});
      reversed.calls.push({id:'other',state:'uncertain',reason:'opening unknown',deadlines:[]});
      await page.evaluate(x=>read(JSON.stringify(x)),rehash(reversed));
      assert.equal(await page.textContent('#directoryRevision'),reversed.revision);
      assert.equal(await page.locator('#calls button').count(),2);
      r.source.url=unsafe[0];r.visit.resolved=unsafe[1];
      await fs.writeFile(source,JSON.stringify(graph));
      const withheld=path.join(home,'withheld.json'),offline=path.join(home,'withheld.html');
      for(const args of [['dossier','--evidence',source,withheld],['panel',withheld,offline]]){
        require('node:child_process').execFileSync('python3',
          ['-B',path.join(__dirname,'../scripts/aois.py'),...args]);
      }
      await page.goto(pathToFileURL(offline).href);
      await page.locator('#calls button').press('Enter');
      assert.match(await page.textContent('#calls'),/uncertain/);
      assert.match(await page.textContent('#detail'),/Link withheld/);
      assert.equal(await page.locator('#detail a').count(),0);
      const coverage=await page.evaluate(()=>{
        const snap=structuredClone(data);
        snap.unfinished=false;
        const branch=snap.evidenceRows.find(x=>x.kind==='coverage');
        Object.assign(branch,{status:'blocked',pagination:false,gap:'Inaccessible'});
        snap.evidenceRows.push({...branch,id:'review',unit:'0',status:'checked',gap:null});
        const answers=[];
        for(const extra of [false,true]){
          if(extra)snap.evidenceRows.push({...branch,id:'conflict',unit:'0'});
          if(!valid(snap))throw new Error('Bad fixture');
          show(session(snap));
          answers.push(document.getElementById('unitCoverage').textContent);
        }
        return answers;
      });
      assert.match(coverage[0],/2\/2 accounted for · 1\/2 inspected.*procedure completed; source coverage remains incomplete/);
      assert.match(coverage[1],/partial.*1\/2 accounted for · 0\/2 inspected/);
      await page.click('#clear');
      assert(!(await page.textContent('body')).includes(r.ad.passage));

      // Export a real synthetic workspace through the CLI, including a refused cost scenario.
      const cli=(...args)=>JSON.parse(require('node:child_process').execFileSync('python3',
        ['-B',path.join(__dirname,'../scripts/aois.py'),'--json',...args])).result;
      const root=path.join(home,'private-canary'),snapshot=path.join(home,'health.json');
      const {workspace}=cli('onboard','create',root,'--no-cv');
      const client=[root,workspace,'local-a'],connection=['connections',...client,'firecrawl'];
      const selection=cli(...connection,'select','alpha','map','--expected','new');
      const grant=cli(...connection,'authorize','--consent',selection.account,'--expected',selection.revision);
      const proof=cli(...connection,'verify','map','--expected',grant.revision);
      const attempt=['provider',...client,'firecrawl','map','one','attempt','--binding',proof.revision,'--permit'];
      const receipt=cli(...attempt,'--cursor','0','--expected','new');
      const refusal=require('node:child_process').spawnSync('python3',['-B',path.join(__dirname,'../scripts/aois.py'),
        '--json',...attempt,'--cursor','1','--expected',receipt.revision,'--simulate','paid']);
      assert.equal(JSON.parse(refusal.stdout).error.code,'paid');
      cli('health',...client,snapshot);
      const health=JSON.parse(await fs.readFile(snapshot,'utf8'));
      const healthHTML=path.join(home,'health.html');
      cli('panel',snapshot,healthHTML);
      await page.goto(pathToFileURL(healthHTML).href);
      await page.locator('#health').waitFor();
      assert.equal(await page.locator('#services article').count(),5);
      assert.match(await page.textContent('#health'),/Offline simulation only/);
      assert.match(await page.textContent('#services'),/3 credits left.*Pending errors · paid/);
      await page.locator('#setupGuide summary').press('Enter');
      assert(await page.isVisible('#healthRevision'));
      assert((await page.textContent('#healthRevision')).includes(health.revision));
      for(const width of [1280,375,320]){
        await page.setViewportSize({width,height:820});
        assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
      }
      const [csvHealth]=await Promise.all([page.waitForEvent('download'),page.locator('#healthCSV').press('Enter')]);
      const rendered=await fs.readFile(await csvHealth.path(),'utf8');
      assert.equal(rendered.split('\r\n').length,6);
      for(const content of [rendered,await fs.readFile(healthHTML,'utf8')]){
        for(const secret of [workspace,selection.account,'private-canary','sample-public','alpha'])
          assert(!content.includes(secret));
        for(const expected of [health.revision,'firecrawl','paid'])assert(content.includes(expected));
      }
      await page.click('#clear');
      assert.equal(await page.textContent('#services'),'');
      await input.setInputFiles(snapshot);
      await page.locator('#health').waitFor();
      await page.click('#demo');
      assert.equal(await page.textContent('#services'),'');
      await page.click('#demo');
      await page.locator('#health').waitFor();
      for(const patch of [{remaining:4},{verified:1},{readiness:'review'},{gaps:['=private-canary']},
                          {scope:'private-canary'},{checked:''},{operation:['map']},{account:'private-canary'}]){
        const altered=structuredClone(health);
        Object.assign(altered.services[3],patch);
        await page.evaluate(x=>read(JSON.stringify(x)),rehash(altered));
        assert(await page.isVisible('#notice'));
        assert(!(await page.textContent('#health')).includes('private-canary'));
        assert((await page.textContent('#healthRevision')).includes(health.revision));
      }
      await page.evaluate(x=>read(JSON.stringify(x)),{...health,revision:'0'.repeat(64)});
      assert(await page.isVisible('#notice'));
      await page.click('#clear');
      assert(!(await page.textContent('body')).includes(health.revision));
    } finally {
      await fs.rm(home,{recursive:true,force:true});
    }
    assert.deepEqual(problems, []);
    console.log('PASS offline panel, empty, search, Unicode, text, URL, CSV, dossiers, evidence, coverage, connection health and phone width');
  } finally {
    await browser.close();
  }
}
test().catch(error => {
  console.error('Browser check failed', error.name, 'Check local Playwright, Chrome and panel behavior.');
  process.exitCode = 1;
});
