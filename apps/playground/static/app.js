"use strict";

const GROUPS = [
  ["Автозамена", [
    ["autocorrect", "Менять слова сами", "Главный выключатель. Без него текст остаётся как напечатан."],
    ["restore_letters", "Возвращать казахские буквы", "калай → қалай"],
    ["complete_partial", "Доделывать частично набранные", "адемі → әдемі"],
    ["fix_typos", "Исправлять опечатки", "Только когда одно слово явно ближе остальных."],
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

const RANGES = [
  ["margin", "Осторожность с буквами", "Чем больше, тем увереннее должна быть, чтобы менять.", 0, 4, 0.5],
  ["typo_reach", "Смелость с опечатками", "Чем больше, тем дальше слово от набранного она готова заменить.", 0, 2, 0.1],
  ["count", "Сколько подсказок", "", 1, 8, 1],
];

const DEFAULTS = {
  autocorrect: true, restore_letters: true, complete_partial: true, fix_typos: true,
  use_context: true, guess_letters: false, replace_slang: false, protect_names: true,
  protect_caps: true, backspace_undo: true, suggest_fixes: true, complete_word: true,
  next_word: true, use_language_model: true, margin: 1, typo_reach: 0.6, count: 3,
};

const PRESETS = {
  "Как в телефоне": {},
  "Только подсказки": { autocorrect: false },
  "Смелая": { guess_letters: true, replace_slang: true, margin: 0, typo_reach: 1.2 },
  "Всё выключено": {
    autocorrect: false, suggest_fixes: false, complete_word: false, next_word: false,
  },
};

// Switches that do nothing while autocorrect itself is off.
const NEEDS_AUTOCORRECT = [
  "restore_letters", "complete_partial", "fix_typos", "guess_letters", "replace_slang",
  "protect_names", "protect_caps", "backspace_undo", "margin", "typo_reach",
];

const REASONS = {
  letters: "вернула казахские буквы",
  partial: "доделала казахские буквы",
  typo: "исправила опечатку",
  slang: "раскрыла сокращение",
  keep_off: "автозамена выключена",
  keep_known: "знает это слово, оставила",
  keep_unsure: "не уверена, оставила",
  keep_slang: "сленг, оставила как есть",
  keep_name: "похоже на имя, не трогала",
  keep_caps: "капсом, не трогала",
  keep_latin: "не кириллица, не трогала",
};

const KINDS = { fix: "исправить", complete: "дописать", next: "дальше" };
const SEPARATOR = /[\s.,!?;:)…]/;
const WORD_END = /\p{L}$/u;

const textarea = document.querySelector("#text");
const strip = document.querySelector("#strip");
const preview = document.querySelector("#preview");
const log = document.querySelector("#log");
const empty = document.querySelector("#empty");
const themeButton = document.querySelector("#theme");

let settings = { ...DEFAULTS, ...stored("settings", {}) };
let lastChange = null;
let suggestRequest = 0;
let queue = Promise.resolve();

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
  item.append(word);
  if (changed) {
    const undo = element("button", "plain", "Вернуть");
    undo.type = "button";
    undo.addEventListener("click", () => {
      if (textarea.value.startsWith(answer.result, start)) {
        replace(start, start + answer.result.length, answer.word);
        undo.replaceWith(element("span", "why", "вернули"));
        refresh();
      }
    });
    item.append(undo);
  } else {
    item.append(element("span"));
  }
  item.append(element("span", "why other", REASONS[answer.reason]));
  const others = answer.options.filter((option) => option !== answer.result);
  if (others.length) {
    item.append(element("span", "other", `другие варианты: ${others.join(", ")}`));
  }
  log.prepend(item);
  while (log.children.length > 30) log.lastChild.remove();
  empty.hidden = true;
}

function pick(word, kind) {
  const cursor = textarea.selectionStart;
  const before = textarea.value.slice(0, cursor);
  const typed = kind === "next" ? "" : before.match(/[\p{L}'’-]*$/u)[0];
  const gap = kind === "next" && before && !/\s$/.test(before) ? " " : "";
  textarea.setRangeText(`${gap}${word} `, cursor - typed.length, cursor, "end");
  lastChange = null;
  textarea.focus();
  refresh();
}

function key(label, note, onClick, className) {
  const button = element("button", className, label);
  button.type = "button";
  if (note) button.append(element("small", "", note));
  // Keep the cursor in the text while a key is pressed.
  button.addEventListener("mousedown", (event) => event.preventDefault());
  button.addEventListener("click", onClick);
  return button;
}

async function refresh() {
  const request = ++suggestRequest;
  const answer = await ask("/api/suggest", textarea.value.slice(0, textarea.selectionStart));
  if (request !== suggestRequest) return;
  const will = answer.word && answer.result !== answer.word;
  const keys = answer.items
    .filter((item) => !will || item.word !== answer.result)
    .map((item) => key(item.word, KINDS[item.kind], () => pick(item.word, item.kind)));
  if (will) {
    keys.unshift(key(answer.result, "заменит по пробелу", () => pick(answer.result, "fix"), "will"));
    // Like a phone: the word as typed, to keep it.
    keys.unshift(key(`«${answer.word}»`, "оставить", () => pick(answer.word, "keep")));
  }
  strip.replaceChildren(...keys);
  preview.textContent = answer.word ? `${answer.word}: ${will ? "будет замена" : REASONS[answer.reason]}` : "";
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

function buildSettings() {
  const root = document.querySelector("#settings");
  for (const [title, switches] of GROUPS) {
    const group = element("fieldset");
    group.append(element("legend", "", title));
    for (const [name, label, note] of switches) {
      const row = element("label", "switch");
      const input = element("input");
      input.type = "checkbox";
      input.name = name;
      input.addEventListener("change", () => save({ [name]: input.checked }));
      row.append(element("span", "", label), input);
      if (note) row.append(element("small", "", note));
      group.append(row);
    }
    root.append(group);
  }
  const group = element("fieldset");
  group.append(element("legend", "", "Тонкая настройка"));
  for (const [name, label, note, min, max, step] of RANGES) {
    const row = element("label", "range");
    const input = element("input");
    Object.assign(input, { type: "range", name, min, max, step });
    input.addEventListener("input", () => save({ [name]: Number(input.value) }));
    row.append(element("span", "", label), element("output"), input);
    if (note) row.append(element("small", "", note));
    group.append(row);
  }
  root.append(group);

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
  themeButton.textContent = theme === "dark" ? "Светлая тема" : "Тёмная тема";
  localStorage.setItem("theme", JSON.stringify(theme));
}

themeButton.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});

setTheme(stored("theme", matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
buildSettings();
showSettings();
then(refresh);
