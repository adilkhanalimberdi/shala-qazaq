// The only place that talks to the server. Pages never fetch it themselves, so their CORS and
// CSP rules do not matter, and a page cannot tell which server is used.
// It also keeps the page script on exactly the sites the writer turned on and allowed.

import {
  isSiteOn,
  normalizeServer,
  originOfPattern,
  readState,
  sitePattern,
  turnedOnSites,
} from "./lib/settings.js";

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

const SCRIPT_ID = "sites";
// Syncs run one after another, so two quick changes cannot register the script twice.
let syncing = Promise.resolve();

function report(what) {
  return (error) => console.warn(`shala-qazaq: ${what}:`, error.name, error.message);
}

/**
 * Register the page script for every site that is turned on and still allowed, and start it
 * at once in the open tabs of `wake` sites. A site whose permission is gone is turned off.
 */
function syncSites(wake = []) {
  syncing = syncing.then(() => doSyncSites(wake)).catch(report("sites"));
  return syncing;
}

async function doSyncSites(wake) {
  const { sites } = readState(await chrome.storage.local.get("sites"));
  const allowed = [];
  for (const origin of turnedOnSites(sites)) {
    if (await chrome.permissions.contains({ origins: [sitePattern(origin)] })) allowed.push(origin);
  }
  const lost = turnedOnSites(sites).filter((origin) => !allowed.includes(origin));
  if (lost.length) {
    const kept = { ...sites };
    for (const origin of lost) delete kept[origin];
    await chrome.storage.local.set({ sites: kept });
  }

  const script = {
    id: SCRIPT_ID,
    js: ["content.js"],
    runAt: "document_idle",
    // Two sites on one host (other ports) share a pattern.
    matches: [...new Set(allowed.map(sitePattern))],
  };
  const [registered] = await chrome.scripting.getRegisteredContentScripts({ ids: [SCRIPT_ID] });
  if (!allowed.length) {
    if (registered) await chrome.scripting.unregisterContentScripts({ ids: [SCRIPT_ID] });
  } else if (registered) {
    await chrome.scripting.updateContentScripts([script]);
  } else {
    await chrome.scripting.registerContentScripts([script]);
  }

  // Pages that were already open: the script guards itself against running twice.
  for (const origin of wake.filter((site) => allowed.includes(site))) {
    for (const tab of await chrome.tabs.query({ url: sitePattern(origin) })) {
      await chrome.scripting
        .executeScript({ target: { tabId: tab.id }, files: ["content.js"] })
        .catch(report("start in an open tab"));
    }
  }
}

// The popup may close while Chrome shows its prompt; then this finishes turning the site on.
async function finishPendingSite(origins) {
  const { pendingSite } = await chrome.storage.local.get("pendingSite");
  if (!pendingSite || !origins.includes(sitePattern(pendingSite))) return;
  const { sites } = readState(await chrome.storage.local.get("sites"));
  await chrome.storage.local.set({ sites: { ...sites, [pendingSite]: true } });
  await chrome.storage.local.remove("pendingSite");
}

chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== "local" || !changes.sites) return;
  const before = turnedOnSites(changes.sites.oldValue);
  syncSites(turnedOnSites(changes.sites.newValue).filter((origin) => !before.includes(origin)));
});

chrome.permissions.onAdded.addListener(({ origins = [] }) => {
  finishPendingSite(origins).catch(report("turn on"));
});

// Access taken away in Chrome's own settings turns the site off too.
chrome.permissions.onRemoved.addListener(({ origins = [] }) => {
  if (origins.some((pattern) => originOfPattern(pattern))) syncSites();
});

chrome.runtime.onStartup.addListener(() => syncSites());

// The first install opens a short guide; updates stay quiet.
chrome.runtime.onInstalled.addListener(({ reason }) => {
  syncSites();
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
