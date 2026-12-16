// The only place that talks to the server. Pages never fetch it themselves, so their CORS and
// CSP rules do not matter, and a page cannot tell which server is used.

import { isSiteOn, normalizeServer, readState } from "./lib/settings.js";

const MAX_TEXT = 2000;
const TIMEOUT_MS = 4000;
const PATHS = { correct: "/api/correct", suggest: "/api/suggest" };
// The strip shows three items; the rest of the settings are the server's defaults.
const REQUEST_SETTINGS = { correct: {}, suggest: { count: 3 } };

// One suggestion request per tab: a newer one cancels the older one.
const pending = new Map();

async function loadState() {
  return readState(await chrome.storage.local.get(null));
}

async function ask(kind, text, sender) {
  const state = await loadState();
  // The content script checks this too; a page that was turned off must not get answers.
  if (!isSiteOn(state, sender.origin)) return { ok: false, error: "off" };
  const key = `${sender.tab?.id}:${sender.frameId}`;
  if (kind === "suggest") pending.get(key)?.abort();
  const controller = new AbortController();
  if (kind === "suggest") pending.set(key, controller);
  const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(TIMEOUT_MS)]);
  try {
    const response = await fetch(state.server + PATHS[kind], {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, settings: REQUEST_SETTINGS[kind] }),
      credentials: "omit",
      cache: "no-store",
      signal,
    });
    if (!response.ok) return { ok: false, error: `http_${response.status}` };
    return { ok: true, data: await response.json() };
  } catch (error) {
    // Never log the text; the error name is enough to tell a timeout from a dead server.
    if (error.name !== "AbortError") console.warn("shala-qazaq: request failed:", error.name);
    return { ok: false, error: error.name === "AbortError" ? "aborted" : "unreachable" };
  } finally {
    if (pending.get(key) === controller) pending.delete(key);
  }
}

async function checkHealth(address) {
  const server = normalizeServer(address);
  if (!server) return { ok: false, error: "bad_address" };
  try {
    const response = await fetch(`${server}/api/health`, {
      credentials: "omit",
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!response.ok) return { ok: false, error: `http_${response.status}` };
    const data = await response.json();
    return { ok: data.ok === true };
  } catch (error) {
    console.warn("shala-qazaq: health check failed:", error.name);
    return { ok: false, error: "unreachable" };
  }
}

function isValidAsk(message) {
  return (
    Object.hasOwn(PATHS, message.kind) &&
    typeof message.text === "string" &&
    message.text.length > 0 &&
    message.text.length <= MAX_TEXT
  );
}

// The first install opens a short guide; updates stay quiet.
chrome.runtime.onInstalled.addListener(({ reason }) => {
  if (reason !== chrome.runtime.OnInstalledReason.INSTALL) return;
  chrome.tabs.create({ url: chrome.runtime.getURL("welcome.html") }).catch((error) => {
    console.warn("shala-qazaq: welcome page:", error.name);
  });
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id !== chrome.runtime.id || !message || typeof message !== "object") return false;
  let job = null;
  if (message.type === "ask" && sender.tab && isValidAsk(message)) {
    job = ask(message.kind, message.text, sender);
  } else if (message.type === "health" && sender.url?.startsWith(chrome.runtime.getURL(""))) {
    // Only the popup asks this; content scripts have no use for it.
    job = checkHealth(message.server);
  }
  if (!job) return false;
  job.then(sendResponse, (error) => {
    console.warn("shala-qazaq: message failed:", error.name);
    sendResponse({ ok: false, error: "failed" });
  });
  return true;
});
