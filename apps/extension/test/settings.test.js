import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  DEFAULT_SERVER,
  isSiteOn,
  normalizeServer,
  permissionFor,
  readState,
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
  test("needs nothing for servers in the manifest", () => {
    assert.equal(permissionFor(DEFAULT_SERVER), null);
    assert.equal(permissionFor("http://127.0.0.1:8765"), null);
    assert.equal(permissionFor("http://localhost:8765"), null);
    assert.equal(permissionFor("https://name-user.hf.space"), null);
  });

  test("asks for any other server", () => {
    assert.equal(permissionFor("https://example.com"), "https://example.com/*");
    assert.equal(permissionFor("https://hf.space.evil.com"), "https://hf.space.evil.com/*");
    assert.equal(permissionFor("http://127.0.0.1:9000"), "http://127.0.0.1/*");
  });
});
