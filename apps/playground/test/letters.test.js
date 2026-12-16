// node --test apps/playground/test
const assert = require("node:assert/strict");
const { describe, test } = require("node:test");
const { changedLetters } = require("../static/letters.js");

describe("changedLetters", () => {
  test("marks only the restored Kazakh letters", () => {
    assert.deepEqual(changedLetters("калай", "қалай"), [["қ", true], ["алай", false]]);
    assert.deepEqual(changedLetters("жаксы", "жақсы"), [["жа", false], ["қ", true], ["сы", false]]);
  });

  test("marks an inserted letter", () => {
    assert.deepEqual(changedLetters("отрмын", "отырмын"), [["от", false], ["ы", true], ["рмын", false]]);
  });

  test("keeps the case of the result and ignores case when comparing", () => {
    assert.deepEqual(changedLetters("Калай", "Қалай"), [["Қ", true], ["алай", false]]);
    assert.deepEqual(changedLetters("калай", "Калай"), [["Калай", false]]);
  });

  test("handles a whole new word and an empty one", () => {
    assert.deepEqual(changedLetters("крч", "короче"), [["к", false], ["о", true], ["р", false], ["о", true], ["ч", false], ["е", true]]);
    assert.deepEqual(changedLetters("", "сен"), [["сен", true]]);
    assert.deepEqual(changedLetters("сен", ""), []);
  });
});
