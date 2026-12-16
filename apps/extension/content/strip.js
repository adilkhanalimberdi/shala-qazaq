// The suggestion strip under the caret. It lives in a closed shadow root: page CSS cannot
// reach inside, and its own CSS cannot leak out.

// The site's suggestion strip (apps/playground/static/app.css .suggestions), light and dark.
// Page fonts cannot reach a shadow root without leaking into the page, so it uses the system font.
const CSS = `
:host { all: initial; }
.bar {
  --raised: #ffffff; --line: #e5e7ea; --strong: #c3c7cd; --ink: #15171a; --quiet: #5a606a;
  --green: #067a52; --on-green: #ffffff;
  position: fixed;
  display: flex;
  gap: 2px;
  max-width: min(560px, calc(100vw - 8px));
  padding: 4px;
  border: 1px solid var(--strong);
  border-radius: 10px;
  background: var(--raised);
  color: var(--ink);
  box-shadow: 0 12px 32px rgb(0 0 0 / 0.18);
  font: 15px/1.4 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  overflow: hidden;
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  .bar {
    --raised: #1c1f23; --line: #2a2e34; --strong: #4a4f57; --ink: #f4f5f6; --quiet: #a1a7b0;
    --green: #34d59a; --on-green: #04140d;
    box-shadow: 0 12px 32px rgb(0 0 0 / 0.35);
    color-scheme: dark;
  }
}
.bar[hidden] { display: none; }
button {
  all: unset;
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  padding: 3px 12px;
  border-radius: 6px;
  white-space: nowrap;
  cursor: pointer;
}
button:hover { background: var(--line); }
button:first-child { background: var(--green); color: var(--on-green); font-weight: 500; }
.key { color: var(--quiet); font-size: 11px; font-variant-numeric: tabular-nums; }
button:first-child .key { color: inherit; opacity: 0.7; }
.flash {
  /* Over the page's text, not behind it as on the site: see-through, or the word is hidden. */
  --tint: rgb(6 122 82 / 0.16); --green: #067a52;
  position: fixed;
  border-radius: 6px;
  background: var(--tint);
  box-shadow: inset 0 -2px var(--green);
  pointer-events: none;
  animation: flash 1.8s ease-out forwards;
}
@media (prefers-color-scheme: dark) {
  .flash { --tint: rgb(52 213 154 / 0.2); --green: #34d59a; }
}
@media (prefers-reduced-motion: reduce) {
  .flash { animation-timing-function: steps(1, end); }
}
@keyframes flash {
  0%, 40% { opacity: 1; }
  100% { opacity: 0; }
}
`;

const GAP = 6;
const EDGE = 4;

function adoptStyles(root) {
  // A constructed sheet is not inline CSS, so a strict page CSP does not block it.
  try {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(CSS);
    root.adoptedStyleSheets = [sheet];
  } catch (error) {
    console.warn("shala-qazaq: falling back to a style element:", error.name);
    const style = document.createElement("style");
    style.textContent = CSS;
    root.append(style);
  }
}

export class Strip {
  #host = document.createElement("shala-qazaq-strip");
  #root = this.#host.attachShadow({ mode: "closed" });
  #bar = document.createElement("div");
  #onPick;

  /** `onPick(index)` runs when an item is clicked. */
  constructor(onPick) {
    this.#onPick = onPick;
    // Inline !important beats any page rule that matches the host element.
    for (const [name, value] of [["all", "initial"], ["position", "fixed"], ["top", "0"],
      ["left", "0"], ["width", "0"], ["height", "0"], ["z-index", "2147483647"]]) {
      this.#host.style.setProperty(name, value, "important");
    }
    adoptStyles(this.#root);
    this.#bar.className = "bar";
    this.#bar.hidden = true;
    this.#bar.setAttribute("role", "listbox");
    this.#bar.setAttribute("aria-label", "Shala Qazaq");
    // Keep the caret in the field while an item is pressed.
    this.#bar.addEventListener("mousedown", (event) => event.preventDefault());
    this.#root.append(this.#bar);
  }

  get visible() {
    return !this.#bar.hidden;
  }

  /** A place inside the strip's shadow root for measuring copies of a field. */
  get scratch() {
    this.#mount();
    return this.#root;
  }

  /** Whether an event happened inside the strip. */
  owns(event) {
    return event.composedPath().includes(this.#host);
  }

  #mount() {
    if (!this.#host.isConnected) document.documentElement.append(this.#host);
  }

  /** Show `items` ({word, kind}) under `caret` ({left, top, bottom}). */
  show(items, caret) {
    this.#mount();
    this.#bar.replaceChildren(...items.map((item, index) => this.#button(item, index)));
    this.#bar.hidden = false;
    this.place(caret);
  }

  #button(item, index) {
    const button = document.createElement("button");
    button.type = "button";
    button.tabIndex = -1;
    button.setAttribute("role", "option");
    const key = document.createElement("span");
    key.className = "key";
    key.textContent = String(index + 1);
    button.append(key, item.word);
    button.title = index === 0 ? "Tab, Alt+1" : `Alt+${index + 1}`;
    button.addEventListener("click", () => this.#onPick(index));
    return button;
  }

  /** Move the strip under the caret, or above it when there is no room below. */
  place(caret) {
    const { offsetWidth: width, offsetHeight: height } = this.#bar;
    let top = caret.bottom + GAP;
    if (top + height > innerHeight - EDGE) top = Math.max(EDGE, caret.top - height - GAP);
    const left = Math.max(EDGE, Math.min(caret.left - 10, innerWidth - width - EDGE));
    this.#bar.style.left = `${left}px`;
    this.#bar.style.top = `${top}px`;
  }

  hide() {
    this.#bar.hidden = true;
    this.#bar.replaceChildren();
  }

  /**
   * A short glow over `rect` ({left, top, width, height}), a word the extension just changed.
   * It fades out by itself; only one is shown at a time.
   */
  flash(rect) {
    this.unflash();
    if (!rect) return;
    this.#mount();
    const flash = document.createElement("div");
    flash.className = "flash";
    for (const name of ["left", "top", "width", "height"]) flash.style[name] = `${rect[name]}px`;
    flash.addEventListener("animationend", () => flash.remove());
    this.#root.append(flash);
  }

  /** Take the glow away at once (the page scrolled or the word changed again). */
  unflash() {
    this.#root.querySelector(".flash")?.remove();
  }

  /** Take the strip off the page. */
  remove() {
    this.hide();
    this.unflash();
    this.#host.remove();
  }
}
