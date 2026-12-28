// Run with node tests/worker.cjs. Inject only synthetic Chrome events and a manual clock.
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { randomUUID } = require('node:crypto');

const slots = {},
  events = {},
  timers = new Map(),
  sent = [];
let elapsed = 0;
const listener = (key) => ({ addListener: (fn) => (events[key] = fn) });
const chrome = {
  storage: {
    local: {
      setAccessLevel() {},
      async get(k) {
        elapsed += 5;
        if (Array.isArray(k)) return { ...slots };
        return k ? { [k]: slots[k] } : { ...slots };
      },
      async set(o) {
        Object.assign(slots, o);
      },
      async remove(keys) {
        for (const key of [keys].flat()) delete slots[key];
      },
    },
  },
  runtime: {
    id: 'fixture',
    getURL: () => 'chrome-extension://fixture/',
    onInstalled: listener('install'),
    onStartup: listener('start'),
    onMessage: listener('request'),
    connectNative: () => ({
      onMessage: listener('received'),
      onDisconnect: listener('disconnect'),
      postMessage: (req) => {
        events.last = req;
        sent.push(req);
      },
    }),
  },
  tabs: {
    create: ({ url }) => {
      events.open = url;
    },
    query: async () => [],
  },
  alarms: { create() {}, onAlarm: listener('alarm') },
  action: { setBadgeBackgroundColor() {}, setBadgeText() {}, onClicked: listener('click') },
};
const context = {
  importScripts(file) {
    assert.equal(file, 'routes.js');
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../extension', file), 'utf8'), context);
  },
  chrome,
  console,
  URL,
  crypto: { randomUUID },
  performance: { now: () => elapsed },
  queueMicrotask,
  setTimeout(fn, ms) {
    timers.set(fn, ms);
    return fn;
  },
  clearTimeout(fn) {
    timers.delete(fn);
  },
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../extension/worker.js'), 'utf8'), context);
const tick = () => new Promise((resolve) => setImmediate(resolve));
const call = (req, onX = false) =>
  new Promise((resolve) =>
    events.request(
      req,
      {
        id: 'fixture',
        url: onX ? 'https://x.com/home' : 'chrome-extension://fixture/index.html',
        frameId: 0,
        documentId: 'first',
      },
      resolve,
    ),
  );

(async () => {
  const pending = call({ action: 'ask', remainingMs: 25, token: 'a' });
  await tick();
  const [[timeout, budget]] = timers;
  assert.equal(budget, 20);
  assert.equal(events.last.remainingMs, 20);
  timers.delete(timeout);
  timeout();
  assert.match((await pending).error, /Time ran out/);
  const old = events.last.seq;
  const retry = call({ action: 'ask', remainingMs: 0, token: 'b' });
  events.received({ seq: old, value: 'late' });
  assert.match((await retry).error, /Time ran out/);
  assert.equal(events.last.seq, old);
  assert.match((await call({ action: 'ask' }, true)).error, /Forbidden/);
  assert.match((await call({ action: 'capture', demo: true }, true)).error, /Forbidden/);
  console.log('PASS one shared deadline, late reply rejection and X permissions');

  slots.active = true;
  const post = { id: '999', handle: 'Test', body: 'synthetic', published: 5, seen: 9 };
  assert.match((await call({ action: 'capture', post }, true)).error, /Invalid capture/);
  const token = randomUUID();
  const offer = call({ action: 'preview', token, id: post.id, post: { ...post, note: 'secret' } }, true);
  await tick();
  assert.equal(events.last.action, 'preview');
  assert.equal(events.last.token, 'first:' + token);
  assert(!('note' in events.last.post));
  assert(!Object.keys(slots).some((k) => k.startsWith('event:')));
  events.received({ seq: events.last.seq, value: true });
  await offer;
  const cancel = call({ action: 'cancelPreview', token, id: post.id }, true);
  await tick();
  assert.equal(events.last.action, 'cancelPreview');
  events.received({ seq: events.last.seq, value: true });
  await cancel;
  let delivered = false;
  const gestureMs = Date.now();
  const receipt = call(
    {
      action: 'capture',
      token,
      receipt: true,
      gestureMs,
      post: { ...post, inspected: true, keep: true },
    },
    true,
  ).then((r) => {
    delivered = true;
    return r.value;
  });
  await tick();
  assert(!delivered);
  assert.equal(events.last.action, 'capture');
  assert.equal(events.last.token, 'first:' + token);
  assert(!JSON.stringify(slots).includes(token));
  assert.equal(events.last.gestureMs, gestureMs);
  assert(!JSON.stringify(slots).includes('gestureMs'));
  events.received({ seq: events.last.seq, value: { saved: true, previous: false } });
  assert.equal((await receipt).saved, true);
  assert(!Object.keys(slots).some((k) => k.startsWith('event:')));
  console.log('PASS volatile previews and confirmed saves wait for native persistence');
  const blocked = call(
    { action: 'capture', receipt: true, post: { ...post, inspected: true, keep: true } },
    true,
  );
  await tick();
  events.received({ seq: events.last.seq, value: { saved: false, removedRev: 7 } });
  const denied = (await blocked).value;
  assert(!denied.saved && !('removedRev' in denied) && !('resaveToken' in denied));
  assert.match((await call({ action: 'resave', id: post.id, post }, true)).error, /Forbidden/);
  console.log('PASS gesture authority never enters outbox and no direct resave via X');
  slots.automatic = true;
  await call({ action: 'capture', post }, true);
  await tick();
  const event = events.last;
  events.disconnect();
  await tick();
  assert.ok(Object.keys(slots).some((k) => k.startsWith('event:')));
  const [[reconnect, delay]] = timers;
  assert.equal(delay, 1500);
  timers.delete(reconnect);
  reconnect();
  await tick();
  assert.equal(events.last.post.id, event.post.id);
  assert.notEqual(events.last.seq, event.seq);
  events.received({ seq: events.last.seq, value: true });
  await tick();
  assert.equal(Object.keys(slots).filter((k) => k.startsWith('event:')).length, 0);
  assert.equal(timers.size, 0);
  console.log('PASS reconnect, replay and outbox removal only after acknowledgement');

  const before = sent.length;
  for (const action of [
    'overview',
    'edit',
    'settings',
    'reset',
    'seed',
    'example',
    'retry',
    'delete',
    'deleteMany',
    'previewDelete',
    'search',
    'valid',
    'cancel',
    'setActive',
  ]) {
    assert.match((await call({ action }, true)).error, /Forbidden/);
  }
  for (const path of [
    'messages',
    'messages/42',
    'i/chat',
    'i/messages',
    'compose/post',
    'settings',
    'i/trending/invalid',
    'i/trending/123/unknown',
    'unknown/surface',
  ]) {
    const result = await new Promise((resolve) =>
      events.request(
        { action: 'capture', post },
        {
          id: 'fixture',
          url: 'https://x.com/' + path,
          frameId: 0,
        },
        resolve,
      ),
    );
    assert.match(result.error, /Private route/);
  }
  assert.match((await call({ action: 'example', demo: false })).error, /Demo only/);
  assert.match(
    (await call({ action: 'setActive', demo: true, active: false })).error,
    /personal archive/,
  );
  assert.equal(slots.active, true);
  assert.equal(sent.length, before);
  const overview = call({ action: 'overview', demo: true });
  await tick();
  events.received({ seq: events.last.seq, value: { total: 9 } });
  assert.deepEqual((await overview).value, { total: 9 });
  const card = call({ action: 'panel', id: '999' }, true);
  await tick();
  const original = { ...post, kind: 'report', note: 'private', vector: [9] };
  events.received({
    seq: events.last.seq,
    value: {
      post: original,
      others: [original],
      comparison: original,
      contextSource: original,
      subjectType: 'product',
      toolRevision: 'v1',
    },
  });
  const view = (await card).value;
  const toolEdit = {
    action: 'addInspectedTool',
    id: '999',
    toolRevision: view.toolRevision,
    mention: 'blood',
    label: 'Blood',
    changes: { note: 'forbidden' },
  };
  assert.match((await call({ action: 'edit', id: '999' }, true)).error, /Forbidden/);
  assert.ok((await call({ ...toolEdit, id: '777' }, true)).value.changed);
  assert.ok((await call({ ...toolEdit, toolRevision: 'old' }, true)).value.changed);
  const crossTab = await new Promise((resolve) =>
    events.request(
      toolEdit,
      { id: 'fixture', url: 'https://x.com/home', frameId: 0, documentId: 'second' },
      resolve,
    ),
  );
  assert.ok(crossTab.value.changed);
  const editing = call(toolEdit, true);
  await tick();
  assert.equal(events.last.action, 'addInspectedTool');
  assert.equal(events.last.mention, 'blood');
  assert.equal(events.last.label, 'Blood');
  assert.equal(events.last.changes, undefined);
  events.received({ seq: events.last.seq, value: { saved: true } });
  assert.equal((await editing).value.saved, true);
  console.log('PASS tool additions require the inspected post, document and revision');
  assert.match((await call({ action: 'reviewRemoval', id: '777' }, true)).error, /Reopen/);
  assert.match((await call({ action: 'removeInspected', id: '999' }, true)).error, /Review/);
  const review = call({ action: 'reviewRemoval', id: '999', ids: ['777', '999'] }, true);
  await tick();
  assert.equal(events.last.action, 'previewDelete');
  assert.equal(events.last.ids.join(','), '999');
  events.received({ seq: events.last.seq, value: { signature: 'internal', notes: 1, answers: 0 } });
  const permit = (await review).value;
  assert.ok(permit.token && !permit.signature);
  const remove = { action: 'removeInspected', id: '999', token: permit.token, ids: ['777'] };
  const other = await new Promise((resolve) =>
    events.request(
      remove,
      { id: 'fixture', url: 'https://x.com/home', frameId: 0, documentId: 'second' },
      resolve,
    ),
  );
  assert.match(other.error, /Reopen/);
  const commit = call(remove, true);
  await tick();
  assert.equal(events.last.action, 'deleteMany');
  assert.equal(events.last.ids.join(','), '999');
  assert.equal(events.last.signature, 'internal');
  events.received({ seq: events.last.seq, value: { changed: true } });
  assert.ok((await commit).value.changed);
  assert.match((await call(remove, true)).error, /Review/);
  console.log('PASS removal is bound to the reviewed post and document, single use only');
  for (const key of ['subjectType', 'comparison', 'contextSource']) assert(!(key in view));
  for (const item of [view.post, ...view.others]) {
    assert.equal(item.kind, 'report');
    assert(!('vector' in item || 'note' in item));
  }
  await call({ action: 'open', id: '999', tool: 'Copper & Ink' }, true);
  const params = new URL(events.open).searchParams;
  assert(!params.has('id'));
  assert.equal(params.get('tool'), 'Copper & Ink');
  assert.equal(params.get('demo'), '0');
  console.log('PASS X route boundaries, demo isolation, deep link and note redaction');

  await call({ action: 'capture', post: { ...original, read: 'user-supplied' } }, true);
  await tick();
  assert.equal(events.last.post.read, false);
  assert(!('note' in events.last.post));
  events.received({ seq: events.last.seq, value: false });
  await tick();
  assert(Object.keys(slots).some((k) => k.startsWith('event:')));
  events.alarm();
  await tick();
  events.received({ seq: events.last.seq, error: 'Malformed input' });
  await tick();
  assert(Object.keys(slots).some((k) => k.startsWith('held:event:')));
  const n = sent.length;
  const manual = call({ action: 'retry', demo: false });
  await tick();
  assert.deepEqual(
    sent
      .slice(n)
      .map((r) => r.action)
      .sort(),
    ['capture', 'retry'],
  );
  for (const r of sent.slice(n)) events.received({ seq: r.seq, value: true });
  await manual;
  await tick();
  assert(!Object.keys(slots).some((k) => k.includes('event:')));
  assert.equal(timers.size, 0);
  console.log('PASS negative acknowledgements stay durable and held posts can retry');
  delete slots.active;
  events.install({ reason: 'install' });
  assert.match(events.open, /demo=0/);
  await events.click();
  assert.match(events.open, /demo=0/);
  slots.active = false;
  await events.click();
  assert.match(events.open, /demo=0/);
  console.log('PASS first use and toolbar open the personal archive without enabling capture');
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
