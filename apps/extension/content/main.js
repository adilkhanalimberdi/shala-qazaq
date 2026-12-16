// The keyboard on a page: watches the field in focus, asks the server through the background
// worker, shows the strip and fixes the finished word. Loaded by content.js only on sites the
// writer turned on. Nothing typed is logged.

import { editingHost, isEligibleField } from "../lib/fields.js";
import { isSiteOn, readState } from "../lib/settings.js";
import {
  contextOf,
  correctionRequest,
  planAccept,
  planCorrection,
  stripItems,
  UndoState,
  wordAtEnd,
} from "../lib/text.js";
import { caretRect, replaceBeforeCaret, textBeforeCaret, textRect } from "./field.js";
import { Strip } from "./strip.js";

const DEBOUNCE_MS = 120;
const MOVES = new Set(["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End", "PageUp", "PageDown"]);

let origin = "";
let state = readState({});
let active = false;
let field = null;
let shown = null; // {items, sent}: what the strip shows and for which text
let latest = 0;
let timer = 0;
let applying = false;
const undo = new UndoState();
const strip = new Strip((index) => accept(index, null));

/** Start on a page of `pageOrigin`; follows the switches in the popup from then on. */
export async function start(pageOrigin) {
  origin = pageOrigin;
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local") reload().catch(report);
  });
  await reload();
}

function report(error) {
  console.warn("shala-qazaq:", error.name);
}

async function reload() {
  state = readState(await chrome.storage.local.get(null));
  setActive(isSiteOn(state, origin));
}

const LISTENERS = [
  ["focusin", onFocusIn],
  ["focusout", onFocusOut],
  ["input", onInput],
  ["keydown", onKeyDown],
  ["mousedown", onMouseDown],
  ["scroll", reposition],
  ["resize", reposition],
];

function setActive(on) {
  if (on === active) return;
  active = on;
  for (const [type, listener] of LISTENERS) {
    if (on) addEventListener(type, listener, { capture: true, passive: type === "scroll" });
    else removeEventListener(type, listener, { capture: true });
  }
  if (on) {
    setField(fieldFrom(deepActiveElement()));
  } else {
    setField(null);
    strip.remove();
  }
}

function deepActiveElement() {
  let element = document.activeElement;
  while (element?.shadowRoot?.activeElement) element = element.shadowRoot.activeElement;
  return element;
}

function fieldFrom(node) {
  const element = node?.nodeType === Node.ELEMENT_NODE ? node : node?.parentElement;
  const host = editingHost(element);
  return isEligibleField(host) ? host : null;
}

function setField(next) {
  if (next === field) return;
  field = next;
  undo.reset();
  strip.unflash();
  hideStrip();
}

function inField(event) {
  const target = event.composedPath()[0];
  return field !== null && field.isConnected && (target === field || field.contains(target));
}

async function ask(kind, text) {
  try {
    return await chrome.runtime.sendMessage({ type: "ask", kind, text });
  } catch (error) {
    // The extension was reloaded or updated; this page keeps the old copy until it reloads.
    report(error);
    return { ok: false };
  }
}

function edit(target, plan) {
  applying = true;
  try {
    return replaceBeforeCaret(target, plan.remove, plan.insert);
  } finally {
    applying = false;
  }
}

function hideStrip() {
  shown = null;
  strip.hide();
}

function scheduleSuggest() {
  clearTimeout(timer);
  const id = ++latest;
  timer = setTimeout(() => suggest(id).catch(report), DEBOUNCE_MS);
}

async function suggest(id) {
  const target = field;
  const before = target && textBeforeCaret(target);
  if (!before?.trim()) return;
  const sent = contextOf(before);
  if (!sent.trim()) return;
  const reply = await ask("suggest", sent);
  // Drop the answer if a newer request went out or the text changed meanwhile.
  if (id !== latest || target !== field || !reply?.ok) return;
  const now = textBeforeCaret(target);
  if (now === null || contextOf(now) !== sent) return;
  const items = stripItems(reply.data);
  if (!items.length) return hideStrip();
  shown = { items, sent };
  strip.show(items, caretRect(target, strip.scratch));
}

// The writer typed a space: ask about the word before it, and replace it if the field still
// ends with that word and the space when the answer comes back.
async function correctLastWord() {
  const target = field;
  const before = textBeforeCaret(target);
  const sent = before === null ? null : correctionRequest(before);
  if (!sent || undo.isKept(wordAtEnd(sent))) return;
  const reply = await ask("correct", sent);
  if (!reply?.ok || target !== field) return;
  const now = textBeforeCaret(target);
  const plan = now === null ? null : planCorrection(now, sent, reply.data);
  if (!plan || !edit(target, plan)) return;
  const { word, result } = reply.data;
  undo.record(`${sent.slice(0, -word.length)}${result} `, word, result);
  // The replacement is followed by the space the writer typed.
  strip.flash(textRect(target, result.length, 1, strip.scratch));
  scheduleSuggest();
}

function accept(index, event) {
  const item = shown?.items[index];
  const before = item && field ? textBeforeCaret(field) : null;
  if (before === null || contextOf(before) !== shown.sent) return hideStrip();
  if (event) consume(event);
  edit(field, planAccept(before, item));
  undo.clear();
  hideStrip();
  scheduleSuggest();
}

function consume(event) {
  event.preventDefault();
  event.stopImmediatePropagation();
}

function onFocusIn(event) {
  if (!strip.owns(event)) setField(fieldFrom(event.composedPath()[0]));
}

function onFocusOut(event) {
  if (inField(event) && !field.contains(event.relatedTarget)) hideStrip();
}

function onInput(event) {
  if (applying || !inField(event) || event.isComposing) return;
  undo.clear();
  hideStrip();
  if (state.fixOnSpace && event.inputType === "insertText" && event.data === " ") {
    correctLastWord().catch(report);
  }
  scheduleSuggest();
}

function altDigit(event) {
  if (!event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return null;
  const match = /^Digit([1-3])$/.exec(event.code);
  return match ? Number(match[1]) - 1 : null;
}

function onKeyDown(event) {
  if (!inField(event) || event.isComposing) return;
  const plain = !event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey;
  if (strip.visible) {
    if (event.key === "Tab" && plain) return accept(0, event);
    const index = altDigit(event);
    if (index !== null && index < shown.items.length) return accept(index, event);
    if (event.key === "Escape") {
      consume(event);
      return hideStrip();
    }
  }
  if (MOVES.has(event.key)) {
    undo.clear();
    return hideStrip();
  }
  if (event.key !== "Backspace" || !plain) return;
  const before = textBeforeCaret(field);
  const plan = before === null ? null : undo.planBackspace(before);
  if (!plan) return;
  consume(event);
  edit(field, plan);
  undo.undone();
  strip.unflash();
  hideStrip();
}

function onMouseDown(event) {
  if (strip.owns(event)) return;
  undo.clear();
  strip.unflash();
  hideStrip();
}

function reposition() {
  strip.unflash();
  if (strip.visible && field?.isConnected) strip.place(caretRect(field, strip.scratch));
}
