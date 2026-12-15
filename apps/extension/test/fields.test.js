import assert from "node:assert/strict";
import { describe, test } from "node:test";

import { editingHost, isEligibleField } from "../lib/fields.js";

// Just enough of a DOM element for the checks.
function element(tagName, { attributes = {}, off = false, parent = null, ...props } = {}) {
  return {
    tagName,
    parentElement: parent,
    readOnly: false,
    disabled: false,
    isContentEditable: false,
    ...props,
    getAttribute: (name) => attributes[name] ?? null,
    closest: (selector) => (selector === "[data-shala-off]" && off ? {} : null),
  };
}

describe("isEligibleField", () => {
  test("works in text areas, text inputs and editable elements", () => {
    assert.ok(isEligibleField(element("TEXTAREA")));
    assert.ok(isEligibleField(element("INPUT", { type: "text" })));
    assert.ok(isEligibleField(element("DIV", { isContentEditable: true })));
  });

  test("skips other input types", () => {
    for (const type of ["password", "email", "number", "tel", "url", "search", "hidden"]) {
      assert.ok(!isEligibleField(element("INPUT", { type })), type);
    }
  });

  test("skips fields for passwords, codes and cards", () => {
    for (const autocomplete of [
      "current-password",
      "new-password",
      "one-time-code",
      "cc-number",
      "billing cc-csc",
      "CC-EXP",
    ]) {
      const field = element("INPUT", { type: "text", attributes: { autocomplete } });
      assert.ok(!isEligibleField(field), autocomplete);
    }
    assert.ok(isEligibleField(element("INPUT", { type: "text", attributes: { autocomplete: "off" } })));
  });

  test("skips fields inside [data-shala-off], read-only and disabled ones", () => {
    assert.ok(!isEligibleField(element("TEXTAREA", { off: true })));
    assert.ok(!isEligibleField(element("DIV", { isContentEditable: true, off: true })));
    assert.ok(!isEligibleField(element("TEXTAREA", { readOnly: true })));
    assert.ok(!isEligibleField(element("INPUT", { type: "text", disabled: true })));
  });

  test("skips plain elements and nothing", () => {
    assert.ok(!isEligibleField(element("DIV")));
    assert.ok(!isEligibleField(null));
    assert.ok(!isEligibleField(undefined));
  });
});

describe("editingHost", () => {
  test("climbs to the outermost editable element", () => {
    const host = element("DIV", { isContentEditable: true, parent: element("BODY") });
    const paragraph = element("P", { isContentEditable: true, parent: host });
    const bold = element("B", { isContentEditable: true, parent: paragraph });
    assert.equal(editingHost(bold), host);
  });

  test("leaves other elements as they are", () => {
    const textarea = element("TEXTAREA");
    assert.equal(editingHost(textarea), textarea);
    assert.equal(editingHost(null), null);
  });
});
