"use strict";

const GROUPS = [
  ["Автозамена", [
    ["autocorrect", "Менять слова сами", "Главный выключатель. Без него текст остаётся как напечатан."],
    ["accept_on_space", "Заменять по пробелу", "Выключи, и менять слова будет только Tab."],
    ["restore_letters", "Возвращать казахские буквы", "калай → қалай"],
    ["complete_partial", "Доделывать частично набранные", "адемі → әдемі"],
    ["fix_typos", "Исправлять опечатки", "Только когда одно слово явно ближе остальных."],
    ["one_edit_fix", "Смелее с опечатками", "Незнакомое слово меняет на подсказку, если разница в одну букву. Чаще портит редкие слова."],
    ["use_context", "Смотреть на соседние слова", "После русских слов меньше меняет на казахские."],
    ["guess_letters", "Угадывать буквы в незнакомых словах", "Смелее, но чаще ошибается."],
    ["replace_slang", "Раскрывать сокращения самой", "крч → короче. Обычно только предлагает."],
    ["protect_names", "Не трогать слова с большой буквы", "Скорее всего это имя."],
    ["protect_caps", "Не трогать СЛОВА КАПСОМ", ""],
    ["backspace_undo", "Backspace отменяет замену", "Как на телефоне."],
  ]],
  ["Подсказки", [
    ["suggest_fixes", "Предлагать исправления", ""],
    ["complete_word", "Дописывать слово", "кал → қалай"],
    ["next_word", "Подсказывать следующее слово", ""],
    ["use_language_model", "Порядок по соседним словам", "n-граммы выбирают, что показать первым."],
  ]],
];
const RANGE_TAB = "Тонко";
const ABOUT_TAB = "О модели";

// Numbers from research/final (the real test, run once) and research/autocorrect (dev).
const ABOUT = [
  ["Что делает", "Возвращает казахские буквы (калай → қалай), исправляет опечатки, дописывает " +
    "слово и подсказывает следующее. Сленг не трогает, только предлагает полную форму."],
  ["Как", "Частоты слов, n-граммы до трёх слов, поиск похожих слов по буквенным " +
    "n-граммам (TF-IDF) и взвешенное расстояние Левенштейна. Без нейросетей."],
  ["Насколько точно", "Проверка на 1 379 словах из чата, который программа не видела: после " +
    "автозамены верны 92.0% слов (без неё 91.8%, почти все слова и так правильные). Правильная " +
    "форма первая в 38.9% случаев и в первой тройке в 42.5%, правильных слов меняет 2.0%. На " +
    "346 словах dev, где больше казахских букв: 93.6% и 97.0%."],
  ["Что видит программа", "Только текст до курсора. Ничего не сохраняет и не пишет в журнал."],
];
// Shown instead of the accuracy above when the server runs the model built without chats.
// What the page says when the server runs a model other than the full one (`/api/health`).
const MODEL_KINDS = {
  public: ["публичная модель", ["Насколько точно", "Это публичная версия: она учится только " +
    "на открытых текстах (Википедия, новости), без чатов. На 346 словах dev верны 81.2% слов, " +
    "правильная форма первая в 86.8% случаев и в первой тройке в 91.9%. Опечатки из чатов " +
    "знает хуже."]],
  shared: ["общая модель", ["Насколько точно", "Эта версия учится на открытых текстах и на " +
    "общем языке наших чатов: только слова и сочетания, которые встречаются хотя бы в 5 " +
    "сообщениях из двух чатов и больше, без имён и без самих сообщений. На 346 словах dev " +
    "верны 81.8% слов, правильная форма первая в 93.6% случаев и в первой тройке в 96.2%, " +
    "правильные слова портятся в 1.1% случаев. Полная модель: 82.4%, 93.6%, 97.0%, 1.1%."]],
};

const RANGES = [
  ["margin", "Осторожность с буквами", "Чем больше, тем увереннее должна быть, чтобы менять.", 0, 4, 0.5],
  ["typo_reach", "Смелость с опечатками", "Чем больше, тем дальше слово от набранного она готова заменить.", 0, 2, 0.1],
  ["count", "Сколько подсказок", "", 1, 8, 1],
];

const DEFAULTS = {
  autocorrect: true, accept_on_space: true, restore_letters: true, complete_partial: true, fix_typos: true,
  use_context: true, guess_letters: false, replace_slang: false, protect_names: true,
  protect_caps: true, backspace_undo: true, one_edit_fix: false, suggest_fixes: true, complete_word: true,
  next_word: true, use_language_model: true, margin: 1, typo_reach: 0.6, count: 3,
};

const PRESETS = {
  "Как в телефоне": {},
  "Только подсказки": { autocorrect: false },
  "Смелая": { guess_letters: true, replace_slang: true, one_edit_fix: true, margin: 0, typo_reach: 1.2 },
  "Всё выключено": {
    autocorrect: false, suggest_fixes: false, complete_word: false, next_word: false,
  },
};

// Switches that do nothing while autocorrect itself is off.
const NEEDS_AUTOCORRECT = [
  "accept_on_space", "restore_letters", "complete_partial", "fix_typos", "one_edit_fix", "guess_letters", "replace_slang",
  "protect_names", "protect_caps", "backspace_undo", "margin", "typo_reach",
];

const REASONS = {
  letters: "вернула казахские буквы",
  partial: "доделала казахские буквы",
  typo: "исправила опечатку",
  close: "незнакомое слово, взяла ближайшее",
  slang: "раскрыла сокращение",
  keep_off: "автозамена выключена",
  keep_known: "знает это слово, оставила",
  keep_unsure: "не уверена, оставила",
  keep_slang: "сленг, оставила как есть",
  keep_name: "похоже на имя, не трогала",
  keep_caps: "капсом, не трогала",
  keep_latin: "не кириллица, не трогала",
};

const SEPARATOR = /[\s.,!?;:)…]/;
const WORD_END = /\p{L}$/u;

const textarea = document.querySelector("#text");
const popup = document.querySelector("#suggestions");
const preview = document.querySelector("#preview");
const log = document.querySelector("#log");
const empty = document.querySelector("#empty");
const themeButton = document.querySelector("#theme");

let settings = { ...DEFAULTS, ...stored("settings", {}) };
let lastChange = null;
let suggestRequest = 0;
let queue = Promise.resolve();
let choices = [];
let selected = 0;
let chosenByArrows = false;

function stored(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch {
    return fallback;
  }
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function ask(path, text) {
  const { backspace_undo, ...sent } = settings;
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: text.slice(-2000), settings: sent }),
  });
  if (!response.ok) throw new Error(response.status);
  return response.json();
}

function fail() {
  preview.textContent = "Нет ответа от программы. Проверь, что server.py запущен.";
}

// Replace text[start, end) and keep the cursor where the writer has it by now.
function replace(start, end, value) {
  const cursor = textarea.selectionStart;
  textarea.setRangeText(value, start, end, "preserve");
  if (cursor >= end) {
    const moved = cursor + value.length - (end - start);
    textarea.setSelectionRange(moved, moved);
  }
}

// The word that ends at `end` is finished: ask what to do with it.
async function finishWord(end) {
  if (!settings.accept_on_space) return;
  const before = textarea.value.slice(0, end);
  if (!WORD_END.test(before)) return;
  const answer = await ask("/api/correct", before);
  if (!answer.word || textarea.value.slice(0, end) !== before) return;
  const start = end - answer.word.length;
  if (answer.result !== answer.word) {
    replace(start, end, answer.result);
    lastChange = { start, from: answer.word, to: answer.result };
  }
  addToLog(answer, start);
  refresh();
}

function addToLog(answer, start) {
  const changed = answer.result !== answer.word;
  const item = element("li");
  const word = element("span", "word", changed ? `${answer.word} → ` : answer.word);
  if (changed) word.append(element("span", "changed", answer.result));
  item.append(word, element("span", "why", REASONS[answer.reason]));
  if (changed) {
    const undo = element("button", "link", "Вернуть");
    undo.type = "button";
    undo.addEventListener("click", () => {
      if (textarea.value.startsWith(answer.result, start)) {
        replace(start, start + answer.result.length, answer.word);
        undo.replaceWith(element("span", "why", "вернули"));
        refresh();
      }
    });
    item.append(undo);
  }
  const others = answer.options.filter((option) => option !== answer.result);
  if (others.length) {
    item.append(element("span", "other", `другие варианты: ${others.join(", ")}`));
  }
  log.prepend(item);
  while (log.children.length > 30) log.lastChild.remove();
  empty.hidden = true;
}

function pick({ word, kind, reason }) {
  const cursor = textarea.selectionStart;
  const before = textarea.value.slice(0, cursor);
  const typed = kind === "next" ? "" : before.match(/[\p{L}'’-]*$/u)[0];
  const gap = kind === "next" && before && !/\s$/.test(before) ? " " : "";
  const start = cursor - typed.length;
  textarea.setRangeText(`${gap}${word} `, start, cursor, "end");
  lastChange = null;
  // Accepting the pending replacement is a change the history should show and undo.
  if (reason) {
    lastChange = { start, from: typed, to: word };
    addToLog({ word: typed, result: word, reason, options: [] }, start);
  }
  textarea.focus();
  refresh();
}

function hideSuggestions() {
  choices = [];
  chosenByArrows = false;
  popup.classList.remove("armed");
  popup.replaceChildren();
  popup.hidden = true;
}

function select(index) {
  selected = (index + choices.length) % choices.length;
  [...popup.children].forEach((button, i) => button.setAttribute("aria-selected", i === selected));
  popup.children[selected].scrollIntoView({ block: "nearest", inline: "nearest" });
}

// Where the cursor is inside the composer, measured on an invisible copy of the text.
function cursorPosition() {
  const style = getComputedStyle(textarea);
  const copy = element("div");
  for (const name of ["font", "letterSpacing", "padding", "lineHeight", "boxSizing"]) {
    copy.style[name] = style[name];
  }
  Object.assign(copy.style, {
    position: "absolute", visibility: "hidden", whiteSpace: "pre-wrap",
    overflowWrap: "break-word", width: `${textarea.clientWidth}px`, top: "0", left: "0",
  });
  const mark = element("span", "", "\u200b");
  copy.append(textarea.value.slice(0, textarea.selectionStart), mark);
  textarea.parentElement.append(copy);
  const position = { left: mark.offsetLeft, top: mark.offsetTop + mark.offsetHeight };
  copy.remove();
  return { left: position.left, top: position.top - textarea.scrollTop };
}

function placeSuggestions() {
  const { left, top } = cursorPosition();
  const room = textarea.clientWidth - popup.offsetWidth - 8;
  popup.style.left = `${Math.max(8, Math.min(left - 24, room))}px`;
  popup.style.top = `${Math.min(top, textarea.offsetHeight) + 4}px`;
}

// `armed`: the highlighted word is what the space bar will put into the text.
function showSuggestions(items, armed) {
  hideSuggestions();
  if (!items.length || !textarea.value || document.activeElement !== textarea) return;
  choices = items;
  popup.hidden = false;
  for (const item of items) {
    const button = element("button", item.kind === "keep" ? "keep" : "", item.label ?? item.word);
    button.type = "button";
    button.setAttribute("role", "option");
    // Keep the cursor in the text while a suggestion is pressed.
    button.addEventListener("mousedown", (event) => event.preventDefault());
    button.addEventListener("click", () => pick(item));
    popup.append(button);
  }
  popup.classList.toggle("armed", armed);
  select(items.findIndex((item) => item.kind !== "keep"));
  placeSuggestions();
}

async function refresh() {
  const request = ++suggestRequest;
  const answer = await ask("/api/suggest", textarea.value.slice(0, textarea.selectionStart));
  if (request !== suggestRequest) return;
  const will = answer.word && answer.result !== answer.word;
  let items = answer.items.filter((item) => !will || item.word !== answer.result);
  if (will) {
    // Like a phone: first the word as typed, to keep it, then what the space will put there.
    items = [
      { word: answer.word, label: `«${answer.word}»`, kind: "keep" },
      { word: answer.result, kind: "fix", reason: answer.reason },
      ...items,
    ];
  }
  showSuggestions(items, Boolean(will) && settings.accept_on_space);
  preview.textContent = !answer.word ? ""
    : will ? `${settings.accept_on_space ? "пробел" : "Tab"} заменит «${answer.word}» на «${answer.result}»`
    : `«${answer.word}»: ${REASONS[answer.reason]}`;
}

function then(job) {
  queue = queue.then(job).catch(fail);
}

textarea.addEventListener("input", (event) => {
  const cursor = textarea.selectionStart;
  const typed = event.data ?? (event.inputType === "insertLineBreak" ? "\n" : "");
  if (typed.length === 1 && SEPARATOR.test(typed)) then(() => finishWord(cursor - 1));
  then(refresh);
});

textarea.addEventListener("keydown", (event) => {
  if (!popup.hidden) {
    const atEnd = textarea.selectionStart === textarea.value.length;
    if (event.key === "Escape") return hideSuggestions();
    if (event.key === "Tab" && !event.shiftKey) {
      event.preventDefault();
      return pick(choices[selected]);
    }
    if (atEnd && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      event.preventDefault();
      chosenByArrows = true;
      popup.classList.toggle("armed", settings.accept_on_space);
      return select(selected + (event.key === "ArrowDown" ? 1 : -1));
    }
    if (event.key === " " && chosenByArrows && settings.accept_on_space) {
      event.preventDefault();
      return pick(choices[selected]);
    }
  }
  if (event.key !== "Backspace" || !settings.backspace_undo || !lastChange) return;
  const { start, from, to } = lastChange;
  const end = start + to.length;
  const cursor = textarea.selectionStart;
  // Only right after the replaced word and the one character that triggered it.
  if (cursor !== end + 1 || textarea.value.slice(start, end) !== to) return;
  event.preventDefault();
  replace(start, end, from);
  lastChange = null;
  then(refresh);
});

textarea.addEventListener("blur", hideSuggestions);
textarea.addEventListener("focus", () => then(refresh));
textarea.addEventListener("click", () => then(refresh));
textarea.addEventListener("scroll", () => popup.hidden || placeSuggestions());
addEventListener("resize", () => popup.hidden || placeSuggestions());

// Type a sample one character at a time, so the program treats it like the writer's own typing.
for (const chip of document.querySelectorAll(".chip")) {
  chip.addEventListener("click", () => {
    for (const char of chip.textContent) {
      then(async () => {
        const end = textarea.value.length;
        textarea.value += char;
        textarea.setSelectionRange(end + 1, end + 1);
        if (SEPARATOR.test(char)) await finishWord(end);
      });
    }
    then(refresh);
    textarea.focus();
  });
}

document.querySelector("#clear").addEventListener("click", () => {
  textarea.value = "";
  log.replaceChildren();
  hideSuggestions();
  empty.hidden = false;
  lastChange = null;
  textarea.focus();
  then(refresh);
});

function save(changes) {
  settings = { ...settings, ...changes };
  localStorage.setItem("settings", JSON.stringify(settings));
  showSettings();
  then(refresh);
}

function switchRow([name, label, note]) {
  const row = element("label", "switch");
  const input = element("input");
  input.type = "checkbox";
  input.name = name;
  input.addEventListener("change", () => save({ [name]: input.checked }));
  row.append(element("span", "", label), input);
  if (note) row.append(element("small", "", note));
  return row;
}

function rangeRow([name, label, note, min, max, step]) {
  const row = element("label", "range");
  const input = element("input");
  Object.assign(input, { type: "range", name, min, max, step });
  input.addEventListener("input", () => save({ [name]: Number(input.value) }));
  row.append(element("span", "", label), element("output"), input);
  if (note) row.append(element("small", "", note));
  return row;
}

function aboutRow([title, text]) {
  const row = element("section", "about");
  row.append(element("h3", "", title), element("p", "", text));
  return row;
}

// The public copy says so in the header and quotes its own numbers.
async function showModelKind() {
  const response = await fetch("/api/health");
  if (!response.ok) return;
  const health = await response.json();
  const kind = MODEL_KINDS[health.model ?? (health.public ? "public" : "full")];
  if (!kind) return;
  const [badge, about] = kind;
  document.querySelector(".brand").append(element("span", "badge", badge));
  const accuracy = [...document.querySelectorAll(".about")].find(
    (row) => row.firstChild.textContent === about[0],
  );
  accuracy?.replaceWith(aboutRow(about));
}

function openTab(title) {
  for (const tab of document.querySelectorAll("#tabs button")) {
    tab.setAttribute("aria-selected", tab.textContent === title);
  }
  for (const panel of document.querySelectorAll("#settings > div")) {
    panel.hidden = panel.dataset.tab !== title;
  }
}

function buildSettings() {
  const tabs = [
    ...GROUPS.map(([title, switches]) => [title, switches.map(switchRow)]),
    [RANGE_TAB, RANGES.map(rangeRow)],
    [ABOUT_TAB, ABOUT.map(aboutRow)],
  ];
  for (const [title, rows] of tabs) {
    const tab = element("button", "", title);
    tab.type = "button";
    tab.setAttribute("role", "tab");
    tab.addEventListener("click", () => openTab(title));
    document.querySelector("#tabs").append(tab);
    const panel = element("div");
    panel.dataset.tab = title;
    panel.setAttribute("role", "tabpanel");
    panel.append(...rows);
    document.querySelector("#settings").append(panel);
  }
  openTab(tabs[0][0]);

  for (const [name, changes] of Object.entries(PRESETS)) {
    const button = element("button", "", name);
    button.type = "button";
    button.addEventListener("click", () => save({ ...DEFAULTS, ...changes }));
    document.querySelector("#presets").append(button);
  }
}

function showSettings() {
  for (const input of document.querySelectorAll("#settings input")) {
    if (input.type === "checkbox") input.checked = settings[input.name];
    else input.value = settings[input.name];
    const output = input.parentElement.querySelector("output");
    if (output) output.textContent = settings[input.name];
    input.disabled = !settings.autocorrect && NEEDS_AUTOCORRECT.includes(input.name);
  }
  for (const button of document.querySelectorAll("#presets button")) {
    const preset = { ...DEFAULTS, ...PRESETS[button.textContent] };
    const active = Object.keys(DEFAULTS).every((name) => preset[name] === settings[name]);
    button.setAttribute("aria-pressed", active);
  }
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const label = theme === "dark" ? "Включить светлую тему" : "Включить тёмную тему";
  themeButton.setAttribute("aria-label", label);
  themeButton.title = label;
  localStorage.setItem("theme", JSON.stringify(theme));
}

themeButton.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});

setTheme(stored("theme", "dark"));
buildSettings();
showSettings();
then(refresh);
// Without an answer the page keeps the full model's numbers; nothing else depends on it.
showModelKind().catch(() => {});
