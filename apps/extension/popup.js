import {
  DEFAULT_SERVER,
  isSiteOn,
  isWebOrigin,
  normalizeServer,
  permissionFor,
  readState,
  sitePattern,
  turnedOnSites,
} from "./lib/settings.js";
import { applyTexts, listenForLanguage, loadLanguage, markLanguage } from "./lib/i18n.js";
import { POPUP_TEXTS } from "./lib/popup-texts.js";

const site = document.querySelector("#site");
const siteNote = document.querySelector("#site-note");
const paused = document.querySelector("#paused");
const fixOnSpace = document.querySelector("#fix-on-space");
const badge = document.querySelector("#state");
const form = document.querySelector("#server-form");
const server = document.querySelector("#server");
const status = document.querySelector("#server-status");
const more = document.querySelector("#more");

let state = readState({});
let origin = null;
let texts = POPUP_TEXTS.en;
let lastStatus = null; // [key, kind]: redrawn when the language changes

async function load() {
  state = readState(await chrome.storage.local.get(null));
}

async function save(changes) {
  await chrome.storage.local.set(changes);
  await load();
  render();
}

// The site of the page in the current tab, or null when the extension cannot work there.
// The popup sees its address thanks to `activeTab`.
async function currentOrigin() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  let url;
  try {
    url = new URL(tab?.url ?? "");
  } catch {
    return null;
  }
  if (!isWebOrigin(url.origin)) return null;
  return (await canRunOn(tab.id)) ? url.origin : null;
}

// Chrome keeps every extension off some web pages too: its own store, for one. Rather than keep a
// list, the popup asks Chrome: `activeTab` lets it run a script in this tab, and this one does
// nothing at all. A refusal is the answer, not a failure.
async function canRunOn(tabId) {
  try {
    await chrome.scripting.executeScript({ target: { tabId }, func: () => true });
    return true;
  } catch {
    return false;
  }
}

function render() {
  site.disabled = origin === null;
  site.checked = origin !== null && state.sites[origin] === true;
  siteNote.textContent = origin ? new URL(origin).host : texts.siteUnavailable;
  paused.checked = state.paused;
  fixOnSpace.checked = state.fixOnSpace;
  const on = origin !== null && isSiteOn(state, origin);
  badge.textContent = state.paused ? texts.statePaused : on ? texts.stateOn : texts.stateOff;
  badge.dataset.on = on;
}

// `key` names a text in POPUP_TEXTS; `extra` is added after it as is (an error message).
function showStatus(key, kind, extra = "") {
  lastStatus = [key, kind, extra];
  status.textContent = extra ? `${texts[key]} ${extra}` : texts[key];
  status.dataset.kind = kind;
  // The server settings stay folded away unless something is wrong with them.
  if (kind === "error") more.open = true;
}

async function check() {
  showStatus("checking", "wait");
  const answer = await chrome.runtime.sendMessage({ type: "health", server: state.server });
  if (!answer?.ok) {
    showStatus("notAnswering", "error");
  } else {
    showStatus("connected", "ok");
  }
}

function showLanguage(lang) {
  texts = POPUP_TEXTS[lang];
  applyTexts(document, texts);
  markLanguage(document, lang);
  document.querySelector(".languages").setAttribute("aria-label", texts.languages);
  render();
  if (lastStatus) showStatus(...lastStatus);
}

async function turnSite(on) {
  const sites = { ...state.sites };
  if (on) sites[origin] = true;
  else delete sites[origin];
  await chrome.storage.local.remove("pendingSite");
  await save({ sites });
}

// Access to a site is asked for when it is turned on and given back when it is turned off,
// so the extension can read only the sites the writer chose.
async function releaseSite() {
  const pattern = sitePattern(origin);
  const required = chrome.runtime.getManifest().host_permissions ?? [];
  // The server's own permission stays, or the extension could no longer reach it. So does a
  // pattern another site still uses (the same host on another port).
  if (required.includes(pattern) || permissionFor(state.server) === pattern) return;
  if (turnedOnSites(state.sites).some((other) => sitePattern(other) === pattern)) return;
  await chrome.permissions.remove({ origins: [pattern] });
}

site.addEventListener("change", () => {
  const fail = (error) => {
    render();
    showStatus("errorPrefix", "error", error.message);
  };
  if (!site.checked) {
    turnSite(false).then(releaseSite).catch(fail);
    return;
  }
  // Chrome shows its prompt only right after a click, so it is asked first. The popup may close
  // behind the prompt; background.js then finishes from `pendingSite`.
  chrome.storage.local.set({ pendingSite: origin });
  chrome.permissions
    .request({ origins: [sitePattern(origin)] })
    .then((granted) => (granted ? turnSite(true) : chrome.storage.local.remove("pendingSite")))
    .then(render)
    .catch(fail);
});

paused.addEventListener("change", () => save({ paused: paused.checked }));
fixOnSpace.addEventListener("change", () => save({ fixOnSpace: fixOnSpace.checked }));

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const address = normalizeServer(server.value);
  if (!address) {
    return showStatus("badAddress", "error");
  }
  // Asked first: Chrome shows the prompt only right after a click.
  const permission = permissionFor(address);
  if (permission && !(await chrome.permissions.request({ origins: [permission] }))) {
    return showStatus("noPermission", "error");
  }
  server.value = address;
  await save({ server: address });
  await check();
});

document.querySelector("#reset").addEventListener("click", async () => {
  server.value = DEFAULT_SERVER;
  await save({ server: DEFAULT_SERVER });
  await check();
});

async function init() {
  let lang;
  [origin, lang] = await Promise.all([currentOrigin(), loadLanguage(), load()]);
  server.value = state.server;
  showLanguage(lang);
  listenForLanguage(document, showLanguage);
  document.body.dataset.ready = "";
  await check();
}

init().catch((error) => {
  document.body.dataset.ready = "";
  showStatus("errorPrefix", "error", error.message);
});
