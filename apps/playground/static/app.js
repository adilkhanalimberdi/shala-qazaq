"use strict";

// Every single setting, by section. They are folded away under "Set up by hand": the panel itself
// asks one question, which of the PRESETS to use.
// Their words, in three languages, are in texts.js.
const GROUPS = [
  ["main", ["autocorrect", "restore_letters", "fix_typos", "complete_word", "next_word", "suggest_slang"]],
  ["when", [
    "accept_on_space", "complete_partial", "guess_letters", "one_edit_fix", "replace_slang",
    "backspace_undo", "margin", "typo_reach",
  ]],
  ["leave", ["protect_names", "protect_caps", "use_context"]],
  ["hints", ["suggest_fixes", "use_language_model", "count"]],
];
// name: [min, max, step]. The rest are switches.
const RANGES = { margin: [0, 4, 0.5], typo_reach: [0, 2, 0.1], count: [1, 8, 1] };

// Phrases to try with one press, typed as a person would.
const EXAMPLES = ["калай жагдайын", "бугин сабакка бармаймын", "привет как дела"];

// The letters a Russian keyboard does not have. They stand behind the page (app.css .letters),
// and one lights up when the program puts it back into a word.
const KAZAKH_LETTERS = "қәңүғөіұһ";

// Words that were simply fine: the history does not list them.
const NOTHING_HAPPENED = ["keep_known", "keep_latin", "keep_off"];

const DEFAULTS = {
  autocorrect: true, accept_on_space: true, restore_letters: true, complete_partial: true, fix_typos: true,
  use_context: true, guess_letters: false, replace_slang: false, protect_names: true,
  protect_caps: true, backspace_undo: true, one_edit_fix: false, suggest_fixes: true, suggest_slang: false,
  complete_word: true, next_word: true, use_language_model: true, margin: 1, typo_reach: 0.6, count: 3,
};

const PRESETS = {
  phone: {},
  bold: { guess_letters: true, replace_slang: true, one_edit_fix: true, margin: 0, typo_reach: 1.2 },
  hints: { autocorrect: false },
  off: { autocorrect: false, suggest_fixes: false, suggest_slang: false, complete_word: false, next_word: false },
};

// One phrase and what each preset makes of it (checked against the model on 2026-12-16).
const SAMPLE = "калай отрмын крч";
const SAMPLE_RESULTS = {
  phone: "қалай отырмын крч", bold: "қалай отырмын короче", hints: SAMPLE, off: SAMPLE,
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
const keys = document.querySelector("#keys");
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
}

for (const letter of KAZAKH_LETTERS) {
  const node = element("span", "", letter);
  node.addEventListener("animationend", () => node.classList.remove("lit"));
  document.querySelector("#letters").append(node);
}

function lightUp(text) {
  for (const node of document.querySelectorAll("#letters span")) {
    if (!text.toLowerCase().includes(node.textContent)) continue;
    node.classList.remove("lit");
    void node.offsetWidth; // start the glow again if the letter is still lit
    node.classList.add("lit");
  }
}

function addToLog(answer, start) {
  const changed = answer.result !== answer.word;
  if (!changed && NOTHING_HAPPENED.includes(answer.reason)) return;
  const item = element("li");
  const word = element("span", "word", changed ? `${answer.word} → ` : answer.word);
  if (changed) {
    const result = element("span", "changed");
    for (const [text, isNew] of changedLetters(answer.word, answer.result)) {
      if (isNew) lightUp(text);
      result.append(isNew ? element("mark", "", text) : text);
    }
    word.append(result);
  }
  item.append(word, element("span", "why", texts.reasons[answer.reason]));
  if (changed) {
    const undo = element("button", "undo", texts.undo);
    undo.type = "button";
    undo.addEventListener("click", () => {
      if (textarea.value.startsWith(answer.result, start)) {
        replace(start, start + answer.result.length, answer.word);
        undo.replaceWith(element("span", "why", texts.undone));
        refreshSoon();
      }
    });
    item.append(undo);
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
    addToLog({ word: typed, result: word, reason }, start);
  }
  textarea.focus();
  refreshSoon();
}

function hideSuggestions() {
  choices = [];
  chosenByArrows = false;
  popup.classList.remove("armed");
  popup.replaceChildren();
  popup.hidden = true;
  keys.classList.add("idle");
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
  keys.classList.remove("idle");
  for (const item of items) {
    const kindClass = item.kind === "keep" ? "keep" : item.slang ? "slang" : "";
    const button = element("button", kindClass, item.label ?? item.word);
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

// Suggestions left from an earlier text are taken away if the new ones take longer than this.
const STALE_AFTER = 250;
let staleTimer = 0;

const textBeforeCursor = () => textarea.value.slice(0, textarea.selectionStart);

async function refresh() {
  const request = ++suggestRequest;
  const before = textBeforeCursor();
  const answer = await ask("/api/suggest", before);
  // The writer typed on: this answer is about another text, and the next refresh is waiting.
  if (request !== suggestRequest || before !== textBeforeCursor()) return;
  clearTimeout(staleTimer);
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

// Ask for suggestions once for all the letters typed while the previous answer was on its way.
let refreshWaits = false;
function refreshSoon() {
  if (refreshWaits) return;
  refreshWaits = true;
  then(() => {
    refreshWaits = false;
    return refresh();
  });
}

textarea.addEventListener("input", (event) => {
  const cursor = textarea.selectionStart;
  const typed = event.data ?? (event.inputType === "insertLineBreak" ? "\n" : "");
  if (typed.length === 1 && SEPARATOR.test(typed)) then(() => finishWord(cursor - 1));
  refreshSoon();
  clearTimeout(staleTimer);
  staleTimer = setTimeout(() => {
    hideSuggestions();
    preview.textContent = "";
  }, STALE_AFTER);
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
  refreshSoon();
});

textarea.addEventListener("blur", hideSuggestions);
textarea.addEventListener("focus", refreshSoon);
textarea.addEventListener("click", refreshSoon);
textarea.addEventListener("scroll", () => {
  removeFlash();
  if (!popup.hidden) placeSuggestions();
});
addEventListener("resize", () => popup.hidden || placeSuggestions());

function clearText() {
  textarea.value = "";
  removeFlash();
  log.replaceChildren();
  hideSuggestions();
  empty.hidden = false;
  lastChange = null;
  textarea.focus();
}

document.querySelector("#clear").addEventListener("click", () => {
  clearText();
  refreshSoon();
});

// Type a phrase one character at a time, so the program treats it like the writer's own typing.
function typeExample(phrase) {
  clearText();
  for (const char of `${phrase} `) {
    then(async () => {
      const end = textarea.value.length;
      textarea.value += char;
      textarea.setSelectionRange(end + 1, end + 1);
      if (SEPARATOR.test(char)) await finishWord(end);
    });
  }
  refreshSoon();
}

for (const phrase of EXAMPLES) {
  const button = element("button", "pill", phrase);
  button.type = "button";
  button.addEventListener("click", () => typeExample(phrase));
  document.querySelector("#examples").append(button);
}

const copyButton = document.querySelector("#copy");
copyButton.addEventListener("click", async () => {
  await navigator.clipboard.writeText(textarea.value);
  copyButton.textContent = texts.copied;
  setTimeout(() => { copyButton.textContent = texts.copy; }, 1500);
});

function save(changes) {
  settings = { ...settings, ...changes };
  localStorage.setItem("settings", JSON.stringify(settings));
  showSettings();
  refreshSoon();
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

function rangeRow(name) {
  const [min, max, step] = RANGES[name];
  const row = settingRow(name, "range");
  const input = row.querySelector("input");
  Object.assign(input, { type: "range", min, max, step });
  input.addEventListener("input", () => save({ [name]: Number(input.value) }));
  input.before(element("output"));
  return row;
}

// The sample phrase after preset `id`, with the new letters marked.
function sampleResult(id) {
  const line = element("span", "result");
  const typed = SAMPLE.split(" ");
  SAMPLE_RESULTS[id].split(" ").forEach((word, i) => {
    if (i) line.append(" ");
    // An abbreviation opened up is a new word, not a few new letters.
    const opened = word.length > typed[i].length + 1;
    for (const [text, isNew] of opened ? [[word, true]] : changedLetters(typed[i], word)) {
      line.append(isNew ? element("mark", "", text) : text);
    }
  });
  // Nothing is changed here, only offered.
  if (id === "hints") line.append(element("span", "offer", "қалай"));
  return line;
}

function buildSettings() {
  document.querySelector("#sample").textContent = SAMPLE;
  for (const [id, names] of GROUPS) {
    const group = element("div", "group");
    const title = element("h3");
    title.dataset.section = id;
    group.append(title);
    group.append(...names.map((name) => (name in RANGES ? rangeRow(name) : switchRow(name))));
    document.querySelector("#settings").append(group);
  }

  for (const [id, changes] of Object.entries(PRESETS)) {
    const button = element("button");
    button.type = "button";
    button.dataset.preset = id;
    button.append(element("strong"), element("span", "note"), sampleResult(id));
    button.addEventListener("click", () => save({ ...DEFAULTS, ...changes }));
    document.querySelector("#presets").append(button);
  }
}

function showSettings() {
  for (const input of document.querySelectorAll("aside input")) {
    if (input.type === "checkbox") input.checked = settings[input.name];
    else input.value = settings[input.name];
    const output = input.parentElement.querySelector("output");
    if (output) output.textContent = settings[input.name];
    input.disabled = !settings.autocorrect && NEEDS_AUTOCORRECT.includes(input.name);
  }
  let custom = true;
  for (const button of document.querySelectorAll("#presets button")) {
    const preset = { ...DEFAULTS, ...PRESETS[button.dataset.preset] };
    const active = Object.keys(DEFAULTS).every((name) => preset[name] === settings[name]);
    button.setAttribute("aria-pressed", active);
    if (active) custom = false;
  }
  document.querySelector("#custom").hidden = !custom;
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
  for (const title of document.querySelectorAll("[data-section]")) {
    title.textContent = texts.sections[title.dataset.section];
  }
  for (const button of document.querySelectorAll("#presets button")) {
    const [name, note] = texts.presets[button.dataset.preset];
    button.querySelector("strong").textContent = name;
    button.querySelector(".note").textContent = note;
  }
  markLanguage(lang, texts.languages);
  setTheme(document.documentElement.dataset.theme);
  refreshSoon();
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
