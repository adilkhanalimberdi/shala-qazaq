import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  DEFAULT_SERVER,
  isSiteOn,
  normalizeServer,
  originOfPattern,
  permissionFor,
  readState,
  sitePattern,
  turnedOnSites,
} from "../lib/settings.js";

describe("readState", () => {
  test("fills in defaults: the team's server, fix on space, no sites", () => {
    assert.deepEqual(readState(undefined), {
      server: DEFAULT_SERVER,
      paused: false,
      fixOnSpace: true,
      sites: {},
    });
  });

  test("ignores values of the wrong type", () => {
    const state = readState({ server: "ftp://x", paused: "yes", fixOnSpace: 0, sites: "all" });
    assert.deepEqual(state, readState({}));
  });
});

describe("isSiteOn", () => {
  const origin = "https://web.telegram.org";

  test("is off on every site by default", () => {
    assert.ok(!isSiteOn(readState({}), origin));
  });

  test("is on only where it was turned on, and not while paused", () => {
    const state = readState({ sites: { [origin]: true } });
    assert.ok(isSiteOn(state, origin));
    assert.ok(!isSiteOn(state, "https://example.com"));
    assert.ok(!isSiteOn({ ...state, paused: true }, origin));
  });

  test("never works on pages that are not web pages", () => {
    const state = readState({ sites: { null: true, "file://": true } });
    assert.ok(!isSiteOn(state, "null"));
    assert.ok(!isSiteOn(state, "file://"));
  });
});

describe("normalizeServer", () => {
  test("keeps only the origin", () => {
    assert.equal(normalizeServer(" http://127.0.0.1:8765/ "), "http://127.0.0.1:8765");
    assert.equal(normalizeServer("https://name-user.hf.space/api"), "https://name-user.hf.space");
    assert.equal(normalizeServer("http://localhost:9000"), "http://localhost:9000");
  });

  test("refuses plain http to other computers, passwords and other schemes", () => {
    for (const address of [
      "http://example.com",
      "http://192.168.1.5:8765",
      "https://user:secret@example.com",
      "ftp://example.com",
      "javascript:alert(1)",
      "not a url",
      "",
      null,
    ]) {
      assert.equal(normalizeServer(address), null, String(address));
    }
  });
});

describe("permissionFor", () => {
  test("needs nothing for the team's server, the only one in the manifest", () => {
    assert.equal(permissionFor(DEFAULT_SERVER), null);
  });

  test("asks for a server on this computer when it is typed", () => {
    assert.equal(permissionFor("http://127.0.0.1:8765"), "http://127.0.0.1/*");
    assert.equal(permissionFor("http://localhost:8765"), "http://localhost/*");
  });

  test("asks for any other server", () => {
    assert.equal(permissionFor("https://example.com"), "https://example.com/*");
    assert.equal(permissionFor("https://name-user.hf.space"), "https://name-user.hf.space/*");
    assert.equal(permissionFor("http://127.0.0.1:9000"), "http://127.0.0.1/*");
  });
});

describe("site patterns", () => {
  test("a site's pattern covers its pages and maps back to the site", () => {
    assert.equal(sitePattern("https://web.whatsapp.com"), "https://web.whatsapp.com/*");
    // Firefox's patterns cannot hold a port; without one they cover every port.
    assert.equal(sitePattern("http://localhost:3000"), "http://localhost/*");
    assert.equal(originOfPattern("https://web.whatsapp.com/*"), "https://web.whatsapp.com");
    assert.equal(originOfPattern("http://localhost:3000/*"), "http://localhost:3000");
  });

  test("wide or odd patterns are not a site", () => {
    for (const pattern of ["https://*/*", "http://*.example.com/*", "<all_urls>", "file:///*", 5]) {
      assert.equal(originOfPattern(pattern), null, String(pattern));
    }
  });

  test("only sites switched on with a web address count", () => {
    const sites = { "https://b.kz": true, "https://a.kz": true, "https://off.kz": false };
    assert.deepEqual(turnedOnSites({ ...sites, "chrome://settings": true }), [
      "https://a.kz",
      "https://b.kz",
    ]);
    assert.deepEqual(turnedOnSites(null), []);
  });
});
