const { chromium } = require(process.env.PW_DRIVER || 'playwright'),
  assert = require('assert'),
  cp = require('child_process');
const py = cp.spawn(
  'python3',
  [
    '-Bu',
    '-c',
    `import json, sys, time
from copilot import fixtures, store
s=store.Store(':memory:',demo=True)
rows=fixtures.examples()
def seed(row):
 s.ingest({**row,'published':int(time.time())-row['age']},row['result'])
for row in rows:
 if row['id']!='1006': seed(row)
for line in sys.stdin:
 try:
  r=json.loads(line)
  if r['action']=='samples': result={'arrived':[],'mode':'recorded'}
  elif r['action']=='seed': result=seed(next(t for t in rows if t['id']=='1006'))
  else: result=s.handle(r)
  print(json.dumps({'value':result}))
 except Exception as exc: print(json.dumps({'error':str(exc)}))
`,
  ],
  { stdio: ['pipe', 'pipe', 'inherit'] },
);
const buffer = [];
require('readline')
  .createInterface({ input: py.stdout })
  .on('line', (line) => buffer.shift()(JSON.parse(line)));
const calls = [],
  errs = [],
  cancelled = [];
let resolveLate;
let checks = 0,
  mode = 'stale';
(async () => {
  const browser = await chromium.launch({ channel: 'chromium', headless: true });
  const page = await browser.newPage({ viewport: { width: 1270, height: 940 } });
  page.on('pageerror', (err) => {
    errs.push(err);
    console.error(err);
  });
  page.setDefaultTimeout(2800);
  await page.exposeFunction('sendMessage', (r) => {
    if (r.action === 'ask') {
      calls.push(r);
      if (mode === 'late')
        return new Promise((resolve) => {
          resolveLate = () =>
            resolve({
              value: { token: r.token, asOf: 1700000000, take: 'Obsolete answer', reports: [] },
            });
        });
      if (mode === 'timeout') return new Promise(() => {});
      return {
        value: {
          token: r.token,
          take: 'Mocked report',
          partial: true,
          reason: 'Examined subset',
          reports: [],
          testers: 1,
          repeats: 1,
          examined: 2,
          matches: 5,
          asOf: 1700000000,
          origin: 'demo',
        },
      };
    }
    if (r.action === 'valid')
      return mode === 'uncertain' ? { error: 'disconnected' } : { value: ++checks === 1 };
    if (r.action === 'cancel') {
      cancelled.push(r.token);
      return { value: true };
    }
    return new Promise((resolve) => {
      buffer.push(resolve);
      py.stdin.write(JSON.stringify(r) + '\n');
    });
  });
  await page.addInitScript(() => {
    chrome.runtime = { sendMessage: window.sendMessage };
  });
  await page.goto('file://' + process.cwd() + '/extension/index.html?demo=1');
  const click = (s) => page.locator(s).first().click(),
    action = (k) => click('[data-action="' + k + '"]');
  await click('.lead [data-action=brief]');
  await page.waitForSelector('.report');
  await page.clock.install();
  await action('ask');
  await page.fill('textarea', 'Should I test it?');
  await click('#submitAsk');
  await page.waitForSelector('text=/Partial answer/');
  await page.clock.fastForward(1100);
  await page.waitForSelector('text=/source was deleted/');
  assert(calls.length === 1);
  assert(cancelled.length === 1);
  mode = 'uncertain';
  await click('#submitAsk');
  await page.waitForSelector('text=/Could not verify/');
  assert(calls.length === 2);
  mode = 'timeout';
  await click('#submitAsk');
  await page.clock.fastForward(3000);
  assert.match(await page.locator('#elapsed').innerText(), /3s/);
  await page.clock.fastForward(57001);
  await page.waitForSelector('text=/60-second limit/');
  assert(calls.length === 3);
  assert(cancelled.length === 3);
  mode = 'late';
  await click('#submitAsk');
  await page.selectOption('[name=scope]', 'all');
  await page.waitForTimeout(100);
  resolveLate();
  await page.waitForTimeout(100);
  assert.strictEqual(await page.locator('#answer').innerText(), '');
  assert(calls.length === 4);
  assert(cancelled.length === 4);
  assert((await page.inputValue('textarea')) === 'Should I test it?');
  assert(errs.length === 0);
  console.log(
    'PASS',
    calls.map((c) => c.remainingMs),
    cancelled.length,
  );
  await browser.close();
  py.kill();
  process.exit(0);
})().catch((err) => {
  console.error(err);
  py.kill();
  process.exit(1);
});
