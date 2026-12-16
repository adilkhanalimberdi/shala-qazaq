// Runs only on sites the writer turned on and allowed (background.js registers it, and starts it
// in tabs that were already open). It loads the keyboard code while the site is on.
// A classic script, because content scripts cannot be modules.
"use strict";

(() => {
  // Started again in an open tab when a site is turned off and on: once is enough.
  if (globalThis.shalaQazaqStarted) return;
  globalThis.shalaQazaqStarted = true;
  const origin = location.origin;
  let loading = null;

  // Same rule as `isSiteOn` in lib/settings.js; the keyboard checks it again with that function.
  async function isOn() {
    const { sites, paused } = await chrome.storage.local.get(["sites", "paused"]);
    return paused !== true && sites?.[origin] === true;
  }

  async function wake() {
    // `loading` is checked again: another wake may have started while this one waited.
    if (loading || !(await isOn()) || loading) return;
    loading = import(chrome.runtime.getURL("content/main.js"));
    const keyboard = await loading;
    keyboard.start(origin);
  }

  function report(error) {
    console.warn("shala-qazaq: could not start:", error.name);
  }

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && (changes.sites || changes.paused)) wake().catch(report);
  });
  wake().catch(report);
})();
