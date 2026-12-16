// node --test apps/playground/test
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { SITE_TEXTS } = require("../static/texts.js");

// Every key path ("sections.when", "switches.autocorrect") of a nested texts object.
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
  // Every quoted name in the GROUPS list, minus the section ids.
  const lists = script.slice(script.indexOf("const GROUPS"), script.indexOf("const RANGES"));
  const sections = ["main", "when", "leave", "hints"];
  const settings = [...lists.matchAll(/"([a-z_]+)"/g)]
    .map((match) => match[1])
    .filter((name) => !sections.includes(name));
  // No setting is lost between the list on the page and the defaults.
  const defaults = script.slice(script.indexOf("const DEFAULTS"), script.indexOf("const PRESETS"));
  const names = [...defaults.matchAll(/(\w+): /g)].map((match) => match[1]);
  assert.deepEqual([...settings].sort(), names.sort());
  for (const lang of Object.keys(SITE_TEXTS)) {
    const texts = SITE_TEXTS[lang];
    for (const key of keys) assert.ok(texts[key], `${lang}.${key}`);
    for (const name of settings) {
      assert.equal((texts.switches[name] ?? texts.ranges[name]).length, 2, `${lang}.${name}`);
    }
    for (const id of sections) assert.ok(texts.sections[id], `${lang}.sections.${id}`);
    for (const id of ["phone", "bold", "hints", "off"]) assert.equal(texts.presets[id].length, 2, `${lang}.presets.${id}`);
  }
});
