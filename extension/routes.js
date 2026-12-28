// Shared by the X content script and service worker. Page eligibility
// is separate from verifying each visible post's author and permalink.
function supportsXPosts(path) {
  if (
    /^\/(messages|chat|settings|compose|notifications|account|login|logout|privacy|intent)(?:\/|$)/i.test(
      path,
    )
  )
    return false;
  if (/^\/i(?:\/|$)/i.test(path))
    return /^\/i\/(?:bookmarks|(?:lists|trending|events|topics|status)\/\d{1,20})\/?$/i.test(path);
  if (/^\/explore\/tabs\/[a-z0-9_-]+\/?$/i.test(path)) return true;
  return /^\/(?:[a-z0-9_]{1,15}(?:\/(?:status\/\d{1,20}(?:\/quotes)?|with_replies|media|highlights|likes))?\/?)?$/i.test(
    path,
  );
}
