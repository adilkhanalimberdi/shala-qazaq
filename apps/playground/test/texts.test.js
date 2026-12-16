// node --test apps/playground/test
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { SITE_TEXTS } = require("../static/texts.js");

// Every key path ("tabs.fine", "switches.autocorrect") of a nested texts object.
function paths(value, prefix = "") {
  if (typeof value !== "object" || Array.isArray(value)) return [prefix];
  return Object.entries(value).flatMap(([key, inner]) => paths(inner, prefix ? `${prefix}.${key}` : key));
}

test("every language has the same texts", () => {
  assert.deepEqual(Object.keys(SITE_TEXTS), ["kk", "ru", "en"]);
  const expected = paths(SITE_TEXTS.ru).sort();
  for (const lang of ["kk", "en"]) assert.deepEqual(paths(SITE_TEXTS[lang]).sort(), expected, lang);
});

test("the page and the script ask only for texts that exist", () => {
  const html = readFileSync(join(__dirname, "../static/index.html"), "utf-8");
  const script = readFileSync(join(__dirname, "../static/app.js"), "utf-8");
  const keys = [...html.matchAll(/data-(?:text|label)="(\w+)"/g)].map((match) => match[1]);
  // Every quoted name in the GROUPS and RANGES lists, minus the tab ids.
  const lists = script.slice(script.indexOf("const GROUPS"), script.indexOf("const DEFAULTS"));
  const tabs = ["autocorrect", "suggestions", "fine"];
  const settings = [...lists.matchAll(/"([a-z_]+)"/g)]
    .map((match) => match[1])
    .filter((name) => !tabs.includes(name) || name === "autocorrect");
  for (const lang of Object.keys(SITE_TEXTS)) {
    const texts = SITE_TEXTS[lang];
    for (const key of keys) assert.ok(texts[key], `${lang}.${key}`);
    for (const name of settings) {
      assert.equal((texts.switches[name] ?? texts.ranges[name]).length, 2, `${lang}.${name}`);
    }
    for (const id of ["autocorrect", "suggestions", "fine"]) assert.ok(texts.tabs[id], `${lang}.tabs.${id}`);
    for (const id of ["phone", "hints", "bold", "off"]) assert.ok(texts.presets[id], `${lang}.presets.${id}`);
  }
});
