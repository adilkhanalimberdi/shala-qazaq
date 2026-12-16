"use strict";

// Language and stored choices shared by every page of the site (keyboard, privacy, about).
// Every page speaks kk, ru and en; the choice is kept in localStorage "lang".

const LANGUAGES = ["kk", "ru", "en"];

/** A value saved as JSON in localStorage, or `fallback` when it is missing or broken. */
function readStored(key, fallback = null) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch (error) {
    // A broken stored value only means the default.
    console.warn("shala-qazaq:", key, error.name);
    return fallback;
  }
}

/** The language the writer chose, else the first browser language we have, else Russian. */
function pickLanguage() {
  const chosen = readStored("lang");
  if (LANGUAGES.includes(chosen)) return chosen;
  const preferred = navigator.languages.map((tag) => tag.slice(0, 2).toLowerCase());
  return preferred.find((code) => LANGUAGES.includes(code)) ?? "ru";
}

/** Put `lang` on the page and on the switcher; `label` names the switcher for screen readers. */
function markLanguage(lang, label) {
  document.documentElement.lang = lang;
  document.querySelector(".languages")?.setAttribute("aria-label", label);
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.setAttribute("aria-pressed", button.dataset.lang === lang);
  }
}

/** Wire the [data-lang] buttons: the choice is stored, then `show(lang)` redraws the page. */
function listenForLanguage(show) {
  for (const button of document.querySelectorAll("[data-lang]")) {
    button.addEventListener("click", () => {
      localStorage.setItem("lang", JSON.stringify(button.dataset.lang));
      show(button.dataset.lang);
    });
  }
}
