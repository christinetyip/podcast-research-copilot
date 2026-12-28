// Private transport. Only bundled extension pages can select the demo database
// or mutate local settings. There is no page messaging or web-accessible API.
importScripts('routes.js');
const local = chrome.storage.local;
const service = 'local.podcast.research';
const extension = chrome.runtime.getURL('');
let port,
  seq = 0;
const pending = new Map();
local.setAccessLevel({ accessLevel: 'TRUSTED_CONTEXTS' });

function host(request) {
  if (!port) {
    const next = chrome.runtime.connectNative(service);
    port = next;
    next.onMessage.addListener(({ seq, value, error, portraitsChanged }) => {
      if (seq === 0 && portraitsChanged) {
        chrome.runtime.sendMessage({ action: 'portraitsChanged' }).catch(() => {});
        return;
      }
      const job = pending.get(seq);
      if (!job) return;
      clearTimeout(job.timer);
      pending.delete(seq);
      if (!error) job.resolve(value);
      else job.reject(Object.assign(Error(error), { rejectedByHost: true }));
    });
    next.onDisconnect.addListener(() => {
      const reason = chrome.runtime.lastError?.message || 'Archive disconnected';
      if (next !== port) return;
      port = null;
      for (const job of pending.values()) {
        clearTimeout(job.timer);
        job.reject(Error(reason));
      }
      pending.clear();
    });
  }
  return new Promise((resolve, reject) => {
    const id = ++seq;
    const investigating = request.action === 'ask';
    const timer = setTimeout(
      () => {
        pending.delete(id);
        reject(
          Error(
            investigating
              ? 'Time ran out. Narrow the search window or choose a smaller collection and ask again.'
              : 'Local host timed out. Check the bridge.',
          ),
        );
      },
      investigating ? request.remainingMs : 20000,
    );
    pending.set(id, { resolve, reject, timer });
    try {
      port.postMessage({ ...request, seq: id });
    } catch (e) {
      clearTimeout(timer);
      pending.delete(id);
      reject(e);
    }
  });
}

function archive(demo, { pitch, tool, id } = {}) {
  const url = new URL(extension + 'index.html');
  url.searchParams.set('demo', demo ? '1' : '0');
  if (pitch) url.searchParams.set('pitch', pitch);
  else if (tool) url.searchParams.set('tool', tool);
  else if (id) url.searchParams.set('id', id);
  return chrome.tabs.create({ url: url.href });
}
chrome.runtime.onInstalled.addListener(({ reason }) => {
  if (reason === 'install') archive(false);
});
// A paused personal archive should still open on the toolbar click.
chrome.action.onClicked.addListener(() => archive(false));

// One immutable event per delivery. Capture returns as soon as the event
// reaches Chrome storage. Failed host calls remain durable across restarts.
const delivering = new Set();
let running = false,
  rescan = false,
  replayHeld = false;
let reconnect,
  delay = 1500;
function reconnectSoon() {
  if (reconnect) return;
  // The alarm is still the durable fallback if Chrome suspends this worker.
  reconnect = setTimeout(() => {
    reconnect = null;
    drain();
  }, delay);
  delay = Math.min(30000, delay * 2);
}
function badge(value) {
  chrome.action.setBadgeBackgroundColor({ color: '#6953bf' });
  chrome.action.setBadgeText({ text: value });
}
async function drain() {
  rescan = true;
  if (running) return;
  running = true;
  try {
    do {
      rescan = false;
      const all = await local.get(null);
      const includeHeld = replayHeld;
      replayHeld = false;
      const events = Object.keys(all).filter(
        (k) => k.startsWith('event:') || (includeHeld && k.startsWith('held:event:')),
      );
      const priority = (e) => (e.inspected ? 1 : 0);
      events.sort((a, b) => priority(all[b]) - priority(all[a]) || all[a].seen - all[b].seen);
      for (const key of events) {
        if (delivering.has(key)) continue;
        try {
          const acknowledged = await host({ action: 'capture', demo: false, post: all[key] });
          if (acknowledged !== true) throw Error('Missing capture acknowledgement');
          await local.remove(key);
          clearTimeout(reconnect);
          reconnect = null;
          delay = 1500;
        } catch (e) {
          badge('!');
          if (!e.rejectedByHost) {
            if (includeHeld) replayHeld = true;
            reconnectSoon();
            return;
          }
          // Isolate rejected rows so one bad post cannot block later events.
          if (!key.startsWith('held:')) {
            await local.set({ ['held:' + key]: all[key] });
            await local.remove(key);
          }
        }
        if (rescan && !includeHeld) break;
      }
    } while (rescan);
    clearTimeout(reconnect);
    reconnect = null;
    delay = 1500;
    if (!Object.keys(await local.get(null)).some((k) => k.startsWith('held:'))) badge('');
  } catch {
    badge('!');
  } finally {
    running = false;
    // A capture can arrive while the final badge/queue check is in flight.
    if (rescan) queueMicrotask(drain);
  }
}
chrome.alarms.create('retry', { periodInMinutes: 1 });
chrome.alarms.onAlarm.addListener(drain);
chrome.runtime.onStartup.addListener(drain);

function validPost(p) {
  return (
    p &&
    typeof p.id === 'string' &&
    /^\d{1,20}$/.test(p.id) &&
    typeof p.handle === 'string' &&
    /^[a-z0-9_]{1,15}$/i.test(p.handle) &&
    typeof p.body === 'string' &&
    p.body.length <= 30000 &&
    p.body.trim() &&
    Number.isSafeInteger(p.published) &&
    Number.isSafeInteger(p.seen)
  );
}
// Only send captured fields through the durable outbox. Demo records, notes
// and client-supplied extraction fields are never accepted here.
function captured(p) {
  const { id, handle, body, published, seen } = p;
  return {
    id,
    handle,
    body,
    published,
    seen,
    ...(p.inspected === true &&
    p.keep === true &&
    typeof p.photo === 'string' &&
    /^\d{1,24}\/[\w-]{1,120}\.(?:jpg|jpeg|png|webp)$/.test(p.photo)
      ? { photo: p.photo, photoMs: Date.now() }
      : {}),
    ...(/^\d{1,20}$/.test(p.replyTo) && typeof p.replyTo === 'string' ? { replyTo: p.replyTo } : {}),
    author: typeof p.author === 'string' ? p.author.slice(0, 100) : handle,
    inspected: p.inspected === true,
    keep: p.inspected === true && p.keep === true,
    read: p.read === true,
  };
}
// X gets a short-lived, single-use removal review for its current panel only.
// Never pass a database signature, private note or arbitrary ID list to X.
const inspections = new Map();
async function handle(req, sender) {
  const received = performance.now();
  const { active = false, automatic = false } = await local.get(['active', 'automatic']);
  const page = sender.id === chrome.runtime.id && sender.url?.startsWith(extension);
  if (!page) {
    if (
      sender.id !== chrome.runtime.id ||
      !sender.url?.startsWith('https://x.com/') ||
      sender.frameId !== 0 ||
      req.demo ||
      ![
        'captureMode',
        'capture',
        'preview',
        'cancelPreview',
        'panel',
        'open',
        'reviewRemoval',
        'removeInspected',
        'addInspectedTool',
      ].includes(req.action)
    )
      throw Error('Forbidden');
    if (req.action === 'captureMode') return { active, automatic };
    if (!active) throw Error('Capture paused');
    const path = new URL(sender.url).pathname;
    if (!supportsXPosts(path) && req.action !== 'cancelPreview')
      throw Error('Private route or unsupported page');
    if (req.action !== 'capture' && (typeof req.id !== 'string' || !/^\d{1,20}$/.test(req.id)))
      throw Error('Invalid source');
    const doc = sender.documentId;
    const token =
      doc && typeof req.token === 'string' && /^[a-f0-9-]{36}$/.test(req.token)
        ? doc + ':' + req.token
        : null;
    if (req.action === 'preview' || req.action === 'cancelPreview') {
      if (!token || automatic) return false;
      if (req.action === 'cancelPreview') return host({ action: 'cancelPreview', token });
      if (!validPost(req.post) || req.post.id !== req.id) return false;
      return host({ action: 'preview', token, post: captured(req.post) });
    }
    if (req.action === 'panel' && doc && inspections.get(doc)?.id !== req.id) {
      if (inspections.size >= 64) inspections.delete(inspections.keys().next().value);
      inspections.set(doc, { id: req.id });
    }
    if (req.action === 'addInspectedTool') {
      const current = inspections.get(doc);
      if (
        !current ||
        current.id !== req.id ||
        !current.toolRevision ||
        current.toolRevision !== req.toolRevision
      )
        return { changed: true };
      const { id, toolRevision } = current;
      return host({
        action: 'addInspectedTool',
        demo: false,
        id,
        toolRevision,
        mention: req.mention,
        label: req.label,
      });
    }
    if (req.action === 'reviewRemoval' || req.action === 'removeInspected') {
      const current = inspections.get(doc);
      if (!current || current.id !== req.id) throw Error('Reopen the post to review removal.');
      const ids = [current.id];
      if (req.action === 'reviewRemoval') {
        const preview = await host({ action: 'previewDelete', demo: false, ids });
        if (preview.changed || !preview.signature || current !== inspections.get(doc))
          return { changed: true };
        const token = crypto.randomUUID();
        current.review = { token, signature: preview.signature, expires: performance.now() + 60000 };
        return { token, notes: preview.notes, answers: preview.answers };
      }
      const review = current.review;
      if (!review || review.token !== req.token || review.expires <= performance.now())
        throw Error('Review the post again before removing it.');
      delete current.review;
      req = { action: 'deleteMany', demo: false, ids, signature: review.signature };
    } else
      req = {
        action: req.action,
        token,
        gestureMs: req.gestureMs,
        receipt: req.receipt === true,
        demo: false,
        id: req.id,
        pitch: /^\d{1,22}$/.test(req.pitch) ? req.pitch : '',
        tool: typeof req.tool === 'string' ? req.tool.slice(0, 100) : '',
        post: req.post,
      };
  }
  if (req.action === 'example' && (!page || req.demo !== true)) throw Error('Demo only');
  if (req.action === 'setActive') {
    if (req.demo) throw Error('Open the personal archive to change capture');
    const enabled = req.active === true;
    if (!enabled) {
      inspections.clear();
      if (port) host({ action: 'cancelPreview' }).catch(() => {});
    }
    const all = req.automatic ?? automatic;
    await local.set({ active: enabled, automatic: all });
    for (const tab of await chrome.tabs.query({})) {
      if (tab.id != null)
        chrome.tabs.sendMessage(tab.id, { active: enabled, automatic: all }).catch(() => {});
    }
    return enabled;
  }
  if (req.action === 'open') {
    await archive(page && req.demo === true, req);
    return true;
  }
  if (req.action === 'capture' && !req.demo) {
    if (!active || !validPost(req.post) || (!automatic && req.post.inspected !== true))
      throw Error('Invalid capture or capture paused');
    const key = 'event:' + crypto.randomUUID(),
      post = captured(req.post);
    // Only committed posts can enter this branch. Retain the durable retry
    // path, while giving an inspection its database receipt immediately.
    if (req.receipt && post.inspected) {
      delivering.add(key);
      try {
        await local.set({ [key]: post });
        const gestureMs =
          !page &&
          sender.documentId &&
          Number.isSafeInteger(req.gestureMs) &&
          req.gestureMs <= Date.now()
            ? req.gestureMs
            : null;
        const receipt = await host({
          action: 'capture',
          post,
          receipt: true,
          token: req.token,
          gestureMs,
        });
        if (typeof receipt?.saved !== 'boolean') throw Error('Missing receipt');
        await local.remove(key);
        if (!receipt.saved) return { saved: false };
        return receipt;
      } catch (error) {
        badge('!');
        reconnectSoon();
        throw error;
      } finally {
        delivering.delete(key);
      }
    }
    try {
      await local.set({ [key]: post });
    } catch (error) {
      badge('!');
      throw error;
    }
    drain();
    return true;
  }
  if (req.action === 'overview') {
    if (req.demo) return host(req);
    const keys = Object.keys(await local.get(null));
    return {
      ...(await host(req)),
      active,
      automatic,
      queue: keys.filter((k) => k.startsWith('event:')).length,
      held: keys.filter((k) => k.startsWith('held:')).length,
    };
  }
  if (req.action === 'retry' && !req.demo) {
    replayHeld = true;
    drain();
  }
  if (req.action === 'delete' || req.action === 'deleteMany') {
    const value = await host(req);
    if (value?.changed) return value;
    const ids = new Set(req.action === 'delete' ? [req.id] : req.ids);
    for (const id of ids)
      chrome.runtime.sendMessage({ action: 'sourceRemoved', demo: !!req.demo, id }).catch(() => {});
    if (req.demo) return value;
    const all = await local.get(null);
    await local.remove(Object.keys(all).filter((k) => /^(held:)?event:/.test(k) && ids.has(all[k]?.id)));
    return value;
  }
  if (req.action === 'ask') {
    // Storage and dispatch overhead count against the same deadline as tool
    // execution. The caller also runs its own timer, independent of the host.
    const budget = Number.isSafeInteger(req.remainingMs) ? req.remainingMs : 60000;
    const remainingMs = Math.floor(Math.min(60000, budget) - (performance.now() - received));
    if (remainingMs <= 0) throw Error('Time ran out. Narrow the question and ask again.');
    req = { ...req, remainingMs };
  }
  const value = await host(req);
  if (!page && req.action === 'panel') {
    const safe = (p) => {
      if (!p) return null;
      const {
        id,
        author,
        handle,
        body,
        published,
        tools,
        thumbnail,
        entityMatches,
        status,
        origin,
        kind,
        editorial,
      } = p;
      return {
        id,
        author,
        handle,
        body,
        published,
        tools,
        thumbnail,
        entityMatches,
        status,
        origin,
        kind,
        editorial,
      };
    };
    const { post, others, authors, count, mentionTool, matchCounts, relatedTools } = value;
    const current = inspections.get(sender.documentId);
    if (current && current.id === req.id) current.toolRevision = value.toolRevision;
    return {
      pitch: value.pitch,
      post: safe(post),
      others: others.map(safe),
      authors,
      count,
      mentionTool,
      matchCounts,
      relatedTools,
      toolRevision: value.toolRevision,
    };
  }
  return value;
}
chrome.runtime.onMessage.addListener((req, sender, send) => {
  handle(req, sender).then(
    (value) => send({ value }),
    (error) => send({ error: error.message }),
  );
  return true;
});
