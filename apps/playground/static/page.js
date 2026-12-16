// The text pages (privacy, about). The page's own script, loaded first, declares TEXTS with the
// same keys in kk, ru and en; every element with data-text="key" gets TEXTS[lang].key.
// The theme part runs at once, before the body is drawn; the language part when the page is ready.

function showLanguage(lang) {
  const texts = TEXTS[lang];
  document.title = texts.pageTitle;
  for (const node of document.querySelectorAll("[data-text]")) {
    node.textContent = texts[node.dataset.text];
  }
  markLanguage(lang, texts.languages);
}

if (readStored("theme") === "light") document.documentElement.dataset.theme = "light";

document.addEventListener("DOMContentLoaded", () => {
  showLanguage(pickLanguage());
  listenForLanguage(showLanguage);
});
