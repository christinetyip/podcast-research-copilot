function createReplay(rows, feed, synthetic = false) {
  const frame = document.getElementById('timeline');
  let feedOffset = 0;
  history.scrollRestoration = 'manual';
  const byId = new Map(rows.map((p) => [p.id, p]));
  // Start with the earlier evidence. First inspection adds a recorded contribution.
  const openings = rows
    .slice(1)
    .filter((p) => p.editorial.action === 'creates')
    .sort((a, b) => a.published - b.published);
  // Leave two new ideas and the correction for the reader to discover.
  const initialCount = synthetic ? openings.length - 2 : Math.floor(openings.length / 2);
  const saved = new Set(
    openings
      .filter(
        (p, i) =>
          i < initialCount || rows.some((q) => q !== p && q.pitchId === p.pitchId),
      )
      .map((p) => p.id),
  );
  // A correction gets its own checklist. Progress lasts until the page reloads.
  const completed = new Set();
  document.getElementById('dash').addEventListener('change', ({ target }) => {
    const key = target.dataset.prep;
    if (!key) return;
    if (target.checked) completed.add(key);
    else completed.delete(key);
  });
  const edits = new Map(),
    outline = new Map();
  const clock = Math.max(...rows.map((p) => p.published));
  const ordered = () => rows.filter((p) => saved.has(p.id)).sort((a, b) => b.published - a.published);
  const lower = (text) => (text || '').toLowerCase();
  const names = (posts) => [...new Set(posts.flatMap((p) => p.tools))];
  function people(posts) {
    const unique = new Map();
    for (const p of posts) if (!unique.has(lower(p.handle))) unique.set(lower(p.handle), p);
    return [...unique.values()];
  }
  function pitch(id) {
    const posts = ordered().filter((p) => p.pitchId === id);
    if (!posts.length) return null;
    const lead = posts.find((p) => p.editorial.action === 'creates')?.editorial || posts[0].editorial;
    const current = posts[0].editorial;
    const contributors = people([...posts].sort((a, b) => b.weight - a.weight));
    const episode = posts.find((p) => p.editorial.episode)?.editorial.episode;
    const experiment = current.experiment || lead.experiment;
    const challenge = posts.some((p) => p.editorial.action === 'challenges');
    const concrete = posts.some(
      (p) => p.kind === 'firsthand' && /\b\d+[.\d]*(?:%|x|×|ms|s|GB)?\b/.test(p.finding),
    );
    const score =
      Math.max(...posts.map((p) => p.weight)) +
      (experiment ? 3 : 0) +
      (challenge ? 3 : 0) +
      Math.min(3, people(posts.filter((p) => p.kind !== 'repeat')).length) +
      Number(concrete) +
      Number(!!(episode && experiment));
    return {
      id,
      posts,
      contributors,
      authors: contributors.length,
      count: posts.length,
      tools: names(posts).slice(0, 6),
      updated: posts[0].published,
      question: lead.question,
      // Prep follows the most recent saved report, including any correction.
      hostNotes: posts[0].hostNotes,
      category: lead.category,
      secondary: lead.secondary,
      addition: current.addition,
      experiment,
      episode,
      score,
      readyForReview: challenge || !!(experiment && (contributors.length > 1 || concrete)),
      outline: outline.get(id),
      ...edits.get(id),
    };
  }
  function panel(post, tool) {
    const p = pitch(post.pitchId);
    function discussion(name) {
      const matches = ordered().filter(
        (q) =>
          lower(q.handle) !== lower(post.handle) &&
          q.published >= clock - 48 * 3600 &&
          q.tools.some((t) => lower(name) === lower(t)),
      );
      const tier = (p) =>
        ({ correction: 0, firsthand: 1, repeat: 5, prediction: 4, announcement: 4 })[p.kind] ??
        (p.caveat ? 2 : 3);
      const others = people(matches.sort((a, b) => tier(a) - tier(b)));
      return { mentionTool: name, others, authors: others.length, count: matches.length };
    }
    const best = tool
      ? discussion(tool)
      : post.tools.map(discussion).sort((a, b) => b.authors - a.authors || b.count - a.count)[0] ||
        discussion('');
    return { post, pitch: p?.dismissed ? null : p, toolRevision: 'replay', ...best };
  }
  function edit(r) {
    const { id, op } = r,
      entry = outline.get(id);
    const change = (patch) => edits.set(id, { ...edits.get(id), ...patch });
    if (op === 'add' && !entry) outline.set(id, { position: outline.size, text: '', question: '' });
    if (op === 'remove') outline.delete(id);
    if (op === 'notes') entry.text = r.text;
    if (op === 'segment') entry.question = r.question;
    if (op === 'ack') entry.changed = false;
    if (op === 'dismiss' || op === 'restore') change({ dismissed: op === 'dismiss' });
    if (op === 'edit') change({ question: r.question, category: r.category });
    if (op === 'up' || op === 'down') {
      const peer = [...outline.values()].find(
        (p) => p.position === entry.position + (op === 'up' ? -1 : 1),
      );
      if (peer) [peer.position, entry.position] = [entry.position, peer.position];
    }
    [...outline.values()].sort((a, b) => a.position - b.position).forEach((p, i) => (p.position = i));
    return true;
  }
  const dashboard = document.querySelectorAll('body > :is(header,main,footer,.strip)');
  function showFeed() {
    dashboard.forEach((node) => (node.inert = true));
    document.body.style.overflow = 'hidden';
    frame.hidden = false;
    frame.contentWindow.focus();
    frame.contentWindow.scrollTo(0, feedOffset);
    frame.contentWindow.dispatchEvent(new Event('resumefeed'));
  }
  async function api(r) {
    const post = byId.get(r.id);
    switch (r.action) {
      case 'samples':
        return { posts: rows, mode: 'recorded' };
      case 'seed':
        if (!saved.has(r.id)) {
          saved.add(r.id);
          const segment = outline.get(post.pitchId);
          if (segment) segment.changed = true;
        }
        return true;
      case 'panel':
        return panel(post, r.tool);
      case 'get':
        return post;
      case 'portraits':
        return Object.fromEntries(r.ids.map((id) => [id, byId.get(id)?.thumbnail]));
      case 'open':
        return navigate(
          r.pitch
            ? { pitch: r.pitch }
            : r.tool
              ? { saved: true, tool: r.tool }
              : r.id
                ? { id: r.id }
                : {},
        );
      case 'overview': {
        const pitches = [...new Set(ordered().map((p) => p.pitchId))]
          .map(pitch)
          .sort(
            (a, b) => b.readyForReview - a.readyForReview || b.score - a.score || b.updated - a.updated,
          );
        return {
          total: saved.size,
          analyzed: saved.size,
          pitches,
          enabled: false,
          launcherConfigured: false,
        };
      }
      case 'pitch':
        return pitch(r.id);
      case 'pitchEdit':
        return edit(r);
      case 'addInspectedTool': {
        const name = r.mention.trim();
        if (!name || !lower(post.body).includes(lower(name))) return { invalid: true };
        const tool = r.label.trim() || name;
        if (post.tools.some((t) => lower(t) === lower(tool))) return { duplicate: true };
        post.tools.push(tool);
        return { saved: true, tool };
      }
      case 'search': {
        const found = ordered().filter((p) => {
          if (r.hours && p.published < clock - r.hours * 3600) return false;
          if (r.tool && !p.tools.some((t) => lower(t) === lower(r.tool))) return false;
          if (r.author && lower(r.author) !== lower(p.handle)) return false;
          const text = lower(
            [
              p.body,
              p.author,
              p.handle,
              ...p.tools,
              p.editorial.addition,
              pitch(p.pitchId)?.question,
            ].join(' '),
          );
          return (
            !r.q ||
            (r.originalOnly
              ? lower(p.body).includes(lower(r.q))
              : lower(r.q)
                  .split(/\s+/)
                  .every((w) => text.includes(w)))
          );
        });
        return { total: found.length, posts: found.slice(r.offset, r.offset + r.limit) };
      }
      default:
        throw Error('This action needs the installed extension.');
    }
  }
  frame.addEventListener('load', () => {
    if (!frame.hidden) frame.contentWindow.focus();
  });
  frame.srcdoc = feed;
  dashboard.forEach((node) => (node.inert = true));
  document.body.style.overflow = 'hidden';
  return {
    api,
    clock,
    synthetic,
    isSaved: (id) => saved.has(id),
    isDone: (key) => completed.has(key),
    showFeed,
    showDashboard() {
      if (!frame.hidden) feedOffset = frame.contentWindow.scrollY;
      frame.contentWindow.dispatchEvent(new Event('suspendfeed'));
      frame.hidden = true;
      document.body.style.overflow = '';
      dashboard.forEach((node) => (node.inert = false));
    },
  };
}
