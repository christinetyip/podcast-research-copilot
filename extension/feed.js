(() => {
  const HOVER_MS = 2000;
  const posts = document.getElementById('posts'),
    status = document.getElementById('status');
  const retry = document.getElementById('retry');
  const call = (action, args = {}) => api({ action, demo: true, ...args });
  const replay = globalThis.copilotReplay;
  let pending,
    lastOpened,
    sequence = [];
  let suspended = false;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  function playback(video) {
    if (
      suspended ||
      document.hidden ||
      reduced.matches ||
      video.dataset.paused ||
      video.dataset.visible !== 'yes'
    ) {
      video.pause();
    } else {
      video.play().catch(() => {
        video.controls = true;
      });
    }
  }
  const clips = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        entry.target.dataset.visible = entry.intersectionRatio >= 0.5 ? 'yes' : 'no';
        playback(entry.target);
      }
    },
    { threshold: 0.5 },
  );
  const updateClips = () => posts.querySelectorAll('video').forEach(playback);
  document.addEventListener('visibilitychange', updateClips);
  if (replay) {
    document.querySelector('.intro .mouse').innerHTML =
      'Replay · Hover for 2 seconds or press <kbd>⌥ X</kbd>';
    document.querySelector('.intro .touch').textContent = 'Replay · Tap a post';
    window.addEventListener('suspendfeed', () => {
      suspended = true;
      cancel();
      contextPanel.close();
      lastOpened = null;
      updateClips();
    });
    window.addEventListener('resumefeed', () => {
      suspended = false;
      updateClips();
    });
  }
  const dashboard = document.querySelector('.bar a');
  if (replay)
    dashboard.onclick = (e) => {
      e.preventDefault();
      cancel();
      contextPanel.close();
      call('open');
    };

  function cancel() {
    if (!pending) return;
    clearTimeout(pending.timer);
    clearTimeout(pending.switchTimer);
    pending.cue.remove();
    pending = null;
  }
  function inspect(article, hover = false) {
    cancel();
    if (!posts.contains(article) || document.hidden || suspended) return;
    lastOpened = article;
    const id = article.dataset.id;
    const opened = contextPanel.open(
      article,
      id,
      true,
      async () => {
        const saved = await call('seed', { id });
        if (replay) markSaved(article);
        return saved;
      },
      () => article.removeAttribute('data-inspected'),
      hover,
    );
    article.setAttribute('data-inspected', '');
    return opened;
  }
  function eligible() {
    return (
      !suspended &&
      !document.hidden &&
      document.hasFocus() &&
      getSelection().isCollapsed &&
      !contextPanel.reviewing()
    );
  }
  posts.addEventListener('pointermove', (e) => {
    if (!e.isTrusted || e.pointerType !== 'mouse') return;
    if (replay && !document.hasFocus() && parent.document.hasFocus()) window.focus();
    const article = e.target.closest('article');
    if (!article || e.target.closest('a,button') || e.buttons || article === lastOpened || !eligible())
      return cancel();
    if (pending?.article === article) {
      pending.x = e.clientX;
      pending.y = e.clientY;
      return;
    }
    cancel();
    const task = (pending = { article, x: e.clientX, y: e.clientY });
    task.cue = hoverCue(article.dataset.handle, task, HOVER_MS);
    task.switchTimer = setTimeout(() => contextPanel.moveTo(article), 180);
    task.timer = setTimeout(() => {
      if (task !== pending) return;
      const hit = document.elementFromPoint(task.x, task.y);
      if (!eligible() || !article.contains(hit)) return cancel();
      inspect(article, true);
    }, HOVER_MS);
  });
  posts.addEventListener('pointerout', (e) => {
    if (pending && !pending.article.contains(e.relatedTarget)) cancel();
    if (lastOpened && !lastOpened.contains(e.relatedTarget)) lastOpened = null;
  });
  document.addEventListener(
    'keydown',
    (e) => {
      if (e.key === 'Escape' && pending) lastOpened = pending.article;
      cancel();
    },
    true,
  );
  for (const name of ['scroll', 'wheel', 'pointerdown', 'pointercancel', 'visibilitychange'])
    document.addEventListener(name, cancel, true);
  for (const name of ['blur', 'pagehide', 'resize']) window.addEventListener(name, cancel);

  function avatar(post) {
    if (!replay) return demoArt.portrait(post, 42);
    if (post.thumbnail)
      return (
        '<img alt="" class="avatar" width="42" height="42" src="data:image/jpeg;base64,' +
        post.thumbnail +
        '">'
      );
    return '<span class="avatar initial" aria-hidden="true"></span>';
  }
  function markSaved(article) {
    const mark = article.querySelector('.savedMark');
    if (mark) mark.hidden = !replay.isSaved(article.dataset.id);
  }
  function card(post) {
    const article = document.createElement('article');
    article.dataset.id = post.id;
    article.dataset.handle = post.handle;
    article.tabIndex = 0;
    if (!replay) article.setAttribute('role', 'button');
    article.setAttribute('aria-label', 'Inspect ' + post.author + ' — ' + post.body);
    article.setAttribute('aria-haspopup', 'dialog');
    article.setAttribute('aria-keyshortcuts', 'Alt+X');
    article.innerHTML =
      avatar(post) + '<div><div class="by"><b></b></div><div class="body"></div></div>';
    if (article.querySelector('.initial'))
      article.querySelector('.initial').textContent = Array.from(post.author || post.handle)[0];
    article.querySelector('b').textContent = post.author;
    const stamp = document.createElement('time');
    const date = new Date(post.published * 1000);
    stamp.dateTime = date.toISOString();
    stamp.textContent = replay
      ? date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
      : contextPanel.age(post);
    stamp.title = date.toLocaleString();
    article.querySelector('.by').append('  @' + post.handle + ' · ', stamp);
    const body = article.querySelector('.body');
    for (const word of post.body.split(/(@[a-zA-Z0-9_]+|#[a-zA-Z0-9_]+)/g)) {
      if (!/^[@#]/.test(word)) body.append(word);
      else {
        const tag = document.createElement('span');
        tag.textContent = word;
        tag.className = 'mention';
        body.append(tag);
      }
    }
    if (replay) {
      const row = document.createElement('div');
      row.className = 'postActions';
      const url = 'https://x.com/' + encodeURIComponent(post.handle) + '/status/' + post.id;
      const icon = (path) =>
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
        path +
        '"/></svg>';
      const original = document.createElement('a');
      original.target = '_blank';
      original.rel = 'noopener noreferrer';
      original.href = url;
      original.innerHTML =
        icon(
          'M20.5 10.4c0 4.7-3.8 7.6-8.5 7.6l-5.8 3 .6-4.4a7.4 7.4 0 0 1-3.3-6.2C3.5 6 7.2 3 12 3s8.5 3 8.5 7.4Z',
        ) + 'View thread on X';
      const mark = document.createElement('span');
      mark.className = 'savedMark';
      mark.title = 'Saved in this replay';
      mark.innerHTML = icon('M6 3h12v18l-6-4-6 4Z');
      const copy = document.createElement('button');
      copy.title = 'Copy post link';
      copy.setAttribute('aria-label', copy.title);
      copy.innerHTML = icon('M9 10H5v11h14V10h-4M12 15V2m-5 5 5-5 5 5');
      const result = document.createElement('span');
      result.setAttribute('role', 'status');
      copy.onclick = async () => {
        try {
          await navigator.clipboard.writeText(url);
          result.textContent = 'Copied';
        } catch {
          result.textContent = 'Copy the thread link instead';
        }
        setTimeout(() => {
          result.textContent = '';
        }, 2000);
      };
      if (replay.synthetic) row.append('Synthetic post', mark);
      else row.append(original, result, mark, copy);
      if (post.media) {
        const moving = post.media[0].startsWith('data:video/');
        const media = document.createElement(moving ? 'video' : 'img');
        media.className = 'attachment';
        if (moving) {
          media.muted = true;
          media.loop = true;
          media.playsInline = true;
          media.controls = reduced.matches;
          media.setAttribute('aria-label', 'Silent excerpt of the recorded post');
          for (const data of post.media) {
            const source = document.createElement('source');
            source.type = data.slice(5, data.indexOf(';'));
            source.src = data;
            media.append(source);
          }
          clips.observe(media);
        } else {
          media.alt = 'Still from the recorded post';
          media.src = post.media[0];
        }
        if (moving && !reduced.matches) {
          const wrap = document.createElement('div');
          wrap.className = 'clip';
          const toggle = document.createElement('button');
          toggle.className = 'pause';
          const label = () => {
            toggle.setAttribute('aria-label', media.paused ? 'Play clip' : 'Pause clip');
            toggle.textContent = media.paused ? '▶' : 'Ⅱ';
          };
          media.onplay = media.onpause = label;
          toggle.onclick = () => {
            media.dataset.paused = media.paused ? '' : 'yes';
            playback(media);
          };
          label();
          wrap.append(media, toggle);
          body.after(wrap);
        } else body.after(media);
      }
      body.parentElement.append(row);
      markSaved(article);
    }
    // Keep an alternative for keyboards, assistive technology and touchscreens.
    article.addEventListener('click', (e) => {
      if (e.target.closest('a,button')) return;
      if (e.detail === 0 || e.pointerType === 'touch' || e.pointerType === 'pen') inspect(article);
    });
    article.addEventListener('keydown', (e) => {
      if (e.target === article && !e.repeat && (e.key === 'Enter' || e.key === ' ')) {
        e.preventDefault();
        inspect(article);
      }
    });
    return article;
  }
  function order(latest) {
    cancel();
    contextPanel.close();
    lastOpened = null;
    clips.disconnect();
    posts.querySelectorAll('video').forEach((v) => v.pause());
    document.getElementById('forYou').setAttribute('aria-pressed', String(!latest));
    document.getElementById('latest').setAttribute('aria-pressed', String(latest));
    const shown = latest ? [...sequence].sort((a, b) => b.published - a.published) : sequence;
    posts.replaceChildren(...shown.map(card));
    window.scrollTo(0, 0);
  }
  document.getElementById('forYou').onclick = () => order(false);
  document.getElementById('latest').onclick = () => order(true);
  async function load() {
    retry.hidden = true;
    status.textContent = 'Loading demo posts…';
    try {
      const data = await call('samples');
      const mode =
        data.mode === 'live'
          ? data.launcherConfigured
            ? 'Live Flint'
            : 'Inference unavailable'
          : 'Authored examples';
      document.getElementById('mode').textContent = replay?.synthetic
        ? 'Synthetic posts · Recorded Flint analysis'
        : replay
          ? 'X posts · ' +
            new Date(replay.clock * 1000).toLocaleDateString('en-US', {
              month: 'short',
              day: 'numeric',
              year: 'numeric',
            }) +
            ' · Recorded Flint analysis'
          : 'Demo · Synthetic X feed · ' + mode;
      const shown = data.posts.filter((p) => p.id !== '1006');
      if (!replay)
        shown.sort(
          (a, b) => Number(b.id === '1005') - Number(a.id === '1005') || b.published - a.published,
        );
      sequence = shown;
      order(false);
      status.textContent = '';
    } catch {
      status.textContent = 'Demo unavailable. Check the native bridge, then reconnect.';
      retry.hidden = false;
    }
  }
  retry.onclick = load;
  contextPanel.shortcut(inspect);
  window.addEventListener(
    'scroll',
    () => {
      const next = document.querySelector('article:hover');
      if (next) contextPanel.moveTo(next, true);
    },
    { passive: true },
  );
  load();
})();
