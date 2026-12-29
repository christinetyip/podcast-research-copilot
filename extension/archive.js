'use strict';
const $ = (s) => document.querySelector(s),
  dash = $('#dash'),
  dialog = $('#dialog');
const replay = globalThis.copilotReplay;
const params = new URLSearchParams(location.search),
  demo = !replay && params.get('demo') === '1';
const call = (action, args = {}) => api({ ...args, action, demo });
const e = (v) =>
  String(v ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const n = (x) => Number(x).toLocaleString(),
  count = (x, word = 'post') => n(x) + ' ' + word + (x === 1 ? '' : 's');
const unique = (items) => [...new Set(items.filter(Boolean))];
const join = (items, render) => items.map(render).join('');
const button = (action, label, value = label, cls = 'link', kind = '') =>
  `<button type="button" class="${cls}" data-action="${action}" data-value="${e(value)}"${kind ? ' data-kind="' + e(kind) + '"' : ''}>${e(label)}</button>`;
const options = (items, selected) =>
  join(
    Object.entries(items),
    ([value, label]) =>
      `<option value="${e(value)}" ${String(selected) === value ? 'selected' : ''}>${e(label)}</option>`,
  );
const choices = (items) => Object.fromEntries(items.map((x) => [x, x]));
const filters = { '': 'All posts', annotated: 'Annotated' };
const windows = {
  0: 'All time',
  24: 'Last 24h',
  48: 'Last 48h',
  168: 'Last 7 days',
  720: 'Last 30 days',
};
let data,
  version = 0,
  toastTimer,
  investigation,
  modalVersion = 0,
  refreshing = false;
function toast(message) {
  $('#toast').textContent = message;
  $('#toast').hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ($('#toast').hidden = true), 4200);
}
function error(err) {
  if (dialog.open) $('#error').textContent = err.message;
  else toast(err.message);
}
function empty(title, hint = '') {
  return `<div class="empty"><b>${e(title)}</b>${e(hint)}</div>`;
}
const date = (t) =>
  new Date(t * 1000).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
const kindLabel = (p) =>
  ({
    firsthand: 'Reported test',
    creator: 'Creator explanation',
    criticism: 'Criticism',
    announcement: 'Announcement',
    correction: 'Correction',
    repeat: 'Repeated claim',
    prediction: 'Prediction',
    advice: 'Advice',
  })[p.kind];
const origin = (p) =>
  (({
    recorded: 'Recorded Flint',
    authored: 'Authored example',
    live: 'Live Flint',
    source: 'Original',
  })[p.origin] || 'Original') + (p.manual?.length ? ' · Edited locally' : '');
function highlight(body) {
  // Highlight literal clues in the original, never inferred or generated text.
  if (!view.q || !body) return e(body);
  const clues = unique(view.q.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [])
    .filter(
      (w) =>
        w.length >= 3 &&
        !['the', 'and', 'with', 'from', 'that', 'what', 'who', 'how', 'for', 'was', 'did'].includes(w),
    )
    .slice(0, 12);
  return body
    .split(/([\p{L}\p{N}]+)/gu)
    .map((w) => (clues.includes(w.toLowerCase()) ? '<mark>' + e(w) + '</mark>' : e(w)))
    .join('');
}
function matchNote(m) {
  const label =
    m.certainty === 'likely' ? 'Likely ' + m.name + ' · Why?' : 'Confirmed locally · ' + m.name;
  const link =
    !demo && /^\d+$/.test(m.release_id)
      ? ` <a href="https://x.com/i/status/${m.release_id}" target="_blank" rel="noopener noreferrer">View announcement ↗</a>`
      : '';
  return `<details class="evidence"><summary>${e(label)}</summary><p>${e(m.why || 'A local correction groups this mention. The original wording is preserved.')}${link}</p></details>`;
}
function avatar(p, cls = '') {
  const initial = Array.from(p.author || p.handle || '?')[0].toUpperCase();
  return `<span class="avatar ${cls}" data-portrait="${e(p.id)}" aria-hidden="true" title="@${e(p.handle)}">${e(initial)}</span>`;
}
function contributors(rows) {
  const people = new Map();
  for (const p of rows) if (!people.has(p.handle.toLowerCase())) people.set(p.handle.toLowerCase(), p);
  return (
    '<span class="contributors">' +
    join([...people.values()].slice(0, 4), (p) => avatar(p, 'tiny')) +
    '</span>'
  );
}
// Render initials synchronously. Look up only the posts currently displayed.
if (!demo) {
  let generation = 0,
    frame;
  function refreshPortraits() {
    const at = ++generation;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(async () => {
      const nodes = [...document.querySelectorAll('[data-portrait]')];
      const ids = unique(nodes.map((node) => node.dataset.portrait));
      for (let i = 0; i < ids.length; i += 48) {
        const batch = ids.slice(i, i + 48);
        let images;
        try {
          images = await call('portraits', { ids: batch });
        } catch {
          return;
        }
        if (at !== generation) return;
        for (const node of nodes) {
          const id = node.dataset.portrait;
          if (!node.isConnected || !batch.includes(id)) continue;
          const previous = node.querySelector('img');
          if (!images[id]) {
            previous?.remove();
            continue;
          }
          const url = 'data:image/jpeg;base64,' + images[id];
          if (previous?.src === url) continue;
          const image = new Image();
          image.alt = '';
          image.onload = () => {
            if (at !== generation || !node.isConnected) return;
            previous?.remove();
            node.append(image);
          };
          image.src = url;
        }
      }
    });
  }
  new MutationObserver((changes) => {
    if (
      changes.some((c) =>
        [...c.addedNodes].some(
          (n) =>
            n.nodeType === 1 && (n.matches('[data-portrait]') || n.querySelector('[data-portrait]')),
        ),
      )
    )
      refreshPortraits();
  }).observe(document.body, { subtree: true, childList: true });
  globalThis.chrome?.runtime?.onMessage?.addListener((m) => {
    if (m.action === 'portraitsChanged' || (m.action === 'sourceRemoved' && !m.demo)) refreshPortraits();
  });
}
const pageSize = 30;
const selected = new Set();
let anchor;
function clearSelection() {
  selected.clear();
  anchor = null;
}
function selectionBar() {
  return (
    '<div class="selectBar" role="group" aria-label="Select archive posts">' +
    '<label><input id="selectPage" type="checkbox">Select page</label>' +
    '<span id="selectionCount" aria-live="polite"></span>' +
    button('clearSelection', 'Clear') +
    button('deleteSelection', 'Delete selected', '', 'secondary danger') +
    '</div>'
  );
}
const postBoxes = () => [...dash.querySelectorAll('.pickPost')];
function syncSelection() {
  const all = $('#selectPage');
  if (!all) return;
  const boxes = postBoxes();
  const available = new Set(boxes.map((box) => box.value));
  for (const id of selected) if (!available.has(id)) selected.delete(id);
  for (const box of boxes) box.checked = selected.has(box.value);
  const size = selected.size;
  all.checked = size === boxes.length;
  all.indeterminate = size > 0 && !all.checked;
  $('#selectionCount').textContent = size
    ? n(size) + ' selected'
    : count(boxes.length) + ' on this page';
  $('.selectBar [data-action=clearSelection]').hidden = !size;
  $('.selectBar [data-action=deleteSelection]').disabled = !size;
}
dash.addEventListener('click', (event) => {
  const box = event.target;
  const set = (id, yes) => (yes ? selected.add(id) : selected.delete(id));
  if (box.id === 'selectPage') {
    clearSelection();
    for (const row of postBoxes()) set(row.value, box.checked);
  } else if (box.matches('.pickPost')) {
    const ids = postBoxes().map((b) => b.value);
    const i = ids.indexOf(anchor),
      j = ids.indexOf(box.value);
    if (event.shiftKey && i !== -1) {
      for (const id of ids.slice(Math.min(i, j), Math.max(i, j) + 1)) set(id, box.checked);
    } else set(box.value, box.checked);
    anchor = box.value;
  } else return;
  syncSelection();
});
async function confirmRemoval(ids, source = '') {
  const current = modalVersion,
    page = version;
  const preview = await call('previewDelete', { ids });
  if (current !== modalVersion || page !== version) return;
  if (preview.changed) {
    closeModal();
    refresh();
    return toast('Your selection changed. Review the remaining posts.');
  }
  const label = count(ids.length);
  const affected = preview.answers
    ? '<p class="notice">' +
      count(preview.answers, 'saved answer') +
      ' will stay in history with a source warning. Saved wording may still include details from these posts.</p>'
    : '';
  modal(
    source ? 'Remove from local archive?' : 'Delete ' + label + ' from your archive?',
    source +
      '<p>This permanently removes ' +
      label +
      ' and ' +
      count(preview.notes, 'private note') +
      '. X stays unchanged.</p>' +
      affected +
      '<p class="muted">Search, episode ideas and future answers will update. To save a fresh copy, hover on X for 1.5 seconds or press Option + X.</p>' +
      '<div class="actions">' +
      button('close', 'Cancel', '', 'secondary') +
      '<button type="submit" class="ask danger">' +
      (source ? 'Remove locally' : 'Delete ' + label) +
      '</button></div>',
    async () => {
      const at = modalVersion;
      const result = await call('deleteMany', { ids, signature: preview.signature });
      if (at !== modalVersion) return;
      closeModal();
      if (result.changed) toast('The posts or their saved answers changed. Review the selection again.');
      else {
        clearSelection();
        toast('Deleted ' + label + ' from the local archive.');
      }
      refresh();
    },
  );
}

const canLive = () => data?.launcherConfigured !== false && data?.engine !== 'Launcher not configured';
function modal(title, content, submit, lightDismiss = false) {
  closeModal();
  $('#toast').hidden = true;
  dialog.innerHTML = `<div class="between"><h2 id="modalHeading">${e(title)}</h2>${button('close', 'Close')}</div>
    <form>${content}<p role="alert" id="error" class="danger"></p></form>`;
  const form = dialog.querySelector('form'),
    current = modalVersion;
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    if (!submit || form.ariaBusy === 'true') return;
    form.ariaBusy = 'true';
    $('#error').textContent = '';
    try {
      await submit(new FormData(form), form);
    } catch (err) {
      if (current === modalVersion) error(err);
    } finally {
      form.ariaBusy = 'false';
    }
  };
  // Native light dismissal treats a drag starting inside the dialog as an
  // inside click. Only opt in for non-editing lists.
  dialog.setAttribute('closedby', lightDismiss ? 'any' : 'closerequest');
  dialog.showModal();
}
function closeModal() {
  clearInterval(historyTimer);
  checkHistory = null;
  modalVersion++;
  stopAttempt();
  if (dialog.open) dialog.close();
  dialog.replaceChildren();
}
const submitButton = (label = 'Save', danger = false) =>
  `<div class="actions"><button type="submit" class="ask${danger ? ' danger' : ''}">${e(label)}</button></div>`;
const field = (key, label, value = '') =>
  `<label class="field">${e(label)}<textarea name="${key}">${e(value)}</textarea></label>`;
const check = (key, label, yes) =>
  `<label class="field"><input type="checkbox" name="${key}" ${yes ? 'checked' : ''}>${e(label)}</label>`;
function stopAttempt() {
  const job = investigation;
  if (!job) return;
  $('#answer').hidden = false;
  investigation = null;
  clearTimeout(job.timer);
  clearInterval(job.poll);
  clearInterval(job.clock);
  call('cancel', { token: job.token }).catch(() => {});
}
function elapsed(job) {
  return ((60000 - remaining(job.deadline)) / 1000).toFixed(1) + 's';
}
function submitState(hide, disabled = hide) {
  const submit = $('#submitAsk');
  submit.disabled = disabled;
  submit.parentElement.hidden = hide;
}
function explain(job, text) {
  if (job !== investigation) return;
  stopAttempt();
  $('#answer').innerHTML =
    `<div class="take"><b>Investigation stopped · ${job.duration || elapsed(job)}</b>${e(text)}</div>`;
  submitState(false);
}
const timeoutMessage =
  'The 60-second limit was reached. Narrow your search or try again when Flint is available.';
function showAnswer(result, duration) {
  const refs = new Set();
  const cited = (text) =>
    e(text).replace(/\[(\d+)\]/g, (tag, index) => {
      const ref = Number(index);
      if (ref < 1 || ref > Math.min(result.reports.length, 12)) return tag;
      refs.add(ref);
      if (!result.reports[ref - 1].post)
        return '<span class="missing" title="Deleted or expired">' + tag + '</span>';
      return (
        '<button type="button" class="cite" data-action="citation" data-value="' +
        ref +
        '" aria-label="Read source ' +
        ref +
        '">' +
        tag +
        '</button>'
      );
    });
  const label =
    result.origin === 'live'
      ? 'Live Flint'
      : result.origin === 'demo'
        ? 'Demo · retrieval only'
        : 'Source excerpts';
  const asOf = new Date(result.asOf * 1000).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
  });
  const answer = cited(result.take);
  const unknown = result.unknown && result.origin !== 'demo' ? cited(result.unknown) : '';
  const sources = result.reports.slice(0, 12).map((r, i) => ({
    used: refs.has(i + 1),
    html: !r.post
      ? `<p class="missing">[${i + 1}] Source unavailable · Deleted or expired</p>`
      : `<details class="evidence" data-ref="${i + 1}"><summary>${avatar(r.post, 'tiny')}<span>[${i + 1}] @${e(r.post.handle)} · ${e(r.text)} ↓</span></summary>
      ${r.post.caveat ? '<p>Caveat · ' + e(r.post.caveat) + '</p>' : ''}${entry(r.post, false)}</details>`,
  }));
  const others = sources.filter((x) => !x.used);
  return (
    unavailable(result.missing) +
    `<p class="muted">${duration ? '<strong>Completed in ' + e(duration) + '</strong> · ' : ''}Sources as of ${e(asOf)}</p>
    <div class="take"><b>${result.partial ? 'Partial answer' : 'Answer'} · ${label}</b>
    ${result.reason ? '<p>' + e(result.reason) + '</p>' : ''}<p>${answer}</p></div>
    ${unknown ? '<p><strong>Unknown</strong> · ' + unknown + '</p>' : ''}
    ${result.question === undefined ? `<div id="saveControls" class="actions">${button('saveAnswer', 'Save answer', '', 'ask')}${button('close', 'Close without saving', '', 'secondary')}</div>` : ''}
    <details class="evidence"><summary>Coverage · ${n(result.examined)} of ${n(result.matches)} matches examined · ${refs.size} cited ↓</summary>
      <p>Up to 12 matching posts are selected. Live Flint receives up to 1,800 characters of each original plus extracted findings and caveats. A citation links a claim to a source. Check the original to verify it.</p>
      <p>${count(result.testers, 'author')} with apparent firsthand experience · ${count(result.relayed || 0, 'relayed report')} · ${count(result.repeats, 'exact text duplicate')}. Independent replication is unverified.</p>
      ${result.examined < result.matches ? '<p>Only part of this selection was examined.</p>' : ''}</details>
    ${
      refs.size
        ? '<h3>Cited by Flint</h3>' +
          join(
            sources.filter((x) => x.used),
            (x) => x.html,
          )
        : ''
    }
    ${others.length ? (refs.size ? `<details class="evidence"><summary>Other matches · ${others.length} uncited</summary><p>These posts were selected for context. They may be unrelated to the answer.</p>${join(others, (x) => x.html)}</details>` : '<h3>Retrieved posts</h3>' + join(others, (x) => x.html)) : ''}`
  );
}
// One immutable deadline for the question, including host and display time.
const deadlineForQuestion = () => ({ wall: Date.now() + 60000, mono: performance.now() + 60000 });
const remaining = (end) => Math.floor(Math.min(end.wall - Date.now(), end.mono - performance.now()));
async function investigate(question, selection) {
  const deadline = deadlineForQuestion();
  stopAttempt();
  const job = { token: crypto.randomUUID(), deadline };
  investigation = job;
  const remainingMs = remaining(deadline);
  if (remainingMs <= 0) return explain(job, timeoutMessage);
  submitState(true);
  $('#answer').innerHTML =
    `<p>Investigating… <span id="elapsed" aria-live="off" style="font-variant-numeric:tabular-nums">0s</span> · ${button('stop', 'Stop')}</p><progress aria-label="Investigation pending"></progress>`;
  const display = $('#elapsed');
  job.clock = setInterval(() => {
    if (job === investigation && !job.shown)
      display.textContent = Math.floor((60000 - remaining(deadline)) / 1000) + 's';
  }, 250);
  job.timer = setTimeout(() => explain(job, timeoutMessage), remainingMs);
  try {
    const result = await call('ask', { question, scope: selection, token: job.token, remainingMs });
    if (job !== investigation) return;
    if (remaining(deadline) <= 0) return explain(job, timeoutMessage);
    if (result.token !== job.token || !Number.isFinite(result.asOf))
      return explain(job, 'Could not confirm the source snapshot. Press Ask Flint to try again.');
    job.ids = new Set(result.reports.map((r) => String(r.post.id)));
    let checking = false;
    const verify = async () => {
      if (checking || job !== investigation || job.saving) return;
      checking = true;
      try {
        const valid = await call('valid', { token: job.token });
        if (job !== investigation || job.saving) return;
        if (valid !== true) {
          $('#answer').replaceChildren();
          return explain(
            job,
            valid === false
              ? 'A source was deleted. Review the remaining sources and press Ask Flint to ask again.'
              : 'Could not confirm the evidence. Check the archive connection and ask again.',
          );
        }
        if (!job.shown) {
          if (remaining(deadline) <= 0) return explain(job, timeoutMessage);
          clearTimeout(job.timer);
          job.shown = true;
          clearInterval(job.clock);
          job.duration = elapsed(job);
          $('#answer').innerHTML = showAnswer(result, job.duration);
          job.poll = setInterval(verify, 1000);
        }
        $('#answer').hidden = document.hidden;
      } catch {
        if (!job.saving)
          explain(
            job,
            'Could not verify the current evidence. Check your archive connection and ask again.',
          );
      } finally {
        checking = false;
      }
    };
    job.verify = verify;
    await verify();
  } catch (err) {
    explain(job, err.message + ' Check the selected scope and Flint connection, then try again.');
  }
}
globalThis.chrome?.runtime?.onMessage?.addListener((message) => {
  if (message.action !== 'sourceRemoved' || message.demo !== demo) return;
  checkHistory?.();
  if (!investigation) return;
  const job = investigation;
  if (job.ids?.has(String(message.id))) {
    if (job.saving) {
      job.lost = true;
      $('#answer').replaceChildren($('#saveControls'));
      return;
    }
    explain(job, 'A source was deleted. Review the remaining sources and press Ask Flint to ask again.');
  } else job.verify?.();
});
let historyTimer, checkHistory;
const unavailable = (size) =>
  size ? '<p class="missing">' + count(size, 'source') + ' unavailable · Deleted or expired</p>' : '';
function historyView(token = '', offset = 0, receipt = '') {
  modal(token ? 'Saved answer' : 'Saved answers', '<div id="history">Loading saved answers…</div>');
  const at = modalVersion,
    box = $('#history');
  let revision,
    busy = false,
    again = false;
  async function load(force = false) {
    if (at !== modalVersion || document.hidden) return;
    if (busy) {
      again = true;
      return;
    }
    busy = true;
    try {
      if (!force && revision !== undefined && (await call('savedRevision')) === revision) return;
      if (at !== modalVersion) return;
      const data = await (token ? call('savedAnswer', { token }) : call('savedAnswers', { offset }));
      if (at !== modalVersion) return;
      const open = [...box.querySelectorAll('details')].map((d) => d.open);
      const scroll = box.parentElement.scrollTop;
      revision = data?.revision;
      if (token) {
        box.innerHTML =
          button('history', '← Saved answers', offset) +
          (data
            ? '<h3>' +
              e(data.question) +
              '</h3><p class="muted">' +
              e(scopeName(data.scope)) +
              ' · Source previews reflect the current archive.</p>' +
              '<div id="answer">' +
              showAnswer(data, data.duration) +
              '</div>' +
              button('removeAnswer', 'Remove saved answer', token, 'secondary danger')
            : empty('This saved answer was removed.'));
      } else {
        if (offset && !data.items.length) return historyView('', Math.max(0, offset - 30));
        box.innerHTML =
          (receipt ? '<p class="notice">' + e(receipt) + '</p>' : '') +
          '<p class="muted">Only answers you save appear here. They stay on this Mac until you remove them.</p>' +
          (join(
            data.items,
            (row) =>
              '<button type="button" class="option pastAnswer" data-action="readAnswer" data-value="' +
              e(row.token) +
              '" data-kind="' +
              offset +
              '"><b>' +
              e(row.question) +
              '</b><small>' +
              e(date(row.saved)) +
              ' · ' +
              e(row.duration) +
              '</small>' +
              unavailable(row.missing) +
              '</button>',
          ) || empty('No saved answers yet', 'Choose Save answer after an investigation.')) +
          '<div class="between">' +
          (offset ? button('history', '← Newer', offset - 30) : '') +
          (data.more ? button('history', 'Older →', offset + 30) : '') +
          '</div>';
      }
      box.querySelectorAll('details').forEach((d, i) => (d.open = !!open[i]));
      box.parentElement.scrollTop = scroll;
    } catch {
      if (at !== modalVersion) return;
      revision = undefined;
      box.innerHTML =
        empty('Can’t verify saved answers', 'Check your local archive connection.') +
        button('reloadHistory', 'Try again');
    } finally {
      busy = false;
      if (again) {
        again = false;
        load(true);
      }
    }
  }
  checkHistory = () => load(true);
  historyTimer = setInterval(() => load(), 1500);
  load(true);
}
async function saveAnswer() {
  const job = investigation;
  if (!job?.shown || job.saving) return;
  job.saving = true;
  const actions = $('#saveControls');
  actions.textContent = 'Saving on this Mac…';
  try {
    const receipt = await call('saveAnswer', { token: job.token, duration: job.duration });
    if (job !== investigation) return;
    if (receipt !== job.token) throw Error();
    historyView('', 0, 'Answer saved on this Mac.');
  } catch {
    if (job !== investigation) return;
    job.saving = false;
    actions.innerHTML =
      '<span>Couldn’t confirm the save. Retrying won’t run Flint again.</span>' +
      button('saveAnswer', 'Retry save', '', 'ask') +
      button('history', 'Check saved answers', 0) +
      button('close', 'Close');
    if (job.lost) $('#answer').replaceChildren(actions);
  }
}

function ask(pitch) {
  const current = pitch ? { pitch } : scope();
  modal(
    'Ask Flint',
    `<p class="muted">Experimental · ${demo ? 'Synthetic archive' : 'Local archive'} · Up to 60 seconds</p>
    ${demo && data.mode !== 'live' ? '<p class="notice">Replay shows matching originals only. Live Flint is off.</p>' : !canLive() ? '<p class="notice">No Flint server configured. You can still search the archive.</p>' : !data.enabled ? '<p class="notice">Enable inference in Privacy & capture to ask Flint. Archive search works independently.</p>' : ''}
    <label class="field">Scope<select name="scope">${Object.keys(current).length ? '<option value="here">' + e(scopeName(current)) + '</option>' : ''}<option value="all">Entire retained archive</option></select></label>
    <label class="field">Question<textarea name="question" required placeholder="What did people actually test? What remains uncertain?"></textarea></label>
    <p class="muted">Uses sources as they are when you press Ask Flint. Deleted sources and private notes are excluded.</p>
    <div class="actions"><button class="ask" id="submitAsk">Ask Flint</button></div>
    <div id="answer" aria-live="polite"></div>`,
    (form) => {
      if (investigation || $('#submitAsk').disabled) return;
      const q = form.get('question').trim();
      if (!q) throw Error('Enter a question.');
      investigate(q, form.get('scope') === 'here' ? current : {});
    },
  );
  if ((!demo || data.mode === 'live') && (!data.enabled || !canLive())) {
    $('#submitAsk').disabled = true;
    return;
  }
  dialog.querySelector('form').oninput = () => {
    stopAttempt();
    $('#answer').replaceChildren();
    submitState(false);
  };
  dialog.querySelector('textarea').focus();
}
async function save(action, args, message) {
  const current = modalVersion;
  await call(action, args);
  if (current !== modalVersion) return;
  closeModal();
  toast(message);
  await refresh();
}
async function menu(id, action = 'menu') {
  const current = modalVersion,
    p = await call('get', { id });
  if (current !== modalVersion) return;
  if (!p) throw Error('This post is no longer available.');
  const source = `<p class="postText">@${e(p.handle)} · ${e(p.body)}</p>`;
  const edit = (changes) => save('edit', { id, changes }, 'Saved locally');
  if (action === 'menu') {
    const items = {
      note: p.note ? 'Edit private note' : 'Add private note',
      ...(p.status === 'ready' ? { toolEdit: 'Edit tools & models' } : {}),
      correction: 'Correct extracted information',
      ...(!demo && data.enabled && ['ready', 'failed'].includes(p.status)
        ? { reanalyze: 'Reanalyze with Flint' }
        : {}),
      remove: 'Remove from local archive',
    };
    modal(
      'This post',
      source +
        join(Object.entries(items), ([key, text]) =>
          button(key, text, id, 'option' + (key === 'remove' ? ' danger' : '')),
        ),
    );
  } else if (action === 'reanalyze') {
    return save('reanalyze', { id }, 'Queued for fresh analysis · Notes and corrections kept');
  } else if (action === 'toolEdit') {
    const originals = p.sourceTools || [],
      aliases = p.toolAliases || {};
    const input = (key, label, value = '') =>
      `<label class="field">${e(label)}<input name="${key}" maxlength="80" list="knownTools" value="${e(value)}"></label>`;
    modal(
      'Tools & models',
      source +
        '<p>Correct this post’s archive names. The original stays intact. A confirmed spelling for the same version can also group other posts.</p>' +
        join(originals, (name, i) => {
          const label = aliases[name.toLowerCase()];
          const match = p.entityMatches?.find((m) => m.direct === name);
          const auto = match && !label;
          return (
            input('tool' + i, name, label || name) +
            (auto
              ? '<p class="muted">Currently grouped under ' +
                e(match.name) +
                (match.certainty === 'likely' ? ' · Likely' : ' · Shared spelling') +
                '</p>'
              : '') +
            (auto || label === name
              ? check(
                  'literal' + i,
                  'Keep ' + name + ' exactly as written for this post',
                  label === name,
                )
              : '')
          );
        }) +
        '<datalist id="knownTools">' +
        options(choices((data.tools || []).map((t) => t.name))) +
        '</datalist>' +
        '<details><summary>Add a missed mention</summary><label class="field">Exact name in the post<input name="mention" maxlength="80"></label>' +
        input('canonical', 'Archive name (optional)') +
        '</details>' +
        (Object.keys(aliases).length ? check('clear', 'Restore automatic names', false) : '') +
        submitButton(),
      (f) => {
        const updates = new Map();
        originals.forEach((name, i) => {
          const label = f.get('tool' + i).trim();
          if (f.has('literal' + i)) updates.set(name, name);
          else if (label && label !== name) updates.set(name, label);
        });
        const mention = f.get('mention').trim(),
          canonical = f.get('canonical').trim();
        if (canonical && !mention && !f.has('clear')) throw Error('Enter the exact name from the post.');
        if (mention) updates.set(mention, canonical || mention);
        return edit({
          toolAliases: f.has('clear') || !updates.size ? null : Object.fromEntries(updates),
        });
      },
    );
    originals.forEach((name, i) => {
      const pin = dialog.querySelector('[name="literal' + i + '"]');
      if (!pin) return;
      const field = dialog.querySelector('[name="tool' + i + '"]');
      field.addEventListener('input', () => {
        pin.checked = false;
      });
      pin.addEventListener('change', () => {
        if (pin.checked) field.value = name;
      });
    });
  } else if (action === 'remove') {
    return confirmRemoval([id], source);
  } else if (action === 'note') {
    modal('Private note', source + field('note', 'Only on this Mac', p.note) + submitButton(), (f) =>
      edit({ note: f.get('note') }),
    );
  } else {
    const keys = ['finding', 'caveat'];
    modal(
      'Correct extraction',
      source +
        '<p>These edits stay on this post through reanalysis.</p>' +
        field('finding', 'Reported finding', p.finding) +
        field('caveat', 'Limitation', p.caveat) +
        (keys.some((k) => p.manual?.includes(k))
          ? check('clear', 'Restore automatic values', false)
          : '') +
        submitButton(),
      (f) => {
        const changes = {};
        for (const k of keys) {
          if (f.has('clear')) changes[k] = null;
          else if ((p[k] || '') !== f.get(k).trim()) changes[k] = f.get(k).trim();
        }
        return edit(changes);
      },
    );
  }
}

const lanes = ['Intent', 'Intelligence', 'Verification', 'Speed', 'Local AI', 'Orchestration'];
const titleOf = (id) => data?.pitches?.find((p) => p.id === id)?.question;
function initialView(params) {
  const pitch = params.get('pitch');
  const tool = params.get('tool');
  const id = params.get('id');
  if (pitch) return { pitch };
  if (tool) return { saved: true, tool };
  return id ? { id } : {};
}
let view = history.state || initialView(params);
function scope() {
  return Object.fromEntries(
    ['pitch', 'tool', 'filter', 'hours', 'lastSeen', 'q', 'originalOnly', 'author']
      .filter((k) => view[k])
      .map((k) => [k, view[k]]),
  );
}
function scopeName(s) {
  if (s.pitch) return 'Pitch · ' + (titleOf(s.pitch) || 'Selected sources');
  return (
    [s.tool, s.filter && filters[s.filter], s.hours && windows[s.hours], s.q, s.author && '@' + s.author]
      .filter(Boolean)
      .join(' · ') || 'All saved posts'
  );
}
function navigate(next, push = true) {
  closeModal();
  clearSelection();
  $('#toast').hidden = true;
  view = next;
  replay?.showDashboard();
  if (push) {
    const search = new URLSearchParams({ demo: Number(demo) });
    if (view.pitch) search.set('pitch', view.pitch);
    if (view.id) search.set('id', view.id);
    if (view.tool) search.set('tool', view.tool);
    history.pushState(view, '', replay ? '#research' : 'index.html?' + search);
  }
  window.scrollTo(0, 0);
  dash.focus({ preventScroll: true });
  return refresh();
}
const askButton = (id) => (replay ? '' : button('ask', 'Ask Flint', id, 'secondary'));
const paperclip = `<svg viewBox="0 0 32 32" width="23" height="23" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 8h21v20H5zM10 4v7M21 4v7M11 18l3 3 6-7"/></svg>`;
function addButton(p) {
  return p.outline
    ? button('next', 'In next episode ↗', p.id, 'added')
    : button('add', '+ Add to next episode', p.id, 'secondary');
}
function overline(p) {
  const tools = unique(p.tools || []);
  const categories = unique([p.category, p.secondary]);
  return `<div class="overline"><strong>${e(categories.join(' · ') || 'Open question')}</strong>${tools.length ? '<span>' + e(tools.slice(0, 4).join(' + ')) + (tools.length > 4 ? ' +' + (tools.length - 4) : '') + '</span>' : ''}</div>`;
}
function episode(ep, full = false) {
  if (!ep) return '';
  const label = String(ep.id).replace(/^ep[- ]?/i, '');
  const content = `<b>EP${e(label)}</b> ${e(ep.title)}`;
  const link = /^https:\/\//.test(ep.url)
    ? `<a href="${e(ep.url)}" target="_blank" rel="noopener noreferrer">${content} ↗</a>`
    : content;
  return `<div class="episode">${link}${full && ep.passage ? '<p>' + e(ep.passage) + '</p>' : ''}</div>`;
}
function stack(p) {
  const more = p.authors - Math.min(4, p.contributors.length);
  return `<button type="button" class="people" data-action="people" data-value="${e(p.id)}" title="Contributors across all saved sources for this pitch">${contributors(p.contributors)}${more > 0 ? '<span class="extra">+' + more + '</span>' : ''}<span>${count(p.authors, 'contributor')} · ${count(p.count, 'post')}</span></button>`;
}
function talkingPoints(notes) {
  return `<ol class="prompts">${join(notes.points, (text) => `<li>${e(text)}</li>`)}</ol>`;
}
function prepChecklist(p) {
  return `<div class="rubric">${paperclip} Before recording</div>
    ${join(p.hostNotes.tasks, (task, i) => {
      const key = p.posts[0].id + '-' + i;
      return `<label class="prep"><input type="checkbox" data-prep="${e(key)}"${replay.isDone(key) ? ' checked' : ''}><span>${e(task)}</span></label>`;
    })}`;
}
function lead(p, full = false) {
  const context = p.episode
    ? '<div class="rubric">From the show</div>' + episode(p.episode, full)
    : p.experiment && !full
      ? '<div class="rubric">Before recording</div><p>' + e(p.experiment) + '</p>'
      : '';
  return `<section class="lead">
    <div>
      ${overline(p)}
      <h2>${e(p.question)}</h2>
      <p class="addition"><b>${p.outline?.changed ? 'What changed' : 'Why now'}</b> ${e(p.addition || 'No supporting evidence remains. Check the original sources before recording.')}</p>
      ${p.hostNotes && !full ? '<div class="rubric discussion">Talking points</div>' + talkingPoints(p.hostNotes) : ''}
      ${full ? '' : `<div class="actions">${button('brief', 'Read brief →', p.id, 'ask')}${addButton(p)}</div>`}
    </div>
    <aside>${p.hostNotes ? prepChecklist(p) : context}
      <div class="rubric">Saved evidence</div>${stack(p)}
      <small>All time${p.updated ? ' · Updated ' + e(date(p.updated)) : ''}</small>
    </aside>
  </section>`;
}
function ideas() {
  const available = data.pitches.filter((p) => !p.dismissed && p.updated);
  const inactive = data.pitches.filter((p) => p.dismissed && p.updated).length;
  const items = available.filter((p) => !view.lane || [p.category, p.secondary].includes(view.lane));
  const shortlist = items.filter((p) => p.readyForReview);
  const shown = view.expanded
    ? items
    : (items.length > 7 && shortlist.length > 1 ? shortlist : items).slice(0, 7);
  const links = `<div class="filters">${join(['', ...lanes], (lane) => `<button data-action="lane" data-value="${e(lane)}" aria-pressed="${(view.lane || '') === lane}">${lane || 'All'}</button>`)}</div>`;
  const coverage =
    data.analyzed > 0
      ? `<p class="coverage">${
          demo || replay?.synthetic
            ? 'Based on <strong>' + count(data.analyzed, 'sample post') + '</strong>'
            : 'Copilot has analyzed <strong>' + count(data.analyzed, 'saved X post') + '</strong>'
        }. Ideas evolve as you save more.</p>`
      : '';
  const heading = `<div class="heading"><div class="between"><h1>Episode ideas</h1>${available.length ? links : ''}</div>${coverage}</div>`;
  if (!data.total && !demo && !replay)
    return (
      heading +
      `<section class="lead welcome"><div><div class="overline"><strong>Podcast Research Copilot</strong></div><h2>Turn everyday browsing into podcast research.</h2><p class="addition">Hover over an X post for 1.5 seconds to save it. Flint looks for a question worth asking Brandon, then connects new reports to your existing ideas.</p><div class="actions">${button('settings', data.active ? 'Privacy & capture' : 'Set up capture', '', 'ask')}<a class="secondary" href="feed.html">Try the offline demo →</a></div></div><aside><div class="rubric">Your first save</div><p>Hover or press <kbd>⌥ X</kbd>. Move away to cancel.</p><p>Saved posts stay on your Mac. Live analysis uses your configured Flint server.</p></aside></section>`
    );
  const nothing = view.lane
    ? empty('No ' + view.lane + ' ideas yet', 'Show all ideas or save more posts.') +
      button('lane', 'Show all ideas', '')
    : empty(
        data.pending && data.enabled ? 'Looking for episode angles…' : 'No open pitches yet',
        'Posts without a clear episode angle are still in Saved posts.',
      ) + button('saved', 'Browse saved posts →');
  return (
    heading +
    (items.length ? lead(items[0]) : nothing) +
    (items.length > 1
      ? `<div class="between moreHeading"><h3>More ideas</h3><span class="muted">Strongest evidence first</span></div>` +
        join(
          shown.slice(1),
          (p, i) => `<article class="idea">
        <span class="ordinal">${String(i + 2).padStart(2, '0')}</span>
        <div>${overline(p)}<h3>${button('brief', p.question, p.id, 'headline')}</h3>
        <p>${e(p.addition)}</p>${episode(p.episode)}</div>
        <div class="tail">${stack(p)}${addButton(p)}</div></article>`,
        ) +
        (items.length > shown.length
          ? button('expand', 'Show all ' + items.length + ' ideas', '', 'secondary')
          : '')
      : '') +
    (inactive
      ? `<details data-key="dismissed"><summary>Dismissed ideas (${inactive})</summary>${join(
          data.pitches.filter((p) => p.dismissed && p.updated),
          (p) => `<p class="between">${e(p.question)}${button('restore', 'Restore', p.id)}</p>`,
        )}</details>`
      : '')
  );
}
function sourceLink(p) {
  if (replay?.synthetic) return 'Synthetic post';
  return demo
    ? button('post', 'Synthetic original ↗', p.id)
    : `<a target="_blank" rel="noopener noreferrer" href="https://x.com/${encodeURIComponent(p.handle)}/status/${encodeURIComponent(p.id)}">Original on X ↗</a>`;
}
const role = (p) =>
  ({
    creates: 'Opening report',
    strengthens: 'Adds evidence',
    challenges: 'Qualification',
    background: 'Background',
    irrelevant: 'No podcast angle',
  })[p.editorial?.action];
function entry(p, showMenu = true, selectable = false) {
  if (replay) selectable = false;
  const name = p.author || p.handle;
  const f = p.editorial;
  return `<article class="entry" data-id="${e(p.id)}">
    <div class="byline">${selectable ? `<input type="checkbox" class="pickPost" value="${e(p.id)}" aria-label="Select post by @${e(p.handle)}">` : ''}${avatar(p)}<b>${e(name)}</b><span class="muted">@${e(p.handle)} · ${e(date(p.published))}</span>
    ${showMenu && !replay ? `<button class="more" aria-label="Actions for ${e(name)}" data-action="menu" data-value="${e(p.id)}">•••</button>` : ''}</div>
    <p class="postText" dir="auto">${highlight(p.body)}</p>
    <div class="sourceMeta">${demo ? 'Synthetic original' : sourceLink(p)} · ${e(origin(p))}${p.status !== 'ready' ? ' · Analysis ' + e(p.status) : role(p) ? ' · ' + e(role(p)) : ''}</div>
    ${showMenu && p.note ? `<p class="annotation">My note · ${e(p.note)}</p>` : ''}
    ${showMenu && titleOf(p.pitchId) ? button('brief', titleOf(p.pitchId) + ' →', p.pitchId) : ''}
    ${
      showMenu && (p.tools?.length || p.finding || p.caveat || f?.addition)
        ? `<details data-key="analysis${e(p.id)}"><summary>Research notes</summary>
      <div class="actions">${join(p.tools || [], (t) => button('tool', t, p.entityMatches?.find((m) => m.direct === t)?.name || t, 'secondary'))}</div>
      ${join(p.entityMatches || [], matchNote)}
      ${join(
        [
          ['Report', p.finding],
          ['Limitation', p.caveat],
          ['Interpretation', f?.addition],
        ].filter(([, v]) => v),
        ([k, v]) => `<p><b>${k}</b> · ${e(v)}</p>`,
      )}
    </details>`
        : ''
    }
  </article>`;
}
function evidence(posts) {
  const corrections = new Map();
  for (const s of posts) {
    const key = s.handle.toLowerCase();
    if (
      s.kind === 'correction' &&
      (!corrections.has(key) || s.published > corrections.get(key).published)
    )
      corrections.set(key, s);
  }
  return (
    `<p class="muted">Saved posts · All time. Firsthand reports are self-described. Independent replication is unverified.</p>` +
    join(posts, (p) => {
      const f = p.editorial || {};
      const update = corrections.get(p.handle.toLowerCase());
      const later = update && update.published > p.published;
      return `<section class="report">
      <div class="byline">${avatar(p)}<strong>${e(p.author || p.handle)}</strong> <span>@${e(p.handle)} · ${e(date(p.published))}</span>${sourceLink(p)}</div>
      <small>${e([role(p), kindLabel(p)].filter(Boolean).join(' · '))}</small>
      ${later ? `<p>${button('post', 'See a later correction from this author →', update.id)}</p>` : ''}
      <blockquote>${e(f.evidence || p.body)}</blockquote>
      ${f.action === 'challenges' && f.challenge && p.origin === 'live' ? '<p>Earlier claim under review · ' + e(f.challenge) + '</p>' : p.caveat ? '<p>Limitation · ' + e(p.caveat) + '</p>' : ''}
      ${f.addition && !later ? '<p>Editorial read · ' + e(f.addition) + '</p>' : ''}
      ${demo ? '' : button('post', 'Inspect saved post', p.id)}
    </section>`;
    })
  );
}
function conversation(p, inOutline = false) {
  if (p.hostNotes)
    return `<div class="conversation">
      <h3>Talking points</h3>${talkingPoints(p.hostNotes)}
      <h3>Counterpoints & limits</h3><p>${e(p.hostNotes.limit)}</p>
      ${inOutline ? `<div class="test">${prepChecklist(p)}</div>` : ''}
    </div>`;
  const reports = p.posts || [];
  const byAuthor = new Map();
  for (const s of reports) {
    if (
      ['repeat', 'prediction'].includes(s.kind) ||
      s.editorial?.action === 'background' ||
      !s.editorial?.addition
    )
      continue;
    const k = s.handle.toLowerCase(),
      prev = byAuthor.get(k);
    if (
      !prev ||
      s.published > prev.published ||
      (s.kind === 'correction' && s.published === prev.published)
    )
      byAuthor.set(k, s);
  }
  const points = [...byAuthor.values()].filter((s) => s.editorial.addition !== p.addition).slice(0, 5);
  const caveats = new Map();
  for (const s of reports)
    for (const text of unique([
      s.editorial?.action === 'challenges' && s.origin === 'live'
        ? s.editorial?.evidence
        : s.editorial?.challenge,
      s.caveat === s.editorial?.challenge && s.origin === 'live' ? '' : s.caveat,
    ])) {
      if (!caveats.has(text)) caveats.set(text, s);
    }
  return `<div class="conversation">
    ${points.length ? `<h3>Talking points</h3><ol>${join(points, (s) => `<li>${e(s.editorial.addition)} ${button('post', '@' + s.handle, s.id)}</li>`)}</ol>` : ''}
    ${caveats.size ? `<h3>Counterpoints & limits</h3><ul>${join([...caveats], ([text, s]) => `<li>${e(text)} ${button('post', '@' + s.handle, s.id)}</li>`)}</ul>` : ''}
    ${p.experiment ? `<div class="test"><div class="rubric">${paperclip} Before recording</div><p>${e(p.experiment)}</p></div>` : ''}
    </div>`;
}
function brief(p) {
  const back = button('home', '← Dashboard', '', 'backHome');
  if (!p)
    return (
      back +
      empty(
        'This idea is no longer available',
        'It may have been merged, or its last source was removed.',
      )
    );
  const edits = p.dismissed
    ? button('restore', 'Restore', p.id)
    : button('edit', 'Edit idea', p.id) +
      (replay ? '' : button('merge', 'Merge', p.id)) +
      button('dismiss', 'Dismiss', p.id);
  return `${back}<div class="between heading"><h1>Recording brief</h1><div class="actions">${askButton(p.id)}${!p.dismissed ? addButton(p) : ''}</div></div>
    ${lead(p, true)}
    <div class="actions edits">${edits}</div>
    <div class="columns">${conversation(p)}<div><h3>Source notes</h3>${evidence(p.posts)}</div></div>`;
}
function outline(pitches) {
  const heading = `<div class="between heading"><h1>Next episode</h1><span class="muted">Recording outline · ${count(pitches.length, 'segment')}</span></div>`;
  return (
    heading +
    (pitches.length
      ? join(
          pitches,
          (p, i) => `<section class="segment" id="segment-${e(p.id)}">
    <div class="between"><div class="rubric">Segment ${String(i + 1).padStart(2, '0')} · Ask Brandon</div>
    <div class="actions">${i ? button('up', '↑ Move up', p.id) : ''}${i < pitches.length - 1 ? button('down', '↓ Move down', p.id) : ''}${button('removeSegment', 'Remove', p.id)}</div></div>
    ${p.outline.changed ? `<p class="notice">Evidence changed since your last review. ${button('ack', 'Mark reviewed', p.id)}</p>` : ''}
    <h2>${e(p.outline.question || (p.updated ? p.question : 'Opening question needed'))}</h2>
    <p><b>${p.outline.changed ? 'What changed' : 'Why now'}</b> ${e(p.addition || 'No supporting evidence remains. Your edits are still here.')}</p>
    ${p.outline.text ? `<p class="annotation">${e(p.outline.text)}</p>` : ''}
    <div class="actions">${button('segment', 'Edit question', p.id, 'secondary')}${button('notes', p.outline.text ? 'Edit notes' : 'Add notes', p.id, 'secondary')}${p.count ? askButton(p.id) : ''}</div>
    <div class="columns">${conversation(p, true)}<div>${p.episode ? '<h3>Earlier coverage</h3>' + episode(p.episode, true) : ''}
      <details data-key="sources${e(p.id)}"><summary>Sources · ${count(p.count)}</summary>${evidence(p.posts)}</details>
      ${p.updated ? button('brief', 'Read brief →', p.id) : ''}</div></div>
    </section>`,
        )
      : empty(
          'No segments selected',
          'Add an idea to prepare your conversation with Brandon. Your saved sources stay linked.',
        ) + button('home', 'Explore episode ideas →', '', 'ask'))
  );
}
function saved(result) {
  const h = `<div class="between heading"><h1>Saved posts</h1><div class="actions">${replay ? '' : button('history', 'Saved answers', 0)}${askButton(result?.pitchId || '')}</div></div>`;
  if (view.id)
    return (
      h +
      button('saved', '← All saved posts') +
      (result
        ? entry(result)
        : empty('This post is unavailable', 'It may have been removed or may still be saving.'))
    );
  const search = `<form id="searchArchive" role="search">
    <input id="query" name="q" type="search" placeholder="${replay ? 'Search posts or tools' : 'Search reports, tools or notes'}" aria-label="Search saved posts" value="${e(view.q)}">
    <input type="text" name="author" aria-label="Author handle" placeholder="@author" value="${e(view.author)}">
    <select name="hours" aria-label="Published within">${options(windows, view.hours || 0)}</select>
    <select name="filter" aria-label="Post type" ${replay ? 'hidden' : ''}>${options(filters, view.filter || '')}</select>
    <button class="ask">Search</button>
    <div class="between"><div class="actions"><label><input name="originalOnly" type="checkbox" ${view.originalOnly ? 'checked' : ''}>Exact original text</label>${view.tool ? button('saved', '× ' + view.tool) : ''}</div>${Object.keys(scope()).length ? button('saved', 'Clear filters') : ''}</div>
  </form>`;
  if (!result.total)
    return h + search + empty('No matching posts', 'Try a broader search or save a post on X.');
  return (
    h +
    search +
    (replay ? '' : selectionBar()) +
    join(result.posts, (p) => entry(p, true, true)) +
    `<div class="actions pagination">${view.offset ? button('page', '← Previous', view.offset - pageSize) : ''}
      ${(view.offset || 0) + 1}–${(view.offset || 0) + result.posts.length} of ${n(result.total)}
      ${(view.offset || 0) + pageSize < result.total ? button('page', 'Next →', (view.offset || 0) + pageSize) : ''}</div>`
  );
}
function settings() {
  modal(
    'Privacy & capture',
    `<p>Save public X posts on this Mac with a 1.5-second hover or Option + X. Move away, scroll or press Escape to cancel. A completed save keeps the visible text, author, timestamps and a local profile picture until removed. Photos never go to Flint.</p>
    ${check('active', 'Enable intentional capture', data.active)}
    <p class="muted">Use one capture extension at a time. Pause the old archive before enabling this one. Protected posts and unsupported layouts are skipped. Pause around sensitive material.</p>
    ${canLive() || data.enabled ? check('enabled', 'Analyze with Flint 1.1', data.enabled) : '<p>Configure llama.cpp or a custom launcher to use Flint. You can still search original text.</p>'}
    <p class="muted">After 300 ms of hovering, text may go to your configured server if Flint is warm and idle. Unfinished hovers leave no saved record. Copilot releases its session after one idle hour. A server you start keeps running until you stop it. Ask Flint sends your question and relevant evidence. Private notes stay here.</p>
    <p class="muted">Pending saves may finish after a pause. Saved answers may contain details from deleted sources. Remove these answers separately.</p>
    ${submitButton('Save settings')}`,
    async (f) => {
      if (!f.has('active')) await call('setActive', { active: false, automatic: false });
      await call('settings', { enabled: f.has('enabled') });
      if (f.has('active')) await call('setActive', { active: true, automatic: false });
      closeModal();
      await refresh();
      toast('Privacy settings saved');
    },
  );
}
function editPitch(op, p) {
  const { id, rev } = p;
  const commit = (args = {}, message = 'Saved') => save('pitchEdit', { id, rev, op, ...args }, message);
  switch (op) {
    case 'add':
      return commit({}, 'Added to next episode');
    case 'removeSegment':
      return modal(
        'Remove segment?',
        `<p>${e(p.outline.question || p.question)}</p><p>The idea and sources stay saved. The segment and your recording notes will leave this outline.</p>${submitButton('Remove segment', true)}`,
        () => save('pitchEdit', { id, rev, op: 'remove' }, 'Removed from outline'),
      );
    case 'up':
    case 'down':
      return commit({}, 'Segment moved');
    case 'ack':
      return commit({}, 'Evidence reviewed');
    case 'dismiss':
      return modal(
        'Dismiss this idea?',
        `<p>${e(p.question)}</p><p>Keep its sources and restore the idea later from Episode ideas.</p>${submitButton('Dismiss')}`,
        () => commit({}, 'Idea dismissed').then(() => navigate({})),
      );
    case 'restore':
      return commit({}, 'Idea restored');
    case 'edit':
    case 'segment': {
      const segment = op === 'segment';
      return modal(
        segment ? 'Edit opening question' : 'Edit idea',
        field(
          'question',
          'Question for Brandon',
          segment ? p.outline.question || p.question : p.question,
        ) +
          (segment
            ? '<p>Only this segment changes.</p>'
            : '<label class="field">Editorial category<select name="category">' +
              options(choices(lanes), p.category) +
              '</select></label>') +
          submitButton(),
        (f) => {
          const question = f.get('question').trim();
          if (!question) throw Error('Enter a question.');
          return commit(segment ? { question } : { question, category: f.get('category') });
        },
      );
    }
    case 'notes':
      return modal(
        'Recording notes',
        field('text', 'Your notes for this segment', p.outline.text) + submitButton(),
        (f) => commit({ text: f.get('text') }),
      );
    case 'merge': {
      const targets = data.pitches.filter((item) => item.id !== id && !item.dismissed && item.updated);
      if (!targets.length) return toast('You need a second active idea to merge.');
      return modal(
        'Merge into another idea',
        `<p>Move the evidence for “${e(p.question)}” into the selected idea. This combines the two pitches.</p>
      <label class="field">Keep this idea<select name="target" required><option value="">Choose an idea</option>${join(targets, (t) => `<option value="${e(t.id)}">${e(t.question)}</option>`)}</select></label>${submitButton('Merge ideas')}`,
        async (f) => {
          const target = f.get('target');
          await commit({ target }, 'Ideas merged');
          await navigate({ pitch: target });
        },
      );
    }
  }
}
function chromeForArchive() {
  const active = view.next ? 'next' : view.saved || view.id ? 'saved' : 'home';
  for (const item of document.querySelectorAll('nav button')) {
    if (item.dataset.action === active) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  }
  const size = data.pitches.filter((p) => p.outline).length;
  $('#outlineCount').textContent = size ? ' ' + size : '';
  if (replay) {
    $('#mode').textContent =
      replay.synthetic
        ? 'Synthetic posts · Recorded Flint analysis · Sample host notes'
        : 'Podcast Research Copilot · Recorded Flint analysis';
    $('#controls').innerHTML = button('feed', '← Back to feed');
    $('#status').textContent = 'Offline replay · Changes last until you reload this page';
    return;
  }
  $('#mode').textContent =
    'Podcast Research Copilot · ' +
    (demo
      ? data.mode === 'live'
        ? 'Synthetic demo · Live Flint'
        : 'Offline demo · Authored examples'
      : data.active
        ? 'Capture on · 1.5s hover or ⌥ X'
        : 'Capture paused');
  $('#controls').innerHTML = demo
    ? '<a href="feed.html" target="_blank" rel="noopener">Demo feed ↗</a>' +
      '<a href="index.html?demo=0">Personal workspace</a>'
    : button('settings', 'Privacy & capture') + '<a href="feed.html">Try demo</a>';
  const engine =
    demo && data.mode !== 'live'
      ? 'Offline demo · No live inference'
      : data.enabled
        ? 'Flint 1.1 · Analysis on'
        : 'Analysis off';
  $('#status').textContent = [
    engine,
    data.pending && n(data.pending) + (data.enabled ? ' pending' : ' awaiting inference'),
    data.failed && n(data.failed) + ' failed',
    !demo && data.queue && n(data.queue) + ' waiting to save',
    !demo && data.held && n(data.held) + ' held for review',
  ]
    .filter(Boolean)
    .join(' · ');
  $('#recovery').innerHTML = data.failed || data.held ? button('retry', 'Retry failed items') : '';
}
async function refresh(quiet = false) {
  if (quiet && (refreshing || document.hidden || dialog.open || dash.querySelector('form:focus-within')))
    return;
  refreshing = true;
  const mine = ++version;
  try {
    const next = await call('overview');
    if (mine !== version) return;
    if (quiet && JSON.stringify(data) === JSON.stringify(next)) return;
    let result;
    if (view.pitch) result = await call('pitch', { id: view.pitch });
    else if (view.next) {
      const inOutline = next.pitches
        .filter((p) => p.outline)
        .sort((a, b) => a.outline.position - b.outline.position);
      result = (await Promise.all(inOutline.map((p) => call('pitch', { id: p.id })))).filter(
        (p) => p?.outline,
      );
    } else if (view.id) result = await call('get', { id: view.id });
    else if (view.saved)
      result = await call('search', { ...scope(), offset: view.offset || 0, limit: pageSize });
    if (mine !== version || (quiet && (dialog.open || dash.querySelector('form:focus-within')))) return;
    if (view.saved && !result.posts.length && view.offset) {
      view = { ...view, offset: Math.max(0, Math.floor((result.total - 1) / pageSize) * pageSize) };
      history.replaceState(view, '');
      return refresh();
    }
    const opened = new Set([...dash.querySelectorAll('details[open]')].map((d) => d.dataset.key));
    const focus = document.activeElement;
    data = next;
    chromeForArchive();
    dash.innerHTML = view.pitch
      ? brief(result)
      : view.next
        ? outline(result)
        : view.id || view.saved
          ? saved(result)
          : ideas();
    syncSelection();
    for (const d of dash.querySelectorAll('details')) d.open = opened.has(d.dataset.key);
    if (quiet && focus?.dataset?.action) {
      const target = [...dash.querySelectorAll('button')].find(
        (b) => b.dataset.action === focus.dataset.action && b.dataset.value === focus.dataset.value,
      );
      target?.focus({ preventScroll: true });
    }
  } catch (err) {
    if (mine !== version) return;
    data = null;
    $('#mode').textContent = demo ? 'Synthetic demo' : 'Personal workspace';
    $('#controls').innerHTML = demo ? '' : button('pauseOffline', 'Pause capture');
    $('#status').textContent = 'Local archive offline';
    $('#recovery').replaceChildren();
    dash.innerHTML =
      empty('Cannot load your research', 'Check the local Chrome bridge and retry. ' + err.message) +
      button('refresh', 'Try again', '', 'secondary');
  } finally {
    if (mine === version) refreshing = false;
  }
}
async function act(action, value, kind) {
  switch (action) {
    case 'close':
      return closeModal();
    case 'clearSelection':
      clearSelection();
      syncSelection();
      return;
    case 'deleteSelection':
      if (selected.size) return confirmRemoval([...selected]);
      return;
    case 'saveAnswer':
      return saveAnswer();
    case 'history':
      return historyView('', Number(value));
    case 'reloadHistory':
      return checkHistory?.();
    case 'readAnswer':
      return historyView(value, Number(kind));
    case 'removeAnswer': {
      if (!confirm('Remove this saved answer from this Mac? Archived posts will stay.')) return;
      const at = modalVersion;
      await call('removeAnswer', { token: value });
      if (at === modalVersion) historyView();
      return;
    }
    case 'citation': {
      const source = dialog.querySelector('#answer [data-ref="' + Number(value) + '"]');
      if (!source) return;
      source.open = true;
      source.querySelector('summary').focus({ preventScroll: true });
      source.scrollIntoView({ block: 'nearest' });
      return;
    }
    case 'refresh':
      return refresh();
    case 'feed':
      if (replay) {
        history.pushState({ feed: true }, '', '#feed');
        replay.showFeed();
      }
      return;
    case 'home':
      return navigate({});
    case 'next':
      await navigate({ next: true });
      if (value) document.getElementById('segment-' + value)?.scrollIntoView();
      return;
    case 'saved':
      return navigate({ saved: true });
    case 'lane':
      return navigate({ lane: value });
    case 'expand':
      return navigate({ ...view, expanded: true });
    case 'brief':
      return navigate({ pitch: value });
    case 'post':
      return navigate({ id: value });
    case 'tool':
      return navigate({ saved: true, tool: value });
    case 'page':
      return navigate({ ...view, offset: Number(value) });
    case 'settings':
      return settings();
    case 'retry':
      await call('retry');
      toast('Retry requested');
      return refresh();
    case 'pauseOffline':
      if (!demo) {
        await call('setActive', { active: false });
        toast('Capture paused. Queued posts may still save.');
        $('#mode').textContent = 'Personal workspace · Capture paused';
      }
      return;
    case 'stop':
      if (investigation)
        explain(investigation, 'Stopped at your request. You can edit the question and try again.');
      return;
    case 'menu':
    case 'reanalyze':
    case 'note':
    case 'toolEdit':
    case 'correction':
    case 'remove':
      return menu(value, action);
    case 'ask':
      return ask(value);
    case 'people': {
      const at = version;
      const pitch = await call('pitch', { id: value });
      if (version === at && pitch) modal('Pitch contributors', evidence(pitch.posts), null, true);
      return;
    }
    default: {
      const p = data?.pitches.find((item) => item.id === value);
      if (p) return editPitch(action, p);
    }
  }
}
document.addEventListener('click', async (ev) => {
  const b = ev.target.closest('[data-action]');
  if (!b) return;
  try {
    await act(b.dataset.action, b.dataset.value, b.dataset.kind);
  } catch (err) {
    error(err);
  }
});
dash.addEventListener('submit', (ev) => {
  ev.preventDefault();
  const f = new FormData(ev.target);
  const q = f.get('q').trim();
  navigate({
    ...view,
    filter: f.get('filter'),
    author: f.get('author').trim().replace(/^@/, ''),
    q,
    originalOnly: !!q && f.has('originalOnly'),
    hours: Number(f.get('hours')),
    offset: 0,
  });
});
dialog.oncancel = (ev) => {
  ev.preventDefault();
  closeModal();
};
dialog.addEventListener('close', () => {
  if (!dialog.open && dialog.childElementCount) closeModal();
});
document.addEventListener('keydown', async (ev) => {
  if (!dialog.open && ev.key === '/' && !ev.target.matches('input,textarea,select')) {
    ev.preventDefault();
    if (!$('#query')) await navigate({ saved: true });
    $('#query')?.select();
  }
});
window.onpopstate = (ev) =>
  replay && ev.state?.feed ? replay.showFeed() : navigate(ev.state || {}, false);
window.addEventListener('pagehide', closeModal);
document.addEventListener('visibilitychange', () => {
  if (checkHistory) {
    $('#history').hidden = document.hidden;
    if (!document.hidden) checkHistory();
  }
  const job = investigation;
  if (!job) return;
  if (job.shown) {
    if (document.hidden) $('#answer').hidden = true;
    else job.verify();
  } else if (remaining(job.deadline) <= 0) explain(job, timeoutMessage);
});
history.replaceState(replay ? { feed: true } : view, '');
refresh();
if (!replay) setInterval(() => refresh(true), 3000);
