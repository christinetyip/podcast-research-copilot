// Shared by the extension tab and the isolated X content script.
async function api(request) {
  const reply = await chrome.runtime.sendMessage(request);
  if (!reply || reply.error) throw Error(reply?.error || 'No response from the extension.');
  return reply.value;
}
