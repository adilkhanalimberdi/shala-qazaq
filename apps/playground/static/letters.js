"use strict";

/**
 * `to` split into runs of letters kept from `from` and letters that are new: [[text, isNew], ...].
 * Kept letters follow the longest common subsequence, so калай → қалай marks only the қ.
 */
function changedLetters(from, to) {
  const a = [...from.toLowerCase()];
  const b = [...to];
  const lower = [...to.toLowerCase()];
  // common[i][j]: the longest common subsequence of a[i:] and b[j:].
  const common = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      common[i][j] = a[i] === lower[j]
        ? common[i + 1][j + 1] + 1
        : Math.max(common[i + 1][j], common[i][j + 1]);
    }
  }
  const runs = [];
  const push = (char, isNew) => {
    const last = runs.at(-1);
    if (last && last[1] === isNew) last[0] += char;
    else runs.push([char, isNew]);
  };
  let i = 0;
  for (let j = 0; j < b.length; j++) {
    while (i < a.length && a[i] !== lower[j] && common[i + 1][j] >= common[i][j + 1]) i++;
    if (i < a.length && a[i] === lower[j]) {
      push(b[j], false);
      i++;
    } else {
      push(b[j], true);
    }
  }
  return runs;
}

if (typeof module !== "undefined") module.exports = { changedLetters };
