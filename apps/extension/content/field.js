// Reading and changing the text of the field the writer types in: a <textarea>, an
// <input type="text"> or an editable element. Edits go through the browser's own text
// insertion, so the page (React too) sees them as typing and Ctrl+Z still works.

const BLOCKS = new Set([
  "ADDRESS", "ARTICLE", "BLOCKQUOTE", "DD", "DIV", "DL", "DT", "FIGCAPTION", "FOOTER", "FORM",
  "H1", "H2", "H3", "H4", "H5", "H6", "HEADER", "HR", "LI", "MAIN", "OL", "P", "PRE", "SECTION",
  "TABLE", "TD", "TH", "TR", "UL",
]);

// Styles that decide where the letters of a text control fall.
const MIRRORED = [
  "boxSizing", "width", "height", "borderTopWidth", "borderRightWidth", "borderBottomWidth",
  "borderLeftWidth", "borderStyle", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft",
  "fontStyle", "fontVariant", "fontWeight", "fontStretch", "fontSize", "lineHeight", "fontFamily",
  "textAlign", "textTransform", "textIndent", "letterSpacing", "wordSpacing", "tabSize", "direction",
];

function isTextControl(field) {
  return field.tagName === "TEXTAREA" || field.tagName === "INPUT";
}

// Inside a shadow root the document selection does not show where the caret is.
function selectionOf(field) {
  return field.getRootNode().getSelection?.() ?? getSelection();
}

// The collapsed caret inside an editable element, or null.
function caretSelection(field) {
  const selection = selectionOf(field);
  if (!selection?.rangeCount || !selection.isCollapsed) return null;
  return field.contains(selection.focusNode) ? selection : null;
}

// The block (paragraph, line) of an editable element that holds `node`.
function blockOf(node, field) {
  let element = node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
  for (; element && element !== field; element = element.parentElement) {
    if (BLOCKS.has(element.tagName)) return element;
  }
  return field;
}

// Text as the writer sees it: line breaks for <br> and blocks, plain spaces for &nbsp;.
// Each character stays one character, so lengths match the text nodes.
function plainText(fragment) {
  let text = "";
  const walker = document.createTreeWalker(fragment, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.nodeType === Node.TEXT_NODE) text += node.data;
    else if (node.tagName === "BR" || (BLOCKS.has(node.tagName) && text)) text += "\n";
  }
  return text.replaceAll(" ", " ");
}

/** The text before the caret in `field`, or null when there is a selection or no caret. */
export function textBeforeCaret(field) {
  if (isTextControl(field)) {
    const { selectionStart: start, selectionEnd: end } = field;
    if (start === null || start !== end) return null;
    return field.value.slice(0, start);
  }
  const selection = caretSelection(field);
  if (!selection) return null;
  const range = document.createRange();
  range.selectNodeContents(blockOf(selection.focusNode, field));
  range.setEnd(selection.focusNode, selection.focusOffset);
  return plainText(range.cloneContents());
}

function insertText(field, text) {
  if (document.execCommand("insertText", false, text)) return true;
  // Some editors refuse execCommand; tell the page about the change ourselves.
  if (isTextControl(field)) {
    field.setRangeText(text, field.selectionStart, field.selectionEnd, "end");
  } else {
    const selection = selectionOf(field);
    if (!selection?.rangeCount) return false;
    const range = selection.getRangeAt(0);
    range.deleteContents();
    const node = document.createTextNode(text);
    range.insertNode(node);
    range.setStartAfter(node);
    range.collapse(true);
    selection.removeAllRanges();
    selection.addRange(range);
  }
  field.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: text }));
  return true;
}

/**
 * Replace the `remove` characters before the caret with `insert`; the caret ends after it.
 * Returns false when the field has no caret to work at.
 */
export function replaceBeforeCaret(field, remove, insert) {
  if (isTextControl(field)) {
    const end = field.selectionStart;
    if (end === null || end < remove) return false;
    field.setSelectionRange(end - remove, end);
    return insertText(field, insert);
  }
  const selection = caretSelection(field);
  if (!selection) return false;
  const { focusNode: node, focusOffset: offset } = selection;
  if (node.nodeType === Node.TEXT_NODE && offset >= remove) {
    selection.setBaseAndExtent(node, offset - remove, node, offset);
  } else {
    // The word spans several nodes: let the browser walk back over the letters.
    for (let i = 0; i < remove; i++) selection.modify("extend", "backward", "character");
  }
  return insertText(field, insert);
}

// Where the text from `start` to `end` of a text control falls on screen. A hidden copy with
// the same styles, put in `container` for a moment, shows where its letters go.
function controlBox(field, start, end, container) {
  const style = getComputedStyle(field);
  const mirror = document.createElement("div");
  for (const name of MIRRORED) mirror.style[name] = style[name];
  Object.assign(mirror.style, {
    position: "fixed", top: "0", left: "0", visibility: "hidden", overflow: "hidden",
    whiteSpace: field.tagName === "INPUT" ? "pre" : "pre-wrap", overflowWrap: "break-word",
  });
  const mark = document.createElement("span");
  mark.textContent = field.value.slice(start, end) || "\u200b";
  mirror.append(field.value.slice(0, start), mark);
  container.append(mirror);
  const at = mark.getBoundingClientRect();
  const origin = mirror.getBoundingClientRect();
  mirror.remove();
  const box = field.getBoundingClientRect();
  return {
    left: box.left + at.left - origin.left - field.scrollLeft,
    top: box.top + at.top - origin.top - field.scrollTop,
    width: at.width,
    height: at.height,
    box,
  };
}

function controlCaret(field, container) {
  const caret = field.selectionStart ?? 0;
  const { left: x, top, height, box } = controlBox(field, caret, caret, container);
  const left = Math.min(Math.max(x, box.left), box.right);
  // A one-line input centres its text; under the whole field is close enough.
  if (field.tagName === "INPUT") return { left, top: box.top, bottom: box.bottom };
  return { left, top, bottom: Math.min(top + height, box.bottom) };
}

function controlText(field, length, skip, container) {
  const caret = field.selectionStart;
  if (caret === null || caret < length + skip) return null;
  const start = caret - skip - length;
  const { left, top, width, height, box } = controlBox(field, start, start + length, container);
  // A one-line input centres its text vertically.
  const y = field.tagName === "INPUT" ? box.top + (box.height - height) / 2 : top;
  // Scrolled out of the field: nothing to point at.
  if (left < box.left || left + width > box.right || y < box.top || y + height > box.bottom) return null;
  return { left, top: y, width, height };
}

function editableText(field, length, skip) {
  const selection = caretSelection(field);
  const node = selection?.focusNode;
  const offset = selection?.focusOffset;
  if (node?.nodeType !== Node.TEXT_NODE || offset < length + skip) return null;
  const range = document.createRange();
  range.setStart(node, offset - skip - length);
  range.setEnd(node, offset - skip);
  const rect = range.getBoundingClientRect();
  return rect.width ? { left: rect.left, top: rect.top, width: rect.width, height: rect.height } : null;
}

/**
 * Where the `length` characters that end `skip` characters before the caret are on screen
 * ({left, top, width, height}), or null when that cannot be told.
 */
export function textRect(field, length, skip, container) {
  return isTextControl(field)
    ? controlText(field, length, skip, container)
    : editableText(field, length, skip);
}

function editableCaret(field) {
  const selection = selectionOf(field);
  const range = selection?.rangeCount ? selection.getRangeAt(0) : null;
  const rect = range?.getClientRects()[0] ?? range?.getBoundingClientRect();
  if (rect && (rect.width || rect.height)) return { left: rect.left, top: rect.top, bottom: rect.bottom };
  // An empty line has no box; fall back to the field.
  const box = field.getBoundingClientRect();
  return { left: box.left, top: box.top, bottom: box.bottom };
}

/**
 * Where the caret is on screen ({left, top, bottom} in viewport pixels). `container` is where
 * the measuring copy of a text control may live for a moment (our own shadow root).
 */
export function caretRect(field, container) {
  return isTextControl(field) ? controlCaret(field, container) : editableCaret(field);
}
