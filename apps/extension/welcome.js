import { applyTexts, listenForLanguage, loadLanguage, markLanguage } from "./lib/i18n.js";
import { WELCOME_TEXTS } from "./lib/welcome-texts.js";

function showLanguage(lang) {
  const texts = WELCOME_TEXTS[lang];
  applyTexts(document, texts);
  markLanguage(document, lang);
  document.title = texts.pageTitle;
  document.querySelector(".languages").setAttribute("aria-label", texts.languages);
}

async function init() {
  showLanguage(await loadLanguage());
  listenForLanguage(document, showLanguage);
}

init()
  .catch((error) => {
    console.warn("shala-qazaq: welcome page:", error.name);
    showLanguage("en");
  })
  .finally(() => {
    document.body.dataset.ready = "";
  });
