# Synthetic test by rule

200 sentences of the Kazakh reference text were held out. The word list and the language model were
rebuilt without them. Every word is spoiled by a rule, and the systems have to get it back. Nothing
was tuned on these sentences.

| Rule | How a word is spoiled |
|---|---|
| no Kazakh letters | `қ → к`, `і → и`, ... |
| no Kazakh letters, chat | the same, but `і → ы` |
| random typo | 15% of words of 4+ letters: one letter dropped, doubled, swapped or neighbouring key |

2 310 words. Misspelled: 1 489 for the letter rules, 315 for typos.

## Results

v3 is the system without the back-off, v4 adds the public word counts and the stem + ending
restoration (`research/coverage`), v5 (chosen on dev) also replaces an unknown word by its best
suggestion when that is one edit away. After the final test the keyboard runs v4 by default and
the one-edit rule is a switch (`research/autocorrect`, `docs/decisions.md`). The public counts have the held-out sentences removed.

| Rule | System | top-1 | top-3 | Accuracy | Change precision | Correct words broken |
|---|---|---|---|---|---|---|
| no Kazakh letters | B1: nearest known word | 53.6% | 67.2% | 58.6% | 49.2% | 12.4% |
| | v3 | 82.8% | 83.5% | 88.5% | 98.2% | 0.6% |
| | v4 | 94.1% | 94.8% | 95.8% | 98.1% | 0.6% |
| | **v5 (chosen on dev)** | **94.1%** | **94.8%** | 95.5% | 97.6% | 1.5% |
| chat (`і → ы`) | B1: nearest known word | 52.8% | 66.1% | 58.5% | 48.0% | 12.4% |
| | v3 | 82.7% | 83.5% | 88.4% | 98.0% | 0.6% |
| | v4 | 93.8% | 94.6% | 95.5% | 97.8% | 0.6% |
| | **v5 (chosen on dev)** | **93.8%** | **94.6%** | 95.2% | 97.2% | 1.5% |
| random typo | B1: nearest known word | 65.7% | **75.6%** | 82.5% | 33.8% | 14.4% |
| | v3 | **67.0%** | 74.0% | 90.7% | **91.5%** | 0.4% |
| | v4 | 66.7% | 74.0% | 90.6% | 90.4% | 0.4% |
| | **v5 (chosen on dev)** | 66.7% | 74.0% | **93.8%** | 84.4% | 0.9% |

Changing nothing gives accuracy 35.5% on the letter rules and 86.4% on typos. `results.json` has
every system.

## What it shows

- Letter restoration on unseen text: v4 and v5 are 40 points above the baseline at top-1.
- The back-off adds 11 points over v3 and breaks no more correct words.
- `і → ы` costs almost nothing.
- Typos: the back-off does not help. v4 is about even with the baseline at top-1 and behind at
  top-3.
- The one-edit rule of v5 fixes 60% of the typos by itself instead of 33%, and the text ends up
  right in 93.8% of words instead of 90.6%. It costs a few correct words: 0.9% instead of 0.4% on
  typos, 1.5% instead of 0.6% on the letter rules, where rare formal words are unknown.
- The baseline breaks one correct word in seven. On typos its text ends up worse than untouched
  text (82.5% against 86.4%).
- These sentences are formal text, not chat. The numbers do not replace the chat test.

## Run

```bash
uv run --project packages/qazaq_nlp python research/synthetic/eval_synthetic.py
```

It takes about half an hour, almost all of it in the baseline.
