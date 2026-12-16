// The extension's own pages (popup, welcome) in Kazakh, Russian and English. Elements with
// data-text="key" get texts[lang].key; the chosen language is kept in chrome.storage.local.

export const LANGUAGES = ["kk", "ru", "en"];

/**
 * The language to show: the one the writer chose, else the first browser language we have,
 * else English.
 */
export function pickLanguage(stored, browserLanguages) {
  if (LANGUAGES.includes(stored)) return stored;
  const preferred = browserLanguages.map((tag) => tag.slice(0, 2).toLowerCase());
  return preferred.find((code) => LANGUAGES.includes(code)) ?? "en";
}

/** Put `texts` (one language) into every [data-text] element under `root`. */
export function applyTexts(root, texts) {
  for (const node of root.querySelectorAll("[data-text]")) {
    node.textContent = texts[node.dataset.text];
  }
}

/** Mark the pressed button of a [data-lang] switcher. */
export function markLanguage(root, lang) {
  root.documentElement.lang = lang;
  for (const button of root.querySelectorAll("[data-lang]")) {
    button.setAttribute("aria-pressed", button.dataset.lang === lang);
  }
}

/** The stored language, or the browser's. */
export async function loadLanguage() {
  const { lang } = await chrome.storage.local.get("lang");
  return pickLanguage(lang, navigator.languages);
}

/** Wire the [data-lang] buttons: `show(lang)` redraws the page, the choice is stored. */
export function listenForLanguage(root, show) {
  for (const button of root.querySelectorAll("[data-lang]")) {
    button.addEventListener("click", () => {
      chrome.storage.local.set({ lang: button.dataset.lang });
      show(button.dataset.lang);
    });
  }
}
