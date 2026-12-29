(() => {
  const selector = 'article';
  const tracked = new Map();
  // X may keep the last route's DOM for a frame after changing the URL. Never
  // reclassify a private card as public just because the address has changed.
  const restrictedCards = new WeakSet();
  let active = false,
    scheduled = false,
    automatic = false;
  const privateAreas = [
    '[hidden]',
    '[inert]',
    '[aria-hidden="true"]',
    '[role="dialog"]',
    '[aria-modal="true"]',
    '[data-testid="DmDrawer"]',
    '[data-testid*="messageEntry" i]',
    '[data-testid*="conversationPanel" i]',
    '[data-testid="placementTracking"]',
    '[data-testid*="composer" i]',
    '[data-testid*="tweetTextarea" i]',
    '[contenteditable="true"]',
  ].join(',');
  const excluded = privateAreas + ',[data-slot="embedded-tweet-frame"]';
  // X gives ordinary @mentions role=link too. Only accept visible, exact
  // profile links within the text, never an embedded post masquerading as one.
  const quoteSelector = '[data-slot="embedded-tweet-frame"],[data-testid="quoteTweet"],[role="link"]';
  const privateMarkers = [
    '[data-testid*="protected" i]',
    '[data-testid="icon-lock"]',
    '[data-testid="lock"]',
    '[data-testid="iconLock"]',
    '[data-icon="lock"]',
    '[data-slot*="protected" i]',
    '[data-protected]:not([data-protected="false"])',
    '[aria-label*="protected" i]',
    '[aria-label="lock" i]',
    '[aria-label="private account" i]',
    '[title*="protected" i]',
    '[data-testid="placementTracking"]',
  ].join(',');
  const timeline = () => supportsXPosts(location.pathname);
  const visibleText = (el) =>
    el &&
    !el.closest(excluded) &&
    el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true });
  // Keep only an X avatar path from this post's author, never an inline
  // image, media attachment, or a quoted author's photo.
  function profilePhoto(card, handle) {
    const boundary =
      '[data-slot="embedded-tweet-frame"],[data-testid="quoteTweet"],[role="link"]:not(a)';
    const frame = card.closest(boundary);
    for (const img of card.querySelectorAll('img[src*="/profile_images/"]')) {
      if (
        img.closest(boundary) !== frame ||
        card.querySelector('[data-testid="tweetText"],div[lang]')?.contains(img)
      )
        continue;
      if (card.matches('article') && img.closest('article') !== card) continue;
      const link = img.closest('a[href^="/"]');
      if (link && link.pathname.toLowerCase() !== '/' + handle.toLowerCase()) continue;
      if (
        !link &&
        !img.closest('[data-post-avatar],[data-testid*="Avatar"]') &&
        img.alt?.toLowerCase() !== '@' + handle.toLowerCase()
      )
        continue;
      const path = img.src.match(
        /^https:\/\/pbs\.twimg\.com\/profile_images\/(\d{1,24}\/[\w-]{1,120}\.(?:jpg|jpeg|png|webp))(?:\?.*)?$/,
      );
      if (path) return path[1];
    }
  }
  // A plain repost in Following has two articles. The outer one holds
  // the social label, the inner one owns the original author and post.
  // Do not admit arbitrary nested articles (quotes and recommendations).
  function sourceCard(article) {
    const wrapper = article.parentElement?.closest('article');
    if (!wrapper) return !!article.isConnected;
    if (
      article.parentElement !== wrapper ||
      !article.matches('article[role="none"]') ||
      !wrapper.matches('article[role="none"]') ||
      wrapper.parentElement.closest('article') ||
      wrapper.children.length !== 2 ||
      wrapper.lastElementChild !== article ||
      restrictedCards.has(wrapper) ||
      article.closest(quoteSelector) ||
      wrapper.querySelector(privateMarkers)
    )
      return false;
    const social = wrapper.firstElementChild,
      row = wrapper.parentElement;
    if (!social.id.endsWith('-social') || !row.matches('[role="article"]')) return false;
    const prefix = social.id.slice(0, -7);
    const labels = (row.getAttribute('aria-labelledby') || '').split(/\s+/);
    const stamp = article.querySelector('a[id$="-time"][href*="/status/"]');
    const body = article.querySelector('[lang] > [id$="-text"]');
    const original = row.querySelector(':scope > a[aria-hidden="true"][href*="/status/"]');
    return (
      !!stamp &&
      !!body &&
      !!original &&
      stamp.id === prefix + '-time' &&
      body.id === prefix + '-text' &&
      [social.id, stamp.id, body.id].every((id) => labels.includes(id)) &&
      stamp.closest('article') === article &&
      body.closest('article') === article &&
      original.origin === stamp.origin &&
      original.pathname === stamp.pathname
    );
  }
  function parse(article) {
    if (
      !article.isConnected ||
      !article.closest('main') ||
      !timeline() ||
      restrictedCards.has(article) ||
      !sourceCard(article) ||
      !visibleText(article) ||
      article.closest(privateMarkers) ||
      article.querySelector(privateMarkers)
    )
      return;
    // Some lists make the entire row a link to the original. Only a
    // boundary *inside* the article may represent a separate quoted post.
    const row = article.parentElement.closest(quoteSelector);
    if (
      row &&
      (!row.matches('[role="link"][data-href]') ||
        row.matches('[data-slot="embedded-tweet-frame"],[data-testid="quoteTweet"]') ||
        row.closest('article'))
    )
      return;
    const belongs = (el) => {
      if (el.closest('article') !== article) return false;
      const boundary = el.closest(quoteSelector);
      if (boundary === row) return true;
      // Some layouts give the timestamp anchor itself role=link. It is
      // still the post permalink, provided it isn't inside a quoted card.
      return (
        el.matches('time,a[id$="-time"],a[data-base-ui-tooltip-trigger]') &&
        boundary.matches(
          'a[href*="/status/"]:not([data-slot="embedded-tweet-frame"]):not([data-testid="quoteTweet"])',
        ) &&
        boundary.parentElement.closest(quoteSelector) === row
      );
    };
    const own = (selector) => Array.from(article.querySelectorAll(selector)).find(belongs);
    // A card can briefly contain both versions of its body during a remount.
    // Refuse ambiguous bodies before scheduling either preview or capture.
    const uniqueText = (selector) => {
      const bodies = Array.from(article.querySelectorAll(selector)).filter(
        (el) => belongs(el) && visibleText(el),
      );
      return bodies.length === 1 ? bodies[0] : null;
    };
    const legacy = article.matches('[data-testid="tweet"]');
    if (!legacy && !own('[data-post-avatar]')) return;
    const header = own('[data-testid="User-Name"]');
    if (legacy && !header) return;
    // A nameless author glyph could be a localized lock. Skip rather than
    // infer a public profile from an unrecognized badge or incomplete markup.
    if (
      header &&
      [...header.querySelectorAll('svg')].some(
        (svg) =>
          !svg.closest(
            '[data-testid="icon-verified"],[data-testid="icon-verified-follower"],[aria-label*="verified" i]',
          ),
      )
    )
      return;
    // Standalone posts can place the date below the body instead of in the header.
    let time = legacy ? own('[data-testid="User-Name"] time') : own('time');
    if (legacy && !time) {
      const path = location.pathname.replace(/\/$/, '').toLowerCase();
      const profile = own('[data-testid="User-Name"] a[href^="/"]:not([href*="/status/"])');
      time = own('a[href*="/status/"] time');
      if (!profile || time?.closest('a')?.pathname.toLowerCase() !== path) return;
    }
    const link =
      time?.closest('a') ||
      own('a[id$="-time"][href*="/status/"]') ||
      own('a[data-base-ui-tooltip-trigger][href*="/status/"]');
    const match = link?.href.match(
      /^https:\/\/x\.com\/([a-z0-9_]{1,15})\/status\/(\d{1,20})(?:[?#].*)?$/i,
    );
    if (!match) return;
    const [, handle, id] = match;
    if (row) {
      const wrapperPath = row.dataset.href;
      const hidden = row.querySelector(':scope > a[aria-hidden="true"][href*="/status/"]');
      if (wrapperPath !== link.pathname && wrapperPath !== link.origin + link.pathname) return;
      if (hidden && (hidden.origin !== link.origin || hidden.pathname !== link.pathname)) return;
    }
    let text, author;
    if (legacy) {
      text = uniqueText('[data-testid="tweetText"]');
      // X can mark the author's own profile anchor role=link too. The
      // enclosing header has already been checked against quote boundaries.
      author = header.querySelector('span')?.innerText;
      const profile = header.querySelector('a[href^="/"]:not([href*="/status/"])');
      if (profile && profile.pathname.toLowerCase() !== '/' + handle.toLowerCase()) return;
    } else {
      const profile = own('a[href="/' + handle + '" i] [dir="auto"]');
      if (!profile) return;
      author = profile.innerText;
      text = uniqueText('[lang] > [id$="-text"]');
      if (!text && own('[lang] > [id$="-text"]')) return;
      if (!text) {
        // Compact cards and standalone posts omit the generated text ID.
        // Require one visible body owned by this verified author and post.
        const bodies = Array.from(article.querySelectorAll('div[lang][dir="auto"]')).filter(
          (el) => belongs(el) && visibleText(el) && !el.closest('a,button,[role="button"]'),
        );
        if (bodies.length !== 1) return;
        text = bodies[0];
      }
    }
    // A quoted post can itself live inside the outer text container.
    // Keep only visible text outside embedded post boundaries.
    if (!author?.trim() || !visibleText(text)) return;
    const embedded =
      'article,[data-slot="embedded-tweet-frame"],[data-testid="tweet"],[data-testid="quoteTweet"],[role="link"]';
    let body = text.innerText.trim();
    const omitted = excluded + ',button,[role="button"]';
    if (text.querySelector(embedded + ',' + omitted)) {
      const walker = document.createTreeWalker(text, NodeFilter.SHOW_TEXT);
      const parts = [];
      while (walker.nextNode()) {
        const node = walker.currentNode,
          parent = node.parentElement;
        const boundary = parent.closest(embedded);
        const mention =
          boundary?.matches('a[role="link"]') &&
          /^\/[a-z0-9_]{1,15}$/i.test(boundary.getAttribute('href') || '') &&
          boundary.innerText.trim().toLowerCase() === '@' + boundary.pathname.slice(1).toLowerCase() &&
          boundary.parentElement.closest(embedded) === article &&
          !boundary.matches('[data-slot="embedded-tweet-frame"],[data-testid="quoteTweet"]');
        if ((boundary === article || mention) && !parent.closest(omitted) && visibleText(parent))
          parts.push(node.nodeValue);
      }
      body = parts.join('').trim();
    }
    if (!body) return;
    // Modern feed dates are relative. A Snowflake encodes creation time in its upper bits.
    let published = Date.parse(time?.dateTime);
    if (!Number.isFinite(published) && id.length >= 15)
      published = Number((BigInt(id) >> 22n) + 1288834974657n);
    if (!Number.isFinite(published) || published > Date.now() + 300000) return;
    // A status page also contains unrelated recommendations. A page URL
    // alone does not establish a reply. Only trust explicit parent metadata.
    const parent = article.getAttribute('data-in-reply-to-status-id');
    const replyTo = /^\d{1,20}$/.test(parent) && parent !== id ? parent : undefined;
    return {
      id,
      handle,
      replyTo,
      author: author || handle,
      body: body.slice(0, 30000),
      published: Math.floor(published / 1000),
    };
  }
  function targetFor(node) {
    const card = node?.closest('article');
    if (!card) return null;
    let frame = node.closest(quoteSelector);
    if (
      frame?.matches(
        'a[role="link"][href*="/photo/"]:not([data-slot="embedded-tweet-frame"]):not([data-testid="quoteTweet"])',
      )
    )
      frame = frame.parentElement.closest(quoteSelector);
    // Never let an unidentified nested article select the outer post.
    if (frame && frame.closest('article')) return frame;
    return card;
  }
  function quote(frame) {
    const outer = frame.parentElement?.closest('article');
    if (
      !outer ||
      !visible.has(outer) ||
      !timeline() ||
      restrictedCards.has(outer) ||
      !sourceCard(outer) ||
      !outer.closest('main') ||
      outer.closest(privateMarkers) ||
      outer.querySelector(privateMarkers) ||
      !visibleText(outer) ||
      !frame.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ||
      frame.closest(privateAreas)
    )
      return;
    const cards = frame.querySelectorAll('article');
    if (cards.length > 1) return;
    const card = cards[0] || frame;
    const links = [
      frame.dataset.href,
      frame.getAttribute('href'),
      ...Array.from(frame.querySelectorAll('a[href*="/status/"]'), (a) => a.getAttribute('href')),
    ].filter(Boolean);
    const ids = new Map();
    for (const url of links) {
      const m = url.match(/^(?:https:\/\/x\.com)?\/([a-z0-9_]{1,15})\/status\/(\d{1,20})(?:[?#].*)?$/i);
      if (m) ids.set(m[1].toLowerCase() + '/' + m[2], m);
    }
    if (ids.size !== 1) return;
    const [, handle, id] = [...ids.values()][0];
    const label = card.querySelector('span[dir="ltr"],[data-testid="User-Name"] a[href^="/"]');
    const identity =
      label?.getAttribute('href')?.slice(1) || label?.textContent.trim().replace(/^@/, '');
    if (identity?.toLowerCase() !== handle.toLowerCase()) return;
    const author = card.querySelector('[data-testid="User-Name"] span,div[dir="auto"]:not([lang])');
    const shown = (el) =>
      el &&
      el.closest(quoteSelector) === frame &&
      !el.closest(privateAreas) &&
      el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
    const bodies = Array.from(card.querySelectorAll('[data-testid="tweetText"],div[lang]')).filter(
      (el) => shown(el) && !el.closest('a,button,[role="button"]'),
    );
    // A tweetText node nested in a language wrapper describes one body.
    // Two sibling bodies cannot be attributed safely, even with one permalink.
    const candidates = bodies.filter(
      (el) => !bodies.some((other) => other !== el && el.contains(other)),
    );
    if (candidates.length !== 1) return;
    const text = candidates[0];
    if (
      !shown(author) ||
      text.contains(author) ||
      !author.innerText.trim() ||
      !text.innerText.trim() ||
      text.querySelector(quoteSelector + ',' + excluded)
    )
      return;
    for (const svg of card.querySelectorAll('svg')) {
      if (
        svg.compareDocumentPosition(text) & Node.DOCUMENT_POSITION_FOLLOWING &&
        !svg.closest('[data-testid="icon-verified"],[aria-label*="verified" i]')
      )
        return;
    }
    let published = Date.parse(card.querySelector('time')?.dateTime);
    if (!Number.isFinite(published) && id.length >= 15)
      published = Number((BigInt(id) >> 22n) + 1288834974657n);
    if (!Number.isFinite(published) || published > Date.now() + 300000) return;
    return {
      id,
      handle,
      author: author.innerText.trim(),
      body: text.innerText.trim().slice(0, 30000),
      published: Math.floor(published / 1000),
    };
  }
  function resolve(target) {
    if (target?.matches(quoteSelector)) return quote(target);
    if (visible.has(target)) return parse(target);
  }
  function save(post, extra = {}, token, gestureMs) {
    return api({
      action: 'capture',
      token,
      gestureMs,
      receipt: !!extra.inspected,
      post: { ...post, ...extra, seen: Math.floor(Date.now() / 1000) },
    });
  }
  function leave(article) {
    if (countdown?.article === article) cancel();
    const entry = tracked.get(article);
    if (entry) clearTimeout(entry.timer);
    tracked.delete(article);
    if (lastOpened === article) lastOpened = null;
  }
  function update(article, visible) {
    const post = visible && active && !document.hidden && parse(article);
    if (!post) {
      if (!document.hidden) contextPanel.check(article, null);
      return leave(article);
    }
    const old = tracked.get(article);
    if (old?.post.id === post.id && old.post.body === post.body) return;
    // A verified body expansion may already have started a fresh timer.
    if (countdown?.article === article && same(countdown.post, post)) {
      if (old) clearTimeout(old.timer);
    } else leave(article);
    contextPanel.check(article, post.id);
    const record = { post };
    tracked.set(article, record);
    if (!automatic) return;
    save(post).catch(() => {});
    record.timer = setTimeout(() => {
      if (
        active &&
        !document.hidden &&
        tracked.get(article) === record &&
        parse(article)?.id === post.id
      )
        save(post, { read: true }).catch(() => {});
    }, 2500);
  }
  const visible = new Set();
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        const shown =
          entry.isIntersecting && entry.intersectionRect.height > 0 && entry.intersectionRect.width > 0;
        if (shown) visible.add(entry.target);
        else visible.delete(entry.target);
        update(entry.target, shown);
      }
      // Edge contact can report isIntersecting with zero area. Also notify on entry.
    },
    { threshold: [0, 0.000001] },
  );
  const watched = new Set();
  function scan() {
    scheduled = false;
    if (!active) return;
    if (!timeline()) {
      for (const article of document.querySelectorAll(selector)) restrictedCards.add(article);
      return;
    }
    for (const article of watched)
      if (!article.isConnected) {
        contextPanel.check(article, null);
        observer.unobserve(article);
        watched.delete(article);
        visible.delete(article);
        leave(article);
      }
    for (const a of document.querySelectorAll(selector))
      if (!watched.has(a) && sourceCard(a)) {
        watched.add(a);
        observer.observe(a);
      }
    if (countdown) revalidate(countdown);
    for (const a of visible) update(a, true);
    if (inspectedQuote) contextPanel.check(inspectedQuote, resolve(inspectedQuote)?.id);
  }
  const mutations = new MutationObserver(() => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(scan);
    }
  });
  function toggle(value, all) {
    cancel();
    if (automatic !== all) {
      for (const a of tracked.keys()) leave(a);
      automatic = all;
    }
    active = value;
    if (active) {
      mutations.observe(document.documentElement, {
        childList: true,
        subtree: true,
        characterData: true,
        attributes: true,
        attributeFilter: [
          'data-testid',
          'href',
          'data-href',
          'aria-pressed',
          'datetime',
          'data-post-avatar',
          'aria-label',
          'data-protected',
          'id',
          'aria-labelledby',
          'data-icon',
          'data-slot',
          'title',
          'role',
          'inert',
          'hidden',
          'aria-hidden',
          'aria-modal',
          'contenteditable',
        ],
      });
      scan();
    } else {
      mutations.disconnect();
      observer.disconnect();
      watched.clear();
      visible.clear();
      for (const a of tracked.keys()) leave(a);
      contextPanel.close();
    }
  }
  document.addEventListener('visibilitychange', () => {
    for (const a of visible) update(a, true);
  });
  // X changes routes without a page load. End an open inspection and its
  // attention timer when moving to a private view, even if the feed DOM survives.
  const routeChanged = () => {
    clearHint();
    cancel();
    lastOpened = null;
    contextPanel.close();
    if (!active) return;
    if (!timeline()) {
      scan();
      for (const article of tracked.keys()) leave(article);
    } else scan();
  };
  window.navigation?.addEventListener('currententrychange', routeChanged);
  window.addEventListener('popstate', routeChanged);
  const PREVIEW_MS = 300;
  let countdown = null,
    lastOpened = null,
    inspectedQuote = null;
  function same(a, b) {
    return (
      !!a &&
      !!b &&
      ['id', 'handle', 'author', 'body', 'published', 'replyTo'].every((k) => a[k] === b[k])
    );
  }
  function cancel(promote = false) {
    if (!countdown) return;
    clearTimeout(countdown.timer);
    clearTimeout(countdown.previewTimer);
    if (promote !== true && countdown.sent)
      api({ action: 'cancelPreview', id: countdown.post.id, token: countdown.token }).catch(() => {});
    clearTimeout(countdown.switchTimer);
    countdown.cue.remove();
    countdown = null;
  }
  function inspect(article, hover = false) {
    if (!active || document.hidden) return cancel();
    clearHint();
    if (needsRefresh()) return true;
    const post = resolve(article);
    const token = countdown?.article === article && same(post, countdown.post) ? countdown.token : null;
    const gestureMs = hover ? countdown?.started : Date.now();
    cancel(!!token);
    if (!post) return;
    lastOpened = article;
    // Collect only on commitment. The native host waits for a successful save.
    post.photo = profilePhoto(article, post.handle);
    const opened = contextPanel.open(
      article,
      post.id,
      false,
      () => save(post, { inspected: true, keep: true }, token, gestureMs),
      () => {
        inspectedQuote = null;
      },
      hover,
      post.handle,
    );
    if (article.matches(quoteSelector)) inspectedQuote = article;
    return opened;
  }
  // Only an explicit shortcut shows a failure message. Nothing about
  // an unrecognized card is logged, saved or forwarded to the worker.
  let pointer, hint, hintTimer;
  function clearHint() {
    clearTimeout(hintTimer);
    hint?.remove();
    hint = null;
  }
  function needsRefresh() {
    if (chrome.runtime?.id) return false;
    cancel();
    contextPanel.close();
    if (!hint?.isConnected) unavailable(null, true);
    return true;
  }
  function unavailable(article, stale = false) {
    if (!active || document.hidden) return false;
    clearHint();
    hint = document.createElement('div');
    hint.setAttribute('role', 'status');
    hint.style.cssText =
      'all:initial;position:fixed;pointer-events:none;z-index:2147483646;bottom:24px;left:50%;transform:translateX(-50%);width:max-content;max-width:85vw;box-sizing:border-box;padding:10px 15px;border-radius:12px;background:#28213f;color:white;box-shadow:0 2px 9px #11193633;font:500 14px/20px system-ui';
    hint.textContent = stale
      ? 'Flint updated. Refresh this tab to resume saving.'
      : !timeline()
        ? 'Flint is unavailable on this page. Open a public post to inspect it.'
        : !article
          ? 'Move the pointer over a post’s text and press Option + X.'
          : 'Flint couldn’t verify this post. Try opening the original post.';
    document.body.append(hint);
    hintTimer = setTimeout(clearHint, 3500);
    return true;
  }
  contextPanel.shortcut(
    (article) => inspect(article),
    (fallback) => {
      if (pointer) return targetFor(document.elementFromPoint(pointer.x, pointer.y));
      return targetFor(fallback);
    },
    unavailable,
  );
  const controls = 'button,a,input,textarea,select,video,[contenteditable=true],[role=button]';
  // X puts a transparent "View media" anchor over photos. Only accept
  // the photo of the exact source under the pointer, never a link in its text.
  function hoverable(hit, article, post) {
    const control = hit.closest(controls);
    if (!control || control === article) return true;
    if (
      !control.matches('a[href*="/photo/"]') ||
      control.origin !== 'https://x.com' ||
      control.closest(privateAreas + ', [data-testid="tweetText"],div[lang]') ||
      control.parentElement.closest(controls)
    )
      return false;
    const photo = control.pathname.match(/^\/([a-z0-9_]{1,15})\/status\/(\d{1,20})\/photo\/[1-4]\/?$/i);
    return (
      !!photo &&
      photo[2] === post.id &&
      photo[1].toLowerCase() === post.handle.toLowerCase() &&
      !!control.parentElement.querySelector('img')
    );
  }
  // Require physical motion. Scrolling beneath a parked cursor never starts a timer.
  document.addEventListener(
    'pointermove',
    (e) => {
      if (!e.isTrusted || e.pointerType !== 'mouse' || !active) return;
      pointer = { x: e.clientX, y: e.clientY };
      const article = targetFor(e.target);
      if (article && needsRefresh()) return;
      if (article !== lastOpened) lastOpened = null;
      if (
        !article ||
        e.buttons ||
        document.hidden ||
        !document.hasFocus() ||
        contextPanel.reviewing() ||
        article === lastOpened ||
        document.activeElement?.closest('input,textarea,select,[contenteditable=true],[role=textbox]')
      )
        return cancel();
      if (countdown?.article === article) {
        if (!hoverable(e.target, article, countdown.post)) return cancel();
        countdown.x = e.clientX;
        countdown.y = e.clientY;
        return;
      }
      cancel();
      const post = resolve(article);
      if (!post || !hoverable(e.target, article, post)) return;
      startCountdown(article, post, e.clientX, e.clientY);
    },
    true,
  );
  function revalidate(task) {
    if (task !== countdown) return false;
    if (
      needsRefresh() ||
      !active ||
      document.hidden ||
      !document.hasFocus() ||
      task.path !== location.pathname ||
      !getSelection().isCollapsed ||
      contextPanel.reviewing()
    ) {
      cancel();
      return false;
    }
    const { article, post, x, y } = task;
    const hit = document.elementFromPoint(x, y);
    const fresh = hit && targetFor(hit) === article && hoverable(hit, article, post) && resolve(article);
    if (same(fresh, post)) return true;
    cancel();
    // Never transfer a gesture to another card, quote, author or permalink.
    if (fresh && fresh.body !== post.body && same({ ...fresh, body: post.body }, post))
      startCountdown(article, fresh, x, y);
    return false;
  }
  function startCountdown(article, post, x, y) {
    clearHint();
    const task = (countdown = {
      article,
      post,
      started: Date.now(),
      token: crypto.randomUUID(),
      path: location.pathname,
      x,
      y,
    });
    task.cue = hoverCue(post.handle, task);
    // Let the pointer cross a neighbour on the way to the panel. Once it
    // settles, don't leave another author's findings beside the new target.
    task.switchTimer = setTimeout(() => contextPanel.moveTo(article), 180);
    task.previewTimer = setTimeout(() => {
      if (!revalidate(task)) return;
      if (automatic) return;
      task.sent = true;
      api({
        action: 'preview',
        token: task.token,
        id: post.id,
        post: { ...post, seen: Math.floor(Date.now() / 1000) },
      }).catch(() => {});
    }, PREVIEW_MS);
    task.timer = setTimeout(() => {
      if (!revalidate(task)) return;
      inspect(article, true);
    }, HOVER_MS);
  }
  document.addEventListener(
    'pointerout',
    (e) => {
      if (!e.relatedTarget) pointer = null;
      if (countdown && !countdown.article.contains(e.relatedTarget)) cancel();
      if (lastOpened && !lastOpened.contains(e.relatedTarget)) lastOpened = null;
    },
    true,
  );
  document.addEventListener(
    'keydown',
    (e) => {
      if (e.key === 'Escape') clearHint();
      if (e.key === 'Escape' && countdown) lastOpened = countdown.article;
      cancel();
    },
    true,
  );
  for (const name of ['scroll', 'wheel', 'pointerdown', 'pointercancel', 'visibilitychange'])
    document.addEventListener(name, cancel, true);
  window.addEventListener(
    'scroll',
    () => {
      if (!pointer) return;
      const next = targetFor(document.elementFromPoint(pointer.x, pointer.y));
      if (next) contextPanel.moveTo(next, true);
    },
    { passive: true },
  );
  window.addEventListener('blur', cancel);
  window.addEventListener('pagehide', cancel);

  // A worker can miss the first request. Keep capture off until settings arrive.
  const retryDelays = [350, 1000, 3000];
  let modeKnown = false,
    generation = 0,
    retryTimer;

  function applyMode(mode) {
    clearTimeout(retryTimer);
    generation++; // A late startup reply must never undo a newer pause.
    modeKnown = true;
    toggle(mode.active, mode.automatic === true);
  }
  chrome.runtime.onMessage.addListener((msg) => {
    if (typeof msg.active === 'boolean') applyMode(msg);
  });

  async function loadMode(attempt = 0) {
    if (modeKnown || !chrome.runtime?.id) return;
    clearTimeout(retryTimer);
    const request = ++generation;
    // Schedule before awaiting so a missing reply also gets a retry.
    if (attempt < retryDelays.length)
      retryTimer = setTimeout(() => loadMode(attempt + 1), retryDelays[attempt]);
    const mode = await api({ action: 'captureMode' }).catch(() => null);
    if (request === generation && typeof mode?.active === 'boolean') applyMode(mode);
  }
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && !modeKnown) loadMode();
  });
  window.addEventListener('pageshow', (event) => {
    if (!event.persisted) return;
    // Settings can change while the tab is in the back/forward cache.
    toggle(false, false);
    modeKnown = false;
    loadMode();
  });
  loadMode();
})();
