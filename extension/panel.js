// Generated artwork only uses fixed local SVG palettes. Live portraits are local thumbnails only.
const demoArt = (() => {
  const people = [
    ['Maya Ito', '#f8c492', '#2c2230', '#fcbd94', '#247376'],
    ['Leo Park', '#96bce2', '#20242e', '#ffcc9f', '#3d4987'],
    ['Rina Bell', '#cec4fd', '#8c462a', '#ffdabd', '#d54e54'],
    ['Omar Shah', '#a0d4c2', '#2a2534', '#b9714a', '#253e4b'],
    ['Nina Cole', '#f5d490', '#542f31', '#a76344', '#5a476d'],
    ['Theo Reed', '#b5c3de', '#674534', '#ffcba5', '#587d5c'],
    ['Inez Mora', '#e3b6d3', '#44303c', '#efac79', '#ae343d'],
    ['Kit Ng', '#a9d8e6', '#262437', '#ffd7ae', '#29294e'],
  ];
  function face(i, n = 34) {
    const [, background, hair, skin, shirt] = people[i];
    return `<svg aria-hidden="true" class="avatar" width="${n}" height="${n}" viewBox="0 0 48 48"><path fill="${background}" d="M0 0h48v48H0Z"/><path fill="${hair}" d="${i % 2 ? 'M9 21Q6 6 22 5T39 25L28 34 14 29Z' : 'M7 39 9 17C12-2 39 0 39 20L42 39Z'}"/><path fill="${shirt}" d="M2 50q4-16 21-16t22 16Z"/><path fill="${skin}" d="M19 30v7q6 5 11-1v-8M12 21q0-12 12-12t12 12q-1 14-11 14T12 21"/><path fill="${hair}" d="${i % 3 === 0 ? 'M10 23Q7 6 24 6t14 17L31 12 27 19l-1-5-14 6Z' : i % 3 === 1 ? 'M10 22Q4 6 21 5q16-2 18 16L29 13Q23 19 10 18Z' : 'M10 24Q7 5 24 6q14 0 14 17L23 12 13 24Z'}"/><path stroke="#302634" stroke-linecap="round" stroke-width="2.3" d="M20 22v1m10-1v1"/><path d="M23 29q3 2 5-1" fill="none" stroke="#573032" stroke-linecap="round"/>${i % 3 === 1 ? '<path d="M14 20h9v6h-8Zm13 0h9v6h-8Zm-4 2h4" fill="none" stroke="#242532" stroke-width="1.5"/>' : ''}</svg>`;
  }
  return {
    portrait(post, size) {
      const match = people.findIndex(([name]) => name === post.author);
      const index = [...post.handle].reduce((a, c) => a + c.charCodeAt(0), 0) % people.length;
      return face(match < 0 ? index : match, size);
    },
  };
})();

// The live extension, demo feed and standalone replay use the same gesture.
const HOVER_MS = 1500;
function hoverCue(handle, task) {
  const cue = document.createElement('div');
  cue.style.cssText = 'all:initial;position:fixed;pointer-events:none;z-index:2147483646';
  const root = cue.attachShadow({
    mode:
      location.protocol === 'chrome-extension:' || location.protocol === 'about:' ? 'open' : 'closed',
  });
  root.innerHTML = `<style>div{display:flex;align-items:center;gap:7px;background:#28213f;color:white;
      border:1px solid #ffffff44;box-shadow:0 2px 9px #11193633;border-radius:20px;
      padding:6px 11px;font:550 12px/16px system-ui}
      i{width:15px;height:15px;border-radius:50%;background:conic-gradient(#c0afff var(--done),#ffffff36 0);
      mask:radial-gradient(transparent 42%,black 46%)}</style><div><i></i></div>`;
  root.querySelector('div').append('Save & open · @' + handle + ' · Esc to cancel');
  document.body.append(cue);
  const start = performance.now();
  function paint() {
    if (!cue.isConnected) return;
    cue.style.left = Math.max(4, Math.min(innerWidth - cue.offsetWidth - 6, task.x + 16)) + 'px';
    cue.style.top = (task.y + 55 > innerHeight ? task.y - 40 : task.y + 18) + 'px';
    root
      .querySelector('i')
      .style.setProperty('--done', Math.min(100, (100 * (performance.now() - start)) / HOVER_MS) + '%');
    requestAnimationFrame(paint);
  }
  paint();
  return cue;
}
const contextPanel = (() => {
  const host = document.createElement('div');
  host.style.cssText =
    'all:initial;position:fixed;z-index:2147483647;width:min(388px,calc(100vw - 20px));';
  const shadow = host.attachShadow({
    mode:
      location.protocol === 'chrome-extension:' || location.protocol === 'about:' ? 'open' : 'closed',
  });
  const el = (name, cls = '', text = '') => {
    const node = document.createElement(name);
    node.className = cls;
    node.textContent = text;
    return node;
  };
  const button = (cls, label, run) => {
    const b = el('button', cls, label);
    b.addEventListener('click', (e) => {
      if (e.isTrusted) run();
    });
    return b;
  };
  shadow.append(
    el(
      'style',
      '',
      `
    *{box-sizing:border-box}
    .panel{--paper:#f7f3e9;--cream:#f2ede1;--ink:#21201c;--soft:#4c4a42;--muted:#666253;--navy:#1c3a5e;--blue:#2e5fcc;--green:#4e5f42;--rule:#ddd5c2;--serif:Georgia,"Iowan Old Style",serif;
      display:flex;flex-direction:column;max-height:min(630px,calc(100dvh - 24px));overflow:hidden;
      background:var(--paper);color:var(--ink);color-scheme:light;border:1px solid #d5cbb4;border-radius:14px;
      box-shadow:0 12px 40px -8px #241e1240,0 2px 6px #241e1212;
      font:14px/1.5 Inter,-apple-system,BlinkMacSystemFont,Arial,sans-serif;overflow-wrap:anywhere;letter-spacing:normal}
    h2,h3,p{margin:0}
    h2,h3{font:normal 27px/1.15 var(--serif);letter-spacing:-.6px;text-wrap:pretty}
    h2.long{font-size:23px}
    h3{font-size:22px}
    button,a{border:0;background:none;color:var(--blue);cursor:pointer;text-align:left;font:inherit;padding:0;text-decoration:none}
    button:hover,a:hover{text-decoration:underline;text-underline-offset:3px}
    button:disabled{opacity:.6;cursor:default}
    :focus-visible{outline:2px solid var(--blue);outline-offset:2px}
    .cap,.foot,.who,.tools,.people,.faces,.status,.scope-title{display:flex;align-items:center;gap:8px}
    .cap{position:relative;padding:11px 12px 5px 19px;flex-shrink:0;gap:5px}
    .brand{flex:none;position:relative;font:600 19px/1.2 var(--serif);letter-spacing:-.6px}
    .brand svg{position:absolute;left:0;bottom:-4px;width:100%;height:6px;color:var(--blue)}
    .category{flex:none;font-size:12px;color:var(--green);font-weight:600}
    .category:not(:empty):before{content:'/';color:#928d7c;margin:0 7px 0 4px;font-weight:400}
    .status{font-size:11.5px;margin-right:4px;color:var(--muted);margin-left:auto;min-width:0}
    .by{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:var(--muted);display:block;max-width:100%}
    .close,.remove,.info,.addTool{display:grid;place-items:center;flex:none;width:27px;height:27px;color:var(--muted);border-radius:50%}
    .close:hover,.info:hover,.info[aria-expanded=true],.addTool:hover{background:#e8e1cf;color:var(--navy);text-decoration:none}
    .track{background:#ede6d7;height:3px;overflow:hidden;position:absolute;inset:0 0 auto}
    .track[hidden]{display:none}
    .track:after{content:'';position:absolute;left:-42%;width:42%;height:100%;border-radius:3px;background:linear-gradient(90deg,transparent,#7298ee,var(--blue));animation:sweep 1.05s ease-in-out -.42s infinite}
    @keyframes sweep{to{left:100%}}@media(prefers-reduced-motion:reduce){.track:after{animation:none;left:20%;width:60%}}
    .inner{overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;padding:0 19px}
    .inner:focus-visible{outline-offset:-3px}
    .tools{padding:7px 4px 4px;gap:7px;font-size:12px;color:var(--soft);overflow-x:auto;scrollbar-width:thin}
    .tools button{flex:none}
    .tools .choice{padding:4px 8px;color:var(--navy);border-radius:5px;font-weight:550;white-space:normal;max-width:17em}
    .tools .choice[aria-pressed=true]{background:var(--navy);color:var(--paper)}
    .tools .choice:hover{background:#e1e6ec;color:var(--navy);text-decoration:none}
    .tools .addTool{position:sticky;right:0;background:var(--paper);box-shadow:0 0 0 3px var(--paper);border:1px solid #c5bca6;width:24px;height:24px;color:var(--navy)}
    .tools .sm{font-size:11px}
    .tools .addTool:hover{background:#e8e1cf}
    .story{padding:12px 0 16px}
    .story p{font-size:14px;color:var(--soft);margin-top:9px;line-height:1.47;text-wrap:pretty}
    .story button.addition{font-size:14px;color:var(--soft);margin-top:9px;text-wrap:pretty;display:block}
    .story button.addition:hover{color:var(--navy)}
    .story .episode{display:flex;gap:7px;line-height:1.35;align-items:baseline;color:var(--blue);margin-top:12px;font-size:12px}
    .episode b{white-space:nowrap}
    .episode span{display:-webkit-box;overflow:hidden;-webkit-line-clamp:2;-webkit-box-orient:vertical;text-wrap:pretty}
    .episode:after{content:'↗';margin-left:auto}
    .people{padding:9px 0;border-top:1px solid var(--rule);justify-content:space-between}
    .scope-title{gap:4px;color:var(--ink);font-size:13px;font-weight:600}
    .more{color:inherit;min-height:22px}.more:after{content:'⌄';display:inline-block;margin-left:5px;color:var(--muted)}
    .more[aria-expanded=true]:after{transform:rotate(180deg)}
    .scope{color:var(--muted);font-size:11.5px}
    .faces{gap:0;flex-shrink:0;padding-left:4px}
    .face,.avatar,.overflow{border-radius:50%;display:grid;place-items:center;font-size:11px;font-weight:600}
    .face,.overflow{margin-left:-5px;border:2px solid var(--paper);position:relative}
    .avatar,.overflow{height:28px;width:28px;background:#dfe6f3;color:var(--navy);object-fit:cover}
    .face:nth-child(3n+2) .avatar{background:#e1e6d8;color:#364f32}
    .face:nth-child(3n) .avatar{background:#f5ddbd;color:#763805}
    .face:hover,.face:focus-visible,.overflow:hover{outline:2px solid var(--blue);outline-offset:0;text-decoration:none;z-index:1}
    .overflow{background:#e8e1cf;color:var(--soft);border-radius:20px;min-width:32px;width:auto;height:32px;padding:0 5px}
    .details{padding:0 0 12px}
    .who{width:100%;align-items:flex-start;color:var(--ink);padding:8px 0;font-size:13px}
    .who+.who{border-top:1px solid var(--rule)}
    .who span{flex:1}
    .who b{font-weight:600}
    .hint,.sm,.note,summary{font-size:12px;color:var(--muted)}
    .hint{margin-top:6px}
    summary{cursor:pointer;color:var(--blue)}
    .note{padding:12px 0 18px;font-size:13px}
    .foot{flex-wrap:wrap;padding:9px 15px 9px 19px;background:var(--cream);border-top:1px solid var(--rule);flex-shrink:0;font-size:13px;font-weight:580;gap:4px}
    .foot:empty{display:none}
    .foot .saved{font-weight:500;color:var(--muted);font-size:12px}
    .foot button:last-child{margin-left:auto}
    .remove:hover,.remove:focus-visible{color:#8e2719;background:#f3ddcf}
    .archive,.saveTool,.confirm{background:var(--navy);color:white;font-weight:600;border-radius:7px;padding:8px 12px}
    .archive:hover,.saveTool:hover,.confirm:hover{background:var(--blue);text-decoration:none}
    .confirm{background:#a82b19}.confirm:hover{background:#812010}
    .original,.removeCopy{padding:10px 0 16px}
    .original p,.removeCopy p{margin:9px 0;white-space:pre-wrap}
    .snippet{background:var(--cream);padding:10px;border-radius:6px}
    .warn{color:#8e2719}
    .toolEdit label{display:block;color:var(--soft);font-size:12px;margin-top:12px}
    .toolEdit input{display:block;width:100%;margin-top:4px;padding:8px 10px;font:14px/1.4 system-ui;color:var(--ink);border:1px solid #c5bca6;background:#fff;border-radius:8px}
    @media(max-width:400px),(max-height:600px){
      h2{font-size:23px}h2.long{font-size:21px}.by{overflow:visible;text-overflow:clip;white-space:normal;line-height:1.2;font-size:10px}.inner{padding-inline:14px}.foot,.cap{padding-left:14px}
      .story p,.story button.addition{font-size:13px}.people{padding:6px 0}.story{padding:8px 0 12px}
    }
  `,
    ),
  );
  function iconButton(cls, label, path, run) {
    const b = button(cls, '', run);
    b.title = label;
    b.setAttribute('aria-label', label);
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    for (const [k, v] of Object.entries({
      width: 17,
      height: 17,
      viewBox: '0 0 24 24',
      fill: 'none',
      stroke: 'currentColor',
      'stroke-width': 1.8,
      'stroke-linecap': 'round',
      'stroke-linejoin': 'round',
      'aria-hidden': true,
    }))
      svg.setAttribute(k, v);
    const outline = document.createElementNS(svg.namespaceURI, 'path');
    outline.setAttribute('d', path);
    svg.append(outline);
    b.append(svg);
    return b;
  }
  let current;
  const panel = el('section', 'panel');
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-label', 'Post context');
  const cap = el('div', 'cap'),
    status = el('div', 'status'),
    track = el('div', 'track');
  status.setAttribute('role', 'status');
  const brand = el('span', 'brand', 'Podcast'),
    category = el('span', 'category');
  // Local annotation stroke, matching the hand-marked navigation on the show site.
  const pen = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  pen.setAttribute('viewBox', '0 0 70 6');
  pen.setAttribute('aria-hidden', 'true');
  const line = document.createElementNS(pen.namespaceURI, 'path');
  line.setAttribute('d', 'M2 4Q17 1 36 2T68 3M5 5Q28 3 48 4');
  line.setAttribute('fill', 'none');
  line.setAttribute('stroke', 'currentColor');
  pen.append(line);
  brand.append(pen);
  const dismiss = iconButton('close', 'Close post context', 'M6 6l12 12M18 6L6 18', close);
  dismiss.setAttribute('aria-label', 'Close post context');
  const inner = el('div', 'inner'),
    foot = el('footer', 'foot');
  inner.tabIndex = -1;
  cap.append(brand, category, status, track, dismiss);
  panel.append(cap, inner, foot);
  shadow.append(panel);
  const age = (p) => {
    const mins = Math.floor(((globalThis.copilotReplay?.clock ?? Date.now() / 1000) - p.published) / 60);
    return mins < 1
      ? 'now'
      : mins < 60
        ? mins + 'm'
        : mins < 1440
          ? Math.floor(mins / 60) + 'h'
          : Math.floor(mins / 1440) + 'd';
  };
  const origin = (p) =>
    ({
      recorded: 'Recorded Flint',
      authored: 'Authored example',
      live: 'Flint 1.1',
      source: 'Source only',
    })[p.origin] || 'Source only';
  function position() {
    if (!current) return;
    if (!current.article.isConnected || !host.isConnected) return close();
    const r = current.article.getBoundingClientRect();
    if (r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth) return close();
    const maxX = innerWidth - host.offsetWidth - 10;
    const x =
      r.right + 12 <= maxX
        ? r.right + 12
        : r.left >= host.offsetWidth + 22
          ? r.left - host.offsetWidth - 12
          : maxX;
    host.style.left = Math.max(10, x) + 'px';
    const narrow = innerWidth <= 510 || (current.demo && innerWidth <= 964);
    panel.style.maxHeight = narrow ? 'min(610px,max(55dvh,calc(100dvh - 222px)))' : '';
    const top = narrow
      ? innerHeight - host.offsetHeight - 12
      : Math.min(r.top, innerHeight - host.offsetHeight - 12);
    host.style.top = Math.max(10, top) + 'px';
  }
  function close() {
    if (!current) return;
    clearTimeout(current.timer);
    clearTimeout(current.pendingTimer);
    clearTimeout(current.slowTimer);
    clearTimeout(current.noticeTimer);
    const previous = current;
    current = null;
    previous.onClose?.();
    if (document.activeElement === host) previous.returnFocus?.focus({ preventScroll: true });
    host.remove();
    inner.replaceChildren();
    foot.replaceChildren();
  }
  function shortcut(inspect, targetFor, unavailable) {
    document.addEventListener(
      'keydown',
      (e) => {
        if (!e.isTrusted || e.repeat || e.isComposing || e.defaultPrevented) return;
        if (current?.review?.cancelTool && e.target === host) {
          if (e.key === 'Escape') {
            e.preventDefault();
            e.stopPropagation();
            current.review.cancelTool();
          }
          return;
        }
        if (
          e.target.closest?.(
            'input,textarea,select,[contenteditable]:not([contenteditable=false]),[role=textbox]',
          )
        )
          return;
        if (e.key === 'Escape' && current) {
          e.preventDefault();
          e.stopPropagation();
          close();
          return;
        }
        if (current && e.target === host && (e.key === 'PageUp' || e.key === 'PageDown')) {
          e.preventDefault();
          e.stopPropagation();
          inner.scrollBy({ top: (e.key === 'PageUp' ? -1 : 1) * inner.clientHeight * 0.8 });
          return;
        }
        if (e.code !== 'KeyX' || !e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
        const hovered = document.querySelector('article:hover') || e.target.closest?.('article');
        const article = targetFor ? targetFor(hovered) : hovered;
        if (current && (!article || article === current.article)) {
          e.preventDefault();
          e.stopPropagation();
          close();
          return;
        }
        if ((article && inspect(article)) || unavailable?.(article)) {
          e.preventDefault();
          e.stopPropagation();
        }
      },
      true,
    );
  }
  function sourceURL(p) {
    return 'https://x.com/' + encodeURIComponent(p.handle) + '/status/' + encodeURIComponent(p.id);
  }
  function addTool(s) {
    if (current !== s || s.review || !s.data?.toolRevision) return;
    const { toolRevision } = s.data;
    const active = () => current === s && s.review === review;
    const finish = () => {
      if (!active() || review.busy) return;
      s.review = null;
      render(s);
      inner.querySelector('.addTool')?.focus({ preventScroll: true });
      poll(s);
    };
    const review = (s.review = { cancelTool: finish });
    clearTimeout(s.timer);
    s.cycle++;
    const copy = el('section', 'removeCopy toolEdit');
    copy.append(
      el('h3', '', 'Add a tool or model'),
      el(
        'p',
        'hint',
        'Use the name as it appears in the post. Give it a different archive name if the author used shorthand.',
      ),
    );
    const feedback = el('p', 'warn');
    feedback.setAttribute('role', 'alert');
    const fields = ['Name in the post', 'Archive name (optional)'].map((text) => {
      const label = el('label', '', text),
        input = el('input');
      input.maxLength = 80;
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.addEventListener('keydown', (e) => {
        e.stopPropagation();
        if (e.isTrusted && !e.isComposing && e.key === 'Enter') {
          e.preventDefault();
          submit();
        }
      });
      label.append(input);
      copy.append(label);
      return input;
    });
    const cancel = button('sm', 'Cancel', finish);
    const save = button('saveTool', 'Add tool or model', submit);
    async function submit() {
      if (!active() || review.busy || save.disabled) return;
      const [mention, label] = fields.map((f) => f.value.trim());
      if (!mention) {
        feedback.textContent = 'Enter a tool or model mentioned in this post.';
        fields[0].focus();
        return;
      }
      review.busy = cancel.disabled = save.disabled = true;
      fields.forEach((f) => (f.readOnly = true));
      feedback.textContent = '';
      save.textContent = 'Saving…';
      let result;
      try {
        result = await api({
          action: 'addInspectedTool',
          demo: s.demo,
          id: s.id,
          toolRevision,
          mention,
          label,
        });
      } catch {
        feedback.textContent = 'Couldn’t confirm the save. Try again or cancel to refresh.';
      }
      if (!active()) return;
      review.busy = cancel.disabled = false;
      if (result?.saved) {
        s.tool = result.tool;
        s.all = false;
        s.hint = false;
        s.fingerprint = null;
        finish();
        return;
      }
      if (result?.changed) {
        feedback.textContent = 'The post changed. Go back to review its tools and models.';
        cancel.textContent = 'Go back';
        save.remove();
        return;
      }
      if (result?.invalid)
        feedback.textContent = 'Use the exact tool or model name from the saved text, including any @.';
      if (result?.duplicate)
        feedback.textContent = 'Already listed. To rename it, use Edit tools & models in the archive.';
      if (result?.limit)
        feedback.textContent = 'This post has six manual tool entries. Review them in the archive.';
      fields.forEach((f) => (f.readOnly = false));
      save.disabled = false;
      save.textContent = 'Add tool or model';
    }
    copy.append(feedback);
    inner.replaceChildren(copy);
    inner.scrollTop = 0;
    foot.replaceChildren(cancel, save);
    position();
    fields[0].focus({ preventScroll: true });
  }
  function removal(s) {
    if (current !== s || s.source || !s.data?.post || s.demo) return;
    const p = s.data.post;
    const review = (s.review = {});
    const active = () => current === s && s.review === review;
    const quit = () => {
      if (!active() || review.busy) return;
      s.review = null;
      render(s);
      foot.querySelector('.remove')?.focus({ preventScroll: true });
    };
    const cancel = button('sm', 'Cancel', quit);
    const copy = el('section', 'removeCopy');
    const preview = el('p', 'hint', 'Checking the archive…');
    preview.setAttribute('role', 'status');
    copy.append(
      el('h3', '', 'Remove @' + p.handle + '’s post?'),
      el('p', 'snippet', p.body.length > 175 ? p.body.slice(0, 172) + '…' : p.body),
      el(
        'p',
        '',
        'This removes the local copy. Hover for 1.5 seconds or press Option + X to save a fresh copy later.',
      ),
      preview,
    );
    inner.replaceChildren(copy);
    inner.scrollTop = 0;
    foot.replaceChildren(cancel);
    cancel.focus({ preventScroll: true });
    position();
    const fail = () => {
      if (!active()) return;
      review.busy = false;
      cancel.disabled = false;
      preview.textContent = 'Removal couldn’t be confirmed. Check the post again.';
      foot.replaceChildren(
        cancel,
        button('sm', 'Review again', () => removal(s)),
      );
    };
    api({ action: 'reviewRemoval', id: s.id })
      .then((result) => {
        if (!active()) return;
        if (result.changed || !result.token) return fail();
        const { notes, answers, token } = result;
        preview.className = 'warn';
        preview.textContent = [
          notes ? 'Your private note will also be deleted.' : '',
          answers
            ? answers +
              (answers === 1 ? ' saved answer will' : ' saved answers will') +
              ' stay in history and may still mention this post.'
            : '',
        ]
          .filter(Boolean)
          .join(' ');
        preview.hidden = !preview.textContent;
        const yes = button('confirm', 'Remove from archive', async () => {
          if (!active() || review.busy) return;
          review.busy = true;
          yes.disabled = cancel.disabled = true;
          yes.textContent = 'Removing…';
          try {
            const result = await api({ action: 'removeInspected', id: s.id, token });
            if (!active()) return;
            if (result.removed !== 1) return fail();
            status.textContent = 'Removed from archive';
            inner.replaceChildren(el('p', 'note', 'The original post is unchanged on X.'));
            foot.replaceChildren();
            dismiss.focus({ preventScroll: true });
            s.noticeTimer = setTimeout(() => {
              if (active()) close();
            }, 1600);
          } catch {
            fail();
          }
        });
        foot.append(yes);
        position();
      })
      .catch(fail);
  }
  function explanation(match, demo) {
    const detail = el('details', 'hint');
    detail.append(
      el(
        'summary',
        '',
        match.certainty === 'likely'
          ? 'Likely ' + match.name + ' · Why?'
          : 'Confirmed name · ' + match.name,
      ),
      el(
        'p',
        '',
        match.why || 'This archive name was confirmed locally. The original wording is preserved.',
      ),
    );
    if (!demo && /^\d+$/.test(match.release_id)) {
      const link = el('a', '', 'View announcement ↗');
      link.href = 'https://x.com/i/status/' + match.release_id;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      detail.append(link);
    }
    return detail;
  }
  function portrait(target, other, demo) {
    if (demo && other.origin !== 'recorded') {
      target.insertAdjacentHTML('beforeend', demoArt.portrait(other, 28));
      return;
    }
    const initial = el('b', 'avatar', Array.from(other.author || other.handle)[0].toUpperCase());
    target.append(initial);
    if (!other.thumbnail) return;
    const image = el('img', 'avatar');
    image.alt = '';
    image.onload = () => initial.replaceWith(image);
    image.src = 'data:image/jpeg;base64,' + other.thumbnail;
  }
  function render(s) {
    if (s.review) return;
    const d = s.data,
      p = d?.post,
      busy = !s.error && (!d || (!p && s.missing < 3) || ['running', 'pending'].includes(p?.status));
    const message = s.saveFailed
      ? 'Couldn’t confirm save'
      : s.error
        ? 'Archive unavailable'
        : !d
          ? s.demo
            ? 'Checking archive…'
            : 'Saving…'
          : !p
            ? busy
              ? 'Saving post…'
              : 'Source unavailable'
            : {
                running: 'Flint is analyzing…',
                pending: 'Waiting for Flint…',
                failed: 'Analysis failed',
                offline: 'Inference off',
              }[p.status] || origin(p);
    const pitch = p?.status === 'ready' && d.pitch?.question ? d.pitch : null;
    category.textContent = pitch?.category || p?.editorial?.category || '';
    const label = s.demo ? 'Demo · ' + message : message;
    if (
      ((!s.demo && p?.origin === 'live') || (s.demo && globalThis.copilotReplay)) &&
      p?.status === 'ready' &&
      !s.error &&
      !s.saveFailed
    ) {
      status.replaceChildren();
      status.removeAttribute('title');
    } else {
      status.replaceChildren(el('span', 'by', label));
      status.title = label;
    }
    track.hidden = !!s.suppressed || !busy || (!d && !s.pending);
    const active = shadow.activeElement,
      key = active?.dataset.focus,
      scroll = inner.scrollTop;
    const toolScroll = inner.querySelector('.tools')?.scrollLeft || 0;
    const restore = () => {
      if (active && active !== dismiss && !active.isConnected) {
        const replacement =
          key && [...shadow.querySelectorAll('[data-focus]')].find((x) => x.dataset.focus === key);
        (replacement || inner).focus({ preventScroll: true });
      }
      const tools = inner.querySelector('.tools');
      if (tools) {
        tools.scrollLeft = toolScroll;
        const selected = tools.querySelector('[aria-pressed=true]');
        if (selected && (s.jump || !toolScroll)) {
          const bounds = tools.getBoundingClientRect(),
            item = selected.getBoundingClientRect();
          if (item.left < bounds.left) tools.scrollLeft += item.left - bounds.left - 3;
          if (item.right > bounds.right - 33) tools.scrollLeft += item.right - bounds.right + 33;
        }
      }
      inner.scrollTop = scroll;
      position();
    };
    const openArchive = async () => {
      if (current !== s) return;
      try {
        await api({ action: 'open', demo: s.demo, id: s.id, pitch: pitch?.id });
      } catch {
        if (current === s) status.textContent = 'Couldn’t open the archive. Check the extension.';
      }
    };
    const archive = button('archive', pitch ? 'Open pitch ↗' : 'Open saved post ↗', openArchive);
    archive.dataset.focus = 'archive';
    const detail = (ref) => {
      if (!s.source) {
        s.contextScroll = inner.scrollTop;
        s.contextFocus = shadow.activeElement?.dataset.focus;
      }
      s.source = ref.id;
      render(s);
      inner.scrollTop = 0;
      inner.querySelector('button')?.focus({ preventScroll: true });
    };
    const back = () => {
      s.source = null;
      render(s);
      inner.scrollTop = s.contextScroll || 0;
      const prior = [...shadow.querySelectorAll('[data-focus]')].find(
        (x) => x.dataset.focus === s.contextFocus,
      );
      (prior || inner).focus({ preventScroll: true });
    };
    inner.replaceChildren();
    foot.replaceChildren(archive);
    if (!p) foot.replaceChildren();
    if (!s.demo && s.saveFailed) {
      const retry = button('sm', 'Retry', () => {
        if (s !== current || !s.saveFailed) return;
        s.saveFailed = false;
        s.error = null;
        render(s);
        poll(s);
      });
      inner.append(
        el(
          'p',
          'note',
          'The local archive didn’t confirm the save. Check the connection and retry. A queued copy may still arrive.',
        ),
      );
      foot.prepend(retry);
      restore();
      return;
    }
    if (!s.demo && s.suppressed) {
      status.textContent = 'Removed from archive';
      status.textContent += ' · @' + s.handle;
      inner.append(
        el('p', 'note', 'Hover again for 1.5 seconds or press Option + X to save a fresh copy.'),
      );
      restore();
      return;
    }
    if (p) {
      if (s.demo && globalThis.copilotReplay && !s.source) foot.prepend(el('span', 'saved', '✓ Saved'));
      if (!s.demo && !s.source) {
        const remove = iconButton(
          'remove',
          'Remove from archive',
          'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
          () => removal(s),
        );
        remove.dataset.focus = 'remove';
        remove.setAttribute('aria-label', 'Remove @' + p.handle + '’s post from the local archive');
        archive.before(remove);
        if (s.receipt?.saved) {
          const saved = el('span', 'saved', '✓ Saved');
          if (s.receipt.previous) saved.title = 'Previously saved';
          foot.prepend(saved);
        }
      }
      if (s.source) {
        const ref = [p, ...(pitch?.contributors || []), ...d.others].find((q) => q?.id === s.source);
        if (ref) {
          const section = el('div', 'original');
          const context = button('sm', '← Context', back);
          context.dataset.focus = 'back';
          section.append(
            context,
            el(
              'p',
              'hint',
              s.demo && !globalThis.copilotReplay
                ? 'Synthetic original · ' + origin(ref)
                : 'Original post',
            ),
            el('b', '', ref.author),
            el(
              'div',
              'hint',
              '@' + ref.handle + ' · ' + new Date(ref.published * 1000).toLocaleString(),
            ),
            el('p', '', ref.body),
          );
          if (ref.kind) section.append(el('div', 'hint', 'Evidence · ' + ref.kind));
          if (ref.editorial?.addition)
            section.append(el('div', 'hint', 'Interpretation'), el('p', '', ref.editorial.addition));
          for (const m of ref.entityMatches || []) section.append(explanation(m, s.demo));
          if (!s.demo || (globalThis.copilotReplay && !globalThis.copilotReplay.synthetic)) {
            const a = el('a', '', 'View on X ↗');
            a.dataset.focus = 'full';
            a.href = sourceURL(ref);
            a.target = '_blank';
            a.rel = 'noopener noreferrer';
            section.append(a);
          }
          inner.append(section);
          restore();
          return;
        }
        s.source = null;
      }
    }
    if (!p) {
      inner.append(
        el(
          'p',
          'note',
          s.error ||
            (!d
              ? 'Looking up this post in your archive…'
              : busy
                ? 'Waiting for the local archive to confirm capture.'
                : 'No saved copy is available. Inspect this post again to save a fresh copy.'),
        ),
      );
    } else {
      const top = el('div', 'top');
      if (p.tools?.length || p.status === 'ready') {
        const tools = el('div', 'tools');
        tools.setAttribute('role', 'group');
        tools.setAttribute('aria-label', 'Tools & models');
        if (!p.tools?.length && d.toolRevision) tools.append(el('span', 'sm', 'Tools & models'));
        if (p.tools?.length)
          for (const name of p.tools) {
            const match = p.entityMatches?.find((m) => m.direct === name);
            const label = match?.certainty === 'confirmed' ? match.name : name;
            const chip = button('choice', label, () => {
              s.tool = name;
              s.all = false;
              s.hint = false;
              s.jump = true;
              clearTimeout(s.timer);
              poll(s);
            });
            chip.dataset.focus = 'tool-' + name;
            chip.title =
              match?.certainty === 'likely'
                ? 'Likely ' + match.name + ' · See matching details'
                : 'Who else mentioned ' + label + '?';
            chip.setAttribute('aria-pressed', String((match?.name || name) === d.mentionTool));
            tools.append(chip);
          }
        if (d.toolRevision) {
          const add = iconButton('addTool', 'Add a tool or model', 'M12 5v14M5 12h14', () => addTool(s));
          add.dataset.focus = 'add-tool';
          tools.append(add);
        } else if (!p.tools?.length)
          tools.append(el('span', 'hint', 'None identified in captured text'));
        top.append(tools);
      }
      if (top.childElementCount) inner.append(top);
      const story = el('section', 'story');
      if (pitch) {
        const question = el('h2', pitch.question.length > 102 ? 'long' : '', pitch.question);
        story.append(question);
        const addition = pitch.correction
          ? 'The author later corrected this report. Read the update before using it on air.'
          : p.editorial?.addition;
        if (addition) {
          const line = button('addition', addition, () => detail(pitch.correction || p));
          line.dataset.focus = 'addition';
          line.title =
            (pitch.correction ? 'Inspect the correction by @' : 'Inspect the source by @') + p.handle;
          story.append(line);
        }
        // Only a vetted, locally indexed episode can create an external link.
        const ep = pitch.episode;
        if (
          ep?.url &&
          /^https:\/\/(?:www\.)?(?:superlinear\.fm|youtube\.com|youtu\.be)\//i.test(ep.url)
        ) {
          const episode = el('a', 'episode');
          episode.dataset.focus = 'episode';
          episode.target = '_blank';
          episode.rel = 'noopener noreferrer';
          episode.href = ep.url;
          episode.title = ep.title;
          const id = String(ep.id).replace(/^ep\s*/i, '');
          const name = (ep.passage || ep.title)
            .replace(/superlinear/gi, '')
            .replace(/^[\s·|:—–-]+|[\s·|:—–-]+$/g, '');
          episode.append(el('b', '', 'EP' + id), el('span', '', name));
          story.append(episode);
        } else {
          const prior = pitch.contributors?.find(
            (q) => q.id !== p.id && q.published < p.published && q.finding && q.kind !== 'repeat',
          );
          if (prior) {
            const reference = button('episode', '', () => detail(prior));
            reference.dataset.focus = 'prior';
            reference.title = 'Read the saved post by @' + prior.handle;
            reference.append(el('b', '', '@' + prior.handle), el('span', '', prior.finding));
            story.append(reference);
          }
        }
      } else {
        const states = {
          running: [
            'Looking for an episode angle…',
            s.slow ? 'Flint is taking longer than usual. The post is safe to revisit later.' : '',
          ],
          pending: [
            'Waiting for Flint…',
            s.slow ? 'Analysis is queued. Check the desktop connection in Settings.' : '',
          ],
          failed: ['Analysis couldn’t finish', 'Open this saved post to retry with Flint.'],
          offline: ['Analysis is off', 'Enable Flint in Settings to look for an episode angle.'],
        };
        const fallback =
          p.editorial?.action === 'irrelevant'
            ? 'No podcast angle here.'
            : p.editorial?.action === 'background'
              ? 'Background for later.'
              : 'No active pitch for this post.';
        const [title, help] = states[p.status] || [fallback, 'You can find it in Saved posts.'];
        story.append(el('h3', '', title));
        if (help) story.append(el('p', '', help));
      }
      inner.append(story);
      const people = (kind, label, windowText, rows, total) => {
        const pitchRow = kind === 'pitch',
          expanded = s.all === kind;
        const block = el('section', 'block'),
          row = el('div', 'people'),
          copy = el('div');
        const toggle = () => {
          s.all = expanded ? false : kind;
          render(s);
          if (!expanded) {
            const section = inner.querySelector('.details');
            if (section)
              inner.scrollTop += Math.max(
                0,
                Math.min(
                  section.getBoundingClientRect().bottom - inner.getBoundingClientRect().bottom,
                  section.previousSibling.getBoundingClientRect().top -
                    inner.getBoundingClientRect().top,
                ),
              );
          }
        };
        const header = el('div', 'scope-title');
        const expand = button('more', label, toggle);
        expand.dataset.focus = 'more-' + kind;
        expand.setAttribute('aria-expanded', String(expanded));
        expand.title = expanded ? 'Hide sources' : 'View sources';
        header.append(expand);
        if (!pitchRow) {
          const info = iconButton(
            'info',
            'How authors are selected',
            'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v5m0-9v.4',
            () => {
              s.hint = !s.hint;
              render(s);
            },
          );
          info.dataset.focus = 'how';
          info.setAttribute('aria-expanded', String(!!s.hint));
          header.append(info);
        }
        copy.append(header, el('div', 'scope', windowText));
        row.append(copy);
        const faces = el('div', 'faces');
        const visible = rows.slice(0, innerWidth < 375 ? 2 : 4);
        for (const other of visible) {
          const face = button('face', '', () => detail(other));
          face.dataset.focus = kind + '-face-' + other.id;
          face.title = (other.author || other.handle) + ' · @' + other.handle + ' · ' + age(other);
          face.setAttribute('aria-label', 'Open post by @' + other.handle);
          portrait(face, other, s.demo);
          faces.append(face);
        }
        const openAll = pitchRow
          ? openArchive
          : async () => {
              if (current !== s) return;
              try {
                await api({ action: 'open', demo: s.demo, id: s.id, tool: d.mentionTool });
              } catch {
                if (current === s) status.textContent = 'Couldn’t open saved posts.';
              }
            };
        if (total > visible.length) {
          const extra = total - visible.length;
          const overflow = button('overflow', '+' + extra, total > rows.length ? openAll : toggle);
          overflow.dataset.focus = 'overflow-' + kind;
          overflow.title = extra + ' more ' + (extra === 1 ? 'author' : 'authors');
          overflow.setAttribute('aria-label', overflow.title);
          faces.append(overflow);
        }
        if (!rows.length) faces.append(el('span', 'scope', 'No matches'));
        row.append(faces);
        block.append(row);
        const notes = el('div', 'details');
        if (!pitchRow && s.hint) {
          const counts = d.matchCounts;
          notes.append(
            el(
              'p',
              'hint',
              'Only saved posts published in the last 48 hours, excluding @' +
                p.handle +
                '. Includes secondary mentions across topics. Corrections and firsthand tests rank ahead of repeats.' +
                (globalThis.copilotReplay
                  ? ' This replay uses matching tool names at the time of recording.'
                  : ' Likely versions follow explicit and confirmed matches.'),
            ),
          );
          if (counts)
            notes.append(
              el(
                'p',
                'hint',
                counts.explicit +
                  ' explicit · ' +
                  counts.confirmed +
                  ' confirmed locally · ' +
                  counts.likely +
                  ' likely',
              ),
            );
          for (const m of p.entityMatches || []) notes.append(explanation(m, s.demo));
          for (const family of d.relatedTools || []) {
            const lead = family.unresolved ? 'Version unclear · ' : 'Separate version · ';
            const link = button(
              'sm',
              lead +
                family.name +
                ' · ' +
                family.count +
                (family.count === 1 ? ' post' : ' posts') +
                ' ↗',
              async () => {
                if (current !== s) return;
                try {
                  await api({ action: 'open', demo: s.demo, id: s.id, tool: family.name });
                } catch {
                  if (current === s) status.textContent = 'Couldn’t open saved posts.';
                }
              },
            );
            notes.append(link);
          }
        }
        if (expanded) {
          const n = pitchRow ? pitch.count : d.count;
          notes.append(
            el(
              'p',
              'hint',
              total +
                (total === 1 ? ' author' : ' authors') +
                ' · ' +
                n +
                (n === 1 ? ' saved post' : ' saved posts') +
                ' · ' +
                (pitchRow ? 'All time' : '48h'),
            ),
          );
          for (const other of rows) {
            const who = button('who', '', () => detail(other));
            who.dataset.focus = kind + '-author-' + other.id;
            const copy = el('span');
            const match = !pitchRow && other.entityMatches?.find((m) => m.name === d.mentionTool);
            const tag = match
              ? match.certainty === 'likely'
                ? 'Likely version'
                : 'Confirmed locally'
              : other.editorial?.kind || other.kind;
            const line = (pitchRow && other.finding) || other.body;
            copy.append(
              el('b', '', other.author || other.handle),
              el('small', 'hint', '  · ' + age(other) + (tag ? ' · ' + tag : '')),
              el('div', 'source-copy', line.length > 135 ? line.slice(0, 132) + '…' : line),
            );
            who.append(copy, el('small', '', '↗'));
            notes.append(who);
          }
          if (total > rows.length) notes.append(button('sm', 'Show all sources ↗', openAll));
        }
        if (notes.childElementCount) block.append(notes);
        inner.append(block);
      };
      if (pitch?.contributors?.length)
        people(
          'pitch',
          'Pitch contributors',
          'Saved evidence · All time',
          pitch.contributors,
          pitch.authors,
        );
      if (d.mentionTool) {
        const inferred =
          d.matchCounts?.likely ||
          d.matchCounts?.confirmed ||
          p.entityMatches?.some((m) => m.name === d.mentionTool);
        const label = (inferred ? 'Who else discussed ' : 'Who else mentioned ') + d.mentionTool + '?';
        people('tool', label, 'Saved posts · 48h', d.others, d.authors);
      }
    }
    restore();
    s.jump = false;
  }
  async function poll(s) {
    const cycle = (s.cycle = (s.cycle || 0) + 1);
    if (s !== current) return;
    if (!document.hidden && !s.review) {
      try {
        if (s.save) {
          const receipt = await s.save();
          if (!s.demo && typeof receipt?.saved !== 'boolean') throw Error('Missing receipt');
          s.save = null;
          s.receipt = receipt;
          if (!s.demo && !receipt.saved) {
            s.suppressed = true;
            if (s === current) render(s);
            return;
          }
        }
        if (s !== current) return;
        const d = await api({ action: 'panel', demo: s.demo, id: s.id, tool: s.tool });
        if (s !== current || cycle !== s.cycle) return;
        if (d.post && d.post.id !== s.id) throw Error('Post identity changed.');
        // Don't disturb an expanded source or keyboard focus on unrelated revisions.
        const fingerprint = JSON.stringify(d);
        if (!d.post) s.missing = s.data?.post ? 3 : s.missing + 1;
        if (s.jump || s.error || s.fingerprint !== fingerprint || s.missing === 3) {
          Object.assign(s, { error: null, data: d, fingerprint });
          render(s);
        }
      } catch {
        if (s !== current || cycle !== s.cycle) return;
        s.data = null;
        if (!s.demo && s.save) {
          s.saveFailed = true;
          s.error = 'Save unconfirmed';
          render(s);
          return;
        }
        s.error =
          'Can’t reach the local archive. Check the native bridge. This panel will retry automatically.';
        render(s);
      }
    }
    // Poll only for new data. Never resubmit the save or inference from a timer.
    if (s !== current || cycle !== s.cycle) return;
    const analyzing = ['pending', 'running'].includes(s.data?.post?.status);
    const delay = s.error ? 4000 : analyzing ? 100 : s.data?.post?.status === 'ready' ? 1200 : 550;
    s.timer = setTimeout(() => poll(s), delay);
  }
  function open(article, id, demo, save, onClose, hover = false, handle = '') {
    close();
    const s = (current = {
      article,
      id,
      demo,
      save,
      onClose,
      handle,
      hover,
      missing: 0,
      returnFocus: document.activeElement,
    });
    inner.scrollTop = 0;
    document.body.append(host);
    render(s);
    // A cached answer paints as soon as it arrives, without flashing the loader.
    s.pendingTimer = setTimeout(() => {
      if (current === s && !s.suppressed && !s.data && !s.error) {
        s.pending = true;
        track.hidden = false;
      }
    }, 125);
    s.slowTimer = setTimeout(() => {
      if (current === s && ['pending', 'running'].includes(s.data?.post?.status)) {
        s.slow = true;
        render(s);
      }
    }, 10000);
    if (!hover) dismiss.focus({ preventScroll: true });
    poll(s);
    return true;
  }
  document.addEventListener(
    'pointerdown',
    (e) => {
      if (current && e.target !== host) close();
    },
    true,
  );
  window.addEventListener('resize', () => {
    if (current && !current.review && !!inner.querySelector('.faces')) render(current);
    else position();
  });
  window.addEventListener('scroll', position, { passive: true });
  new ResizeObserver(position).observe(host);
  return {
    open,
    close,
    shortcut,
    age,
    reviewing: () => !!current?.review,
    moveTo(article, scrolled = false) {
      if (current && !current.review && article !== current.article && (!scrolled || current.hover))
        close();
    },
    check(article, id) {
      if (article === current?.article && current.id !== id) close();
    },
  };
})();
