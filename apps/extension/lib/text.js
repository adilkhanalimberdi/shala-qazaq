// What to send to the server and how to change the text. No DOM here, so Node can test it.

/** How much text before the cursor the server gets. */
export const MAX_CONTEXT = 300;

// A word as the Python tokenizer sees it: letters, joined by a hyphen or an apostrophe.
const WORD_AT_END = /\p{L}+(?:[-'’]\p{L}+)*$/u;
const TYPED_AT_END = /[\p{L}'’-]*$/u;

/** The word that ends `text`, or "" when the text does not end with a letter. */
export function wordAtEnd(text) {
  return text.match(WORD_AT_END)?.[0] ?? "";
}

/**
 * The text the server gets: only the current line up to the cursor, at most MAX_CONTEXT
 * characters. A word cut in half at the start is dropped, so it does not look like a typo.
 */
export function contextOf(beforeCaret) {
  const line = beforeCaret.slice(beforeCaret.lastIndexOf("\n") + 1);
  if (line.length <= MAX_CONTEXT) return line;
  const cut = line.slice(-MAX_CONTEXT);
  const space = cut.search(/\s/);
  return space === -1 ? cut : cut.slice(space + 1);
}

/**
 * The text to ask `/api/correct` about when the writer has just typed a space, or null.
 * It ends with the finished word (the space itself is not sent).
 */
export function correctionRequest(beforeCaret) {
  if (!beforeCaret.endsWith(" ")) return null;
  const sent = contextOf(beforeCaret.slice(0, -1));
  return wordAtEnd(sent) ? sent : null;
}

/** Whether a `/api/correct` answer says to replace the word. */
export function shouldReplace(answer) {
  return Boolean(
    answer &&
      typeof answer.word === "string" &&
      typeof answer.result === "string" &&
      typeof answer.reason === "string" &&
      answer.word &&
      answer.result &&
      !answer.reason.startsWith("keep_") &&
      answer.result !== answer.word,
  );
}

/**
 * How to apply a correction that arrived late, or null when the text has moved on.
 * The field must still end, at the cursor, with exactly what was asked about plus the space.
 * The plan removes `remove` characters before the cursor and inserts `insert`.
 */
export function planCorrection(beforeCaretNow, sent, answer) {
  if (!shouldReplace(answer) || !sent.endsWith(answer.word)) return null;
  if (wordAtEnd(sent) !== answer.word) return null;
  if (!beforeCaretNow.endsWith(`${sent} `)) return null;
  return { remove: answer.word.length + 1, insert: `${answer.result} ` };
}

/**
 * How to accept a strip item. `fix` and `complete` replace the word being typed;
 * `next` adds the word and a space (and a space before it, if one is missing).
 */
export function planAccept(beforeCaret, item) {
  if (item.kind === "next") {
    const gap = beforeCaret && !/\s$/.test(beforeCaret) ? " " : "";
    return { remove: 0, insert: `${gap}${item.word} ` };
  }
  return { remove: beforeCaret.match(TYPED_AT_END)[0].length, insert: item.word };
}

/** Up to `count` usable items from a `/api/suggest` answer. */
export function stripItems(answer, count = 3) {
  if (!answer || !Array.isArray(answer.items)) return [];
  const kinds = new Set(["fix", "complete", "next"]);
  return answer.items
    .filter((item) => item && typeof item.word === "string" && item.word && kinds.has(item.kind))
    .slice(0, count);
}

/**
 * Remembers the last automatic replacement so Backspace can take it back, once.
 * It also remembers the word the writer took back, so the next space leaves it alone.
 */
export class UndoState {
  #last = null;
  #kept = "";

  /** After a replacement: the text before the cursor now ends with `expected`. */
  record(expected, typed, result) {
    this.#last = { expected, typed, result };
  }

  /** The plan for Backspace, or null when Backspace should work as usual. */
  planBackspace(beforeCaret) {
    const last = this.#last;
    if (!last || !beforeCaret.endsWith(last.expected)) return null;
    return { remove: last.result.length + 1, insert: `${last.typed} ` };
  }

  /** Call when Backspace undid the replacement. */
  undone() {
    this.#kept = this.#last?.typed ?? "";
    this.#last = null;
  }

  /** Whether the writer took this word back and wants it as typed. */
  isKept(word) {
    return word !== "" && word === this.#kept;
  }

  /** Any other edit ends the chance to undo. */
  clear() {
    this.#last = null;
  }

  /** A new field: forget everything. */
  reset() {
    this.#last = null;
    this.#kept = "";
  }
}
