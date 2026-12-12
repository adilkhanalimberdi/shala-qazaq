# Autocorrect: results on typos.csv

Test set: `typos.csv` from the team corpus, 346 real words checked by a person.

| Category | Rows | What we expect |
|---|---|---|
| kazakh_letters | 144 | restored Kazakh letters (`калай → қалай`, `адемі → әдемі`) |
| no_error | 89 | word unchanged |
| typo | 68 | fixed typo (`керк → керек`) |
| slang | 22 | abbreviation kept, full form in the top-3 suggestions (`крч`, suggest `короче`) |
| slang_keep | 23 | synonym or translation in the label (`кринж → стыдно`): by our style rule, unchanged |

Model data: Kazakh reference text (Leipzig, 96 838 sentences, 1.0M words), train split of the
chat corpus (12 432 messages), Russian frequency list (wordfreq, top 50 000).

## Main results

| System | Accuracy | Change precision | Kazakh letters | Typos fixed | Correct words broken | Right form in top-3 |
|---|---|---|---|---|---|---|
| M0: change nothing | 32.4% | – | 0% | 0% | 0% | 0% |
| v1: restore letters | 77.5% | 97.8% | 94.4% | 0% | 1.1% | 70.1% |
| v1 + partly typed Kazakh letters | 78.6% | 97.9% | 97.2% | 0% | 1.1% | 70.1% |
| v2: + spelling, loose (≤1.0) | 83.5% | 87.8% | 97.2% | 26.5% | 2.2% | 94.0% |
| **v2: + spelling, strict (≤0.6, gap 0.5), default** | **81.5%** | **98.0%** | **97.2%** | **14.7%** | **1.1%** | **94.0%** |

Change precision: of all words the system changed, the share changed to the right form.
We prefer the strict variant: a wrong replacement annoys more than a missed one, and the
loose variant gets its extra typos at the cost of 22 wrong replacements. Typos the strict
variant does not replace still show up as suggestions (top-3: 94%).

## Ablations (strict spelling)

| Variant | Accuracy | Change precision | Kazakh letters |
|---|---|---|---|
| default (language prior from the previous 3 words) | 81.5% | 98.0% | 97.2% |
| no context | 81.5% | 98.0% | 97.2% |
| + letter model for unseen words | 81.5% | 90.9% | 97.9% |
| reference text only, no chat words | 79.8% | 98.0% | 93.1% |

Full numbers for every variant are in `results.json`.

- Chat words typed with Kazakh letters add 4 points on letter restoration.
- The context prior changes nothing here: almost every word in this set is unambiguous alone.
  It matters for pairs like `он / оң`; we need a test set with such cases.
- The letter model for unseen words restores one more word but adds wrong changes, so it stays off.

## Caveats

- The spelling thresholds were picked after looking at this same set. Final numbers for the paper
  must come from a set we did not look at (labelled survey answers, or new pairs from the test chat).
- 346 pairs is small: one word is 0.3 points.

## Run

```bash
uv run --project packages/qazaq_nlp --group research \
    python research/autocorrect/build_lexicon.py --ru-freq data/models/ru_freq.json
uv run --project packages/qazaq_nlp python research/autocorrect/eval_autocorrect.py
```
