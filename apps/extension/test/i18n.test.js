import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, test } from "node:test";

import { LANGUAGES, pickLanguage } from "../lib/i18n.js";
import { POPUP_TEXTS } from "../lib/popup-texts.js";
import { WELCOME_TEXTS } from "../lib/welcome-texts.js";

describe("pickLanguage", () => {
  test("keeps the writer's choice", () => {
    assert.equal(pickLanguage("kk", ["en-US"]), "kk");
  });

  test("falls back to the first browser language we have", () => {
    assert.equal(pickLanguage(undefined, ["de-DE", "ru-RU", "en"]), "ru");
    assert.equal(pickLanguage("xx", ["KK"]), "kk");
  });

  test("ends with English", () => {
    assert.equal(pickLanguage(undefined, ["de", "fr"]), "en");
    assert.equal(pickLanguage(null, []), "en");
  });
});

describe("page texts", () => {
  for (const [page, texts] of [["popup", POPUP_TEXTS], ["welcome", WELCOME_TEXTS]]) {
    test(`${page} has every text in every language`, () => {
      const html = readFileSync(new URL(`../${page}.html`, import.meta.url), "utf-8");
      const used = [...html.matchAll(/data-text="(\w+)"/g)].map((match) => match[1]);
      assert.deepEqual(Object.keys(texts).sort(), [...LANGUAGES].sort());
      const keys = Object.keys(texts.en).sort();
      for (const lang of LANGUAGES) {
        assert.deepEqual(Object.keys(texts[lang]).sort(), keys, lang);
        for (const key of used) assert.ok(texts[lang][key], `${lang}.${key}`);
      }
    });
  }
});
