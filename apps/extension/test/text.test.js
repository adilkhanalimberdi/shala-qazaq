import assert from "node:assert/strict";
import { describe, test } from "node:test";

import {
  contextOf,
  correctionRequest,
  MAX_CONTEXT,
  planAccept,
  planCorrection,
  shouldReplace,
  stripItems,
  UndoState,
  wordAtEnd,
} from "../lib/text.js";

// Apply a plan the way the content script does: cut `remove` characters, then insert.
function apply(before, plan) {
  return before.slice(0, before.length - plan.remove) + plan.insert;
}

const FIX = { word: "калай", result: "қалай", reason: "letters", options: [] };

describe("wordAtEnd", () => {
  test("finds the word at the caret", () => {
    assert.equal(wordAtEnd("сен калай"), "калай");
    assert.equal(wordAtEnd("қалай-ақ"), "қалай-ақ");
    assert.equal(wordAtEnd("don't"), "don't");
  });

  test("is empty after a space, a digit or punctuation", () => {
    for (const text of ["калай ", "калай,", "abc1", "", "-"]) assert.equal(wordAtEnd(text), "");
  });
});

describe("contextOf", () => {
  test("sends only the current line", () => {
    assert.equal(contextOf("первая строка\nсен калай"), "сен калай");
    assert.equal(contextOf("строка\n"), "");
  });

  test("keeps the last 300 characters and drops a word cut in half", () => {
    const long = `${"а".repeat(50)} ${"сөз ".repeat(100)}калай`;
    const sent = contextOf(long);
    assert.ok(sent.length <= MAX_CONTEXT);
    assert.ok(sent.endsWith("калай"));
    assert.ok(sent.startsWith("сөз "));
  });

  test("keeps one very long word as it is, cut to the limit", () => {
    assert.equal(contextOf("ы".repeat(400)).length, MAX_CONTEXT);
  });
});

describe("correctionRequest", () => {
  test("asks about the word before the space, without the space", () => {
    assert.equal(correctionRequest("сен калай "), "сен калай");
  });

  test("asks nothing without a word before the space", () => {
    for (const text of ["калай", "калай  ", "123 ", "калай, ", " "]) {
      assert.equal(correctionRequest(text), null, text);
    }
  });
});

describe("shouldReplace", () => {
  test("replaces only for a real change", () => {
    assert.ok(shouldReplace(FIX));
    assert.ok(!shouldReplace({ ...FIX, reason: "keep_known" }));
    assert.ok(!shouldReplace({ ...FIX, result: "калай" }));
    assert.ok(!shouldReplace({ ...FIX, result: "" }));
    assert.ok(!shouldReplace({ error: "bad_request" }));
    assert.ok(!shouldReplace(null));
  });
});

describe("planCorrection", () => {
  test("replaces the word and keeps the space", () => {
    const plan = planCorrection("сен калай ", "сен калай", FIX);
    assert.equal(apply("сен калай ", plan), "сен қалай ");
  });

  test("does nothing when the writer typed on before the answer came", () => {
    assert.equal(planCorrection("сен калай ж", "сен калай", FIX), null);
    assert.equal(planCorrection("сен калай", "сен калай", FIX), null);
    assert.equal(planCorrection("сен калайы ", "сен калай", FIX), null);
  });

  test("does nothing when the server saw a different word", () => {
    assert.equal(planCorrection("сен калай ", "сен калай", { ...FIX, word: "алай" }), null);
  });
});

describe("planAccept", () => {
  test("a fix or a completion replaces the word being typed", () => {
    assert.equal(apply("сен кал", planAccept("сен кал", { word: "қалай", kind: "complete" })), "сен қалай");
    assert.equal(apply("калай", planAccept("калай", { word: "қалай", kind: "fix" })), "қалай");
  });

  test("a next word comes with a space, and a space before it if missing", () => {
    assert.equal(apply("сен ", planAccept("сен ", { word: "қалай", kind: "next" })), "сен қалай ");
    assert.equal(apply("сен", planAccept("сен", { word: "қалай", kind: "next" })), "сен қалай ");
    assert.equal(apply("", planAccept("", { word: "сәлем", kind: "next" })), "сәлем ");
  });
});

describe("stripItems", () => {
  test("keeps at most three well-formed items", () => {
    const answer = {
      items: [
        { word: "қалай", kind: "fix" },
        { word: "", kind: "complete" },
        { word: "x", kind: "other" },
        { word: "қала", kind: "complete" },
        { word: "қалам", kind: "complete" },
        { word: "қалады", kind: "complete" },
      ],
    };
    assert.deepEqual(
      stripItems(answer).map((item) => item.word),
      ["қалай", "қала", "қалам"],
    );
    assert.deepEqual(stripItems({ error: "x" }), []);
  });
});

describe("UndoState", () => {
  test("Backspace right after a replacement puts the typed word back, once", () => {
    const undo = new UndoState();
    undo.record("сен қалай ", "калай", "қалай");
    const plan = undo.planBackspace("сен қалай ");
    assert.equal(apply("сен қалай ", plan), "сен калай ");
    undo.undone();
    assert.equal(undo.planBackspace("сен калай "), null);
    assert.equal(undo.planBackspace("сен қалай "), null);
  });

  test("Backspace works as usual once the text moved on", () => {
    const undo = new UndoState();
    undo.record("сен қалай ", "калай", "қалай");
    assert.equal(undo.planBackspace("сен қалай ж"), null);
    undo.clear();
    assert.equal(undo.planBackspace("сен қалай "), null);
  });

  test("a word taken back is left alone until the field changes", () => {
    const undo = new UndoState();
    undo.record("қалай ", "калай", "қалай");
    undo.undone();
    assert.ok(undo.isKept("калай"));
    assert.ok(!undo.isKept("менин"));
    assert.ok(!undo.isKept(""));
    undo.reset();
    assert.ok(!undo.isKept("калай"));
  });
});
