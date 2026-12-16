"use strict";

// The settings tabs and what each holds. Their words, in three languages, are in texts.js.
const GROUPS = [
  ["autocorrect", [
    "autocorrect", "accept_on_space", "restore_letters", "complete_partial", "fix_typos",
    "one_edit_fix", "use_context", "guess_letters", "replace_slang", "protect_names", "protect_caps",
    "backspace_undo",
  ]],
  ["suggestions", ["suggest_fixes", "complete_word", "next_word", "use_language_model"]],
];
const RANGE_TAB = "fine";
// [name, min, max, step]
const RANGES = [["margin", 0, 4, 0.5], ["typo_reach", 0, 2, 0.1], ["count", 1, 8, 1]];

const DEFAULTS = {
  autocorrect: true, accept_on_space: true, restore_letters: true, complete_partial: true, fix_typos: true,
  use_context: true, guess_letters: false, replace_slang: false, protect_names: true,
  protect_caps: true, backspace_undo: true, one_edit_fix: false, suggest_fixes: true, complete_word: true,
  next_word: true, use_language_model: true, margin: 1, typo_reach: 0.6, count: 3,
};

const PRESETS = {
  phone: {},
  hints: { autocorrect: false },
  bold: { guess_letters: true, replace_slang: true, one_edit_fix: true, margin: 0, typo_reach: 1.2 },
  off: { autocorrect: false, suggest_fixes: false, complete_word: false, next_word: false },
};

// Switches that do nothing while autocorrect itself is off.
const NEEDS_AUTOCORRECT = [
  "accept_on_space", "restore_letters", "complete_partial", "fix_typos", "one_edit_fix", "guess_letters", "replace_slang",
  "protect_names", "protect_caps", "backspace_undo", "margin", "typo_reach",
];

const SEPARATOR = /[\s.,!?;:)…]/;
const WORD_END = /\p{L}$/u;

const textarea = document.querySelector("#text");
const popup = document.querySelector("#suggestions");
const preview = document.querySelector("#preview");
const log = document.querySelector("#log");
const empty = document.querySelector("#empty");
const themeButton = document.querySelector("#theme");

let settings = { ...DEFAULTS, ...readStored("settings", {}) };
let texts = SITE_TEXTS[pickLanguage()];
let lastChange = null;
let suggestRequest = 0;
let queue = Promise.resolve();
let choices = [];
let selected = 0;
let chosenByArrows = false;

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
  preview.textContent = texts.noAnswer;
}

// "{name}" in `template` becomes values.name.
function fillIn(template, values) {
  return template.replace(/\{(\w+)\}/g, (_, name) => values[name]);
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
    flashWord(start, start + answer.result.length);
  }
  addToLog(answer, start);
  refresh();
}

function addToLog(answer, start) {
  const changed = answer.result !== answer.word;
  const item = element("li");
  const word = element("span", "word", changed ? `${answer.word} → ` : answer.word);
  if (changed) {
    const result = element("span", "changed");
    for (const [text, isNew] of changedLetters(answer.word, answer.result)) {
      result.append(isNew ? element("mark", "", text) : text);
    }
    word.append(result);
  }
  item.append(word, element("span", "why", texts.reasons[answer.reason]));
  if (changed) {
    const undo = element("button", "link", texts.undo);
    undo.type = "button";
    undo.addEventListener("click", () => {
      if (textarea.value.startsWith(answer.result, start)) {
        replace(start, start + answer.result.length, answer.word);
        undo.replaceWith(element("span", "why", texts.undone));
        refresh();
      }
    });
    item.append(undo);
  }
  const others = answer.options.filter((option) => option !== answer.result);
  if (others.length) {
    item.append(element("span", "other", `${texts.others}: ${others.join(", ")}`));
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
// Where the text from `start` to `end` sits, in the field's own pixels: a hidden copy of the
// textarea with the same font and width tells where its letters fall.
function textBox(start, end) {
  const style = getComputedStyle(textarea);
  const copy = element("div");
  for (const name of ["font", "letterSpacing", "padding", "lineHeight", "boxSizing"]) {
    copy.style[name] = style[name];
  }
  Object.assign(copy.style, {
    position: "absolute", visibility: "hidden", whiteSpace: "pre-wrap",
    overflowWrap: "break-word", width: `${textarea.clientWidth}px`, top: "0", left: "0",
  });
  const mark = element("span", "", textarea.value.slice(start, end) || "\u200b");
  copy.append(textarea.value.slice(0, start), mark);
  textarea.parentElement.append(copy);
  const box = {
    left: mark.offsetLeft, top: mark.offsetTop - textarea.scrollTop,
    width: mark.offsetWidth, height: mark.offsetHeight,
  };
  copy.remove();
  return box;
}

function cursorPosition() {
  const { left, top, height } = textBox(textarea.selectionStart, textarea.selectionStart);
  return { left, top: top + height };
}

// A short glow behind a word the program just changed; it fades out by itself (app.css).
function flashWord(start, end) {
  removeFlash();
  const { left, top, width, height } = textBox(start, end);
  const flash = element("div", "flash");
  Object.assign(flash.style, { left: `${left}px`, top: `${top}px`, width: `${width}px`, height: `${height}px` });
  flash.addEventListener("animationend", () => flash.remove());
  textarea.parentElement.append(flash);
}

function removeFlash() {
  document.querySelector(".flash")?.remove();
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
  const key = settings.accept_on_space ? texts.space : "Tab";
  preview.textContent = !answer.word ? ""
    : will ? fillIn(texts.willReplace, { key, from: answer.word, to: answer.result })
    : `«${answer.word}»: ${texts.reasons[answer.reason]}`;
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
textarea.addEventListener("scroll", () => {
  removeFlash();
  if (!popup.hidden) placeSuggestions();
});
addEventListener("resize", () => popup.hidden || placeSuggestions());

document.querySelector("#clear").addEventListener("click", () => {
  textarea.value = "";
  removeFlash();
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

// A settings row; its words come from showLanguage.
function settingRow(name, className) {
  const row = element("label", className);
  row.dataset.setting = name;
  const input = element("input");
  input.name = name;
  row.append(element("span"), input, element("small"));
  return row;
}

function switchRow(name) {
  const row = settingRow(name, "switch");
  const input = row.querySelector("input");
  input.type = "checkbox";
  input.addEventListener("change", () => save({ [name]: input.checked }));
  return row;
}

function rangeRow([name, min, max, step]) {
  const row = settingRow(name, "range");
  const input = row.querySelector("input");
  Object.assign(input, { type: "range", min, max, step });
  input.addEventListener("input", () => save({ [name]: Number(input.value) }));
  input.before(element("output"));
  return row;
}

function openTab(id) {
  for (const tab of document.querySelectorAll("#tabs button")) {
    tab.setAttribute("aria-selected", tab.dataset.tab === id);
  }
  for (const panel of document.querySelectorAll("#settings > div")) {
    panel.hidden = panel.dataset.tab !== id;
  }
}

function buildSettings() {
  const tabs = [
    ...GROUPS.map(([id, names]) => [id, names.map(switchRow)]),
    [RANGE_TAB, RANGES.map(rangeRow)],
  ];
  for (const [id, rows] of tabs) {
    const tab = element("button");
    tab.type = "button";
    tab.dataset.tab = id;
    tab.setAttribute("role", "tab");
    tab.addEventListener("click", () => openTab(id));
    document.querySelector("#tabs").append(tab);
    const panel = element("div");
    panel.dataset.tab = id;
    panel.setAttribute("role", "tabpanel");
    panel.append(...rows);
    document.querySelector("#settings").append(panel);
  }
  openTab(tabs[0][0]);

  for (const [id, changes] of Object.entries(PRESETS)) {
    const button = element("button");
    button.type = "button";
    button.dataset.preset = id;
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
    const preset = { ...DEFAULTS, ...PRESETS[button.dataset.preset] };
    const active = Object.keys(DEFAULTS).every((name) => preset[name] === settings[name]);
    button.setAttribute("aria-pressed", active);
  }
}

// Every word on the page in `lang`. The history keeps the words it was written in.
function showLanguage(lang) {
  texts = SITE_TEXTS[lang];
  for (const node of document.querySelectorAll("[data-text]")) {
    node.textContent = texts[node.dataset.text];
  }
  for (const node of document.querySelectorAll("[data-label]")) {
    node.setAttribute("aria-label", texts[node.dataset.label]);
  }
  textarea.placeholder = texts.placeholder;
  for (const row of document.querySelectorAll("[data-setting]")) {
    const [label, note] = texts.switches[row.dataset.setting] ?? texts.ranges[row.dataset.setting];
    row.querySelector("span").textContent = label;
    const small = row.querySelector("small");
    small.textContent = note;
    small.hidden = !note;
  }
  for (const tab of document.querySelectorAll("#tabs button")) {
    tab.textContent = texts.tabs[tab.dataset.tab];
  }
  for (const button of document.querySelectorAll("#presets button")) {
    button.textContent = texts.presets[button.dataset.preset];
  }
  markLanguage(lang, texts.languages);
  setTheme(document.documentElement.dataset.theme);
  then(refresh);
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const label = theme === "dark" ? texts.themeLight : texts.themeDark;
  themeButton.setAttribute("aria-label", label);
  themeButton.title = label;
  localStorage.setItem("theme", JSON.stringify(theme));
}

themeButton.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});

setTheme(readStored("theme", "dark"));
buildSettings();
showLanguage(pickLanguage());
listenForLanguage(showLanguage);
showSettings();
