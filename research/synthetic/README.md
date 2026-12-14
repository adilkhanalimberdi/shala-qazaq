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

| Rule | System | top-1 | top-3 | Accuracy | Change precision | Correct words broken |
|---|---|---|---|---|---|---|
| no Kazakh letters | B1: nearest known word | 53.0% | 67.3% | 58.1% | 48.0% | 12.4% |
| | **v3 (default)** | **82.9%** | **83.6%** | **88.5%** | **98.3%** | **0.6%** |
| chat (`і → ы`) | B1: nearest known word | 52.4% | 65.6% | 58.3% | 47.8% | 12.4% |
| | **v3 (default)** | **82.8%** | **83.6%** | **88.4%** | **98.1%** | **0.6%** |
| random typo | B1: nearest known word | 66.3% | **76.2%** | 82.6% | 34.0% | 14.4% |
| | v2: weighted distance order | 65.4% | 72.7% | 90.7% | 91.5% | 0.4% |
| | **v3 (default)** | **67.0%** | 74.0% | **90.7%** | **91.5%** | **0.4%** |

Changing nothing gives accuracy 35.5% on the letter rules and 86.4% on typos. `results.json` has
every system.

## What it shows

- Letter restoration: v3 is 30 points above the baseline at top-1. `і → ы` costs almost nothing.
- Of the 1 489 stripped words, 245 (16.5%) have a right form that the models never saw. That is
  nearly all of the gap to 100%. More text would help here.
- Typos: v3 ties the baseline at top-1 and is 2 points behind at top-3.
- The baseline breaks one correct word in seven. On typos its text ends up worse than untouched
  text (82.6% against 86.4%).
- These sentences are formal text, not chat. The numbers do not replace the chat test.

## Run

```bash
uv run --project packages/qazaq_nlp python research/synthetic/eval_synthetic.py
```

It takes about half an hour, almost all of it in the baseline.
