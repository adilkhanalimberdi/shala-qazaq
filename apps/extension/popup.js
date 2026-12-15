import {
  DEFAULT_SERVER,
  isSiteOn,
  isWebOrigin,
  normalizeServer,
  permissionFor,
  readState,
} from "./lib/settings.js";

const site = document.querySelector("#site");
const siteNote = document.querySelector("#site-note");
const paused = document.querySelector("#paused");
const fixOnSpace = document.querySelector("#fix-on-space");
const badge = document.querySelector("#state");
const form = document.querySelector("#server-form");
const server = document.querySelector("#server");
const status = document.querySelector("#server-status");

let state = readState({});
let origin = null;

async function load() {
  state = readState(await chrome.storage.local.get(null));
}

async function save(changes) {
  await chrome.storage.local.set(changes);
  await load();
  render();
}

// The page in the current tab. The popup sees its address thanks to `activeTab`.
async function currentOrigin() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  try {
    const url = new URL(tab?.url ?? "");
    return isWebOrigin(url.origin) ? url.origin : null;
  } catch {
    return null;
  }
}

function render() {
  site.disabled = origin === null;
  site.checked = origin !== null && state.sites[origin] === true;
  siteNote.textContent = origin ? new URL(origin).host : "Здесь расширение не работает.";
  paused.checked = state.paused;
  fixOnSpace.checked = state.fixOnSpace;
  const on = origin !== null && isSiteOn(state, origin);
  badge.textContent = state.paused ? "пауза" : on ? "работает" : "выключено";
  badge.dataset.on = on;
}

function showStatus(text, kind) {
  status.textContent = text;
  status.dataset.kind = kind;
}

async function check() {
  showStatus("Проверяю…", "wait");
  const answer = await chrome.runtime.sendMessage({ type: "health", server: state.server });
  if (!answer?.ok) {
    showStatus("Не отвечает. Сервер запущен?", "error");
  } else if (answer.public) {
    showStatus("Подключено. Публичная модель, без чатов.", "ok");
  } else if (answer.shared) {
    showStatus("Подключено. Общая модель: частые слова чатов, без имён.", "ok");
  } else {
    showStatus("Подключено.", "ok");
  }
}

site.addEventListener("change", () => {
  const sites = { ...state.sites };
  if (site.checked) sites[origin] = true;
  else delete sites[origin];
  save({ sites });
});

paused.addEventListener("change", () => save({ paused: paused.checked }));
fixOnSpace.addEventListener("change", () => save({ fixOnSpace: fixOnSpace.checked }));

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const address = normalizeServer(server.value);
  if (!address) {
    return showStatus("Нужен адрес вида https://shala.alimberdi.tech или http://127.0.0.1:8765", "error");
  }
  // Asked first: Chrome shows the prompt only right after a click.
  const permission = permissionFor(address);
  if (permission && !(await chrome.permissions.request({ origins: [permission] }))) {
    return showStatus("Без разрешения расширение не может обращаться к этому серверу.", "error");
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
  [origin] = await Promise.all([currentOrigin(), load()]);
  server.value = state.server;
  render();
  await check();
}

init().catch((error) => showStatus(`Ошибка: ${error.message}`, "error"));
