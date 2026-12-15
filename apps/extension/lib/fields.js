// Which fields the extension may read. Anything private is left alone.

// `autocomplete` tokens of fields that hold secrets or payment data.
const PRIVATE_AUTOCOMPLETE = new Set(["one-time-code", "current-password", "new-password"]);

function hasPrivateAutocomplete(element) {
  const tokens = (element.getAttribute("autocomplete") ?? "").toLowerCase().split(/\s+/);
  return tokens.some((token) => token.startsWith("cc-") || PRIVATE_AUTOCOMPLETE.has(token));
}

/**
 * Whether the extension may work in `element`: a `<textarea>`, an `<input type="text">` or an
 * editable element, not read-only, not marked private and not inside `[data-shala-off]`.
 */
export function isEligibleField(element) {
  if (!element || typeof element.getAttribute !== "function") return false;
  if (element.closest("[data-shala-off]")) return false;
  if (hasPrivateAutocomplete(element)) return false;
  const tag = element.tagName;
  if (tag === "TEXTAREA" || tag === "INPUT") {
    // `type` reads "text" also when the attribute is missing or unknown.
    if (tag === "INPUT" && element.type !== "text") return false;
    return !element.readOnly && !element.disabled;
  }
  return element.isContentEditable === true;
}

/** The element that owns the editing for `element`: the outermost editable ancestor. */
export function editingHost(element) {
  if (!element?.isContentEditable) return element;
  let host = element;
  while (host.parentElement?.isContentEditable) host = host.parentElement;
  return host;
}
