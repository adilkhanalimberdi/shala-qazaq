// The text pages (privacy, about). The page's own script, loaded first, declares TEXTS with the
// same keys in kk, ru and en; every element with data-text="key" gets TEXTS[lang].key.
// The theme part runs at once, before the body is drawn; the language part when the page is ready.

function readStored(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch (error) {
    // A broken stored value only means the default.
    console.warn("page:", key, error.name);
    return null;
  }
}

// The language stored by the switcher, else the first browser language we have, else Russian.
function pickLanguage() {
  const stored = readStored("lang");
  if (stored in TEXTS) return stored;
  const preferred = navigator.languages.map((tag) => tag.slice(0, 2).toLowerCase());
  return preferred.find((code) => code in TEXTS) ?? "ru";
}

function showLanguage(lang) {
  const texts = TEXTS[lang];
  document.documentElement.lang = lang;
  document.title = texts.pageTitle;
  for (const node of document.querySelectorAll("[data-text]")) {
    node.textContent = texts[node.dataset.text];
  }
  document.querySelector(".languages").setAttribute("aria-label", texts.languages);
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.setAttribute("aria-pressed", button.dataset.lang === lang);
  }
}

if (readStored("theme") === "light") document.documentElement.dataset.theme = "light";

document.addEventListener("DOMContentLoaded", () => {
  showLanguage(pickLanguage());
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.addEventListener("click", () => {
      localStorage.setItem("lang", JSON.stringify(button.dataset.lang));
      showLanguage(button.dataset.lang);
    });
  }
});
