# Autocorrect: results on typos.csv

Dev set: `typos.csv` from the team corpus, 346 real words checked by a person. The test set
is a separate one (see `docs/final-project.md`) and has not been run yet.

| Category | Rows | What we expect |
|---|---|---|
| kazakh_letters | 144 | restored Kazakh letters (`калай → қалай`, `адемі → әдемі`) |
| no_error | 89 | word unchanged |
| typo | 68 | fixed typo (`керк → керек`) |
| slang | 22 | abbreviation kept, full form in the top-3 suggestions (`крч`, suggest `короче`) |
| slang_keep | 23 | synonym or translation in the label (`кринж → стыдно`): by our style rule, unchanged |

Model data: Kazakh reference text (Leipzig, 96 838 sentences, 1.0M words), train split of the
chat corpus (12 432 messages), Russian frequency list (wordfreq, top 50 000).

## Track D: ranking on misspelled words

234 misspelled words: 144 kazakh_letters, 68 typo, 22 slang abbreviations. Baseline B1 takes
the known word with the smallest plain Levenshtein distance (ties: the more frequent word).

| System | top-1 | top-3 | Kazakh letters top-1 | Typos top-1 | Typos top-3 | Slang top-1 |
|---|---|---|---|---|---|---|
| M0: change nothing | 0% | 0% | 0% | 0% | 0% | 0% |
| B1: nearest known word | 65.8% | 76.5% | 65.3% | **86.8%** | **91.2%** | 4.5% |
| v1: restore letters | 69.2% | 70.1% | 97.9% | 0% | 0% | 95.5% |
| v2: + spelling, weighted distance order | 85.9% | 94.0% | 97.9% | 57.4% | 82.4% | 95.5% |
| **v3: + language model order (default)** | **94.4%** | **96.6%** | **97.9%** | **86.8%** | **91.2%** | **95.5%** |

- v3 beats the baseline by 29 points at top-1 and 20 points at top-3.
- On typos alone v3 ties the baseline; it does not beat it. The overall gain comes from Kazakh
  letters and slang.
- v3 only changes the order of suggestions. What gets replaced is the same as in v2 strict.

## How candidates are ranked (v3)

`score = log P(candidate | two words before) - 3 * Levenshtein(typed, candidate)`

`P` is an interpolation of unigram, bigram and trigram with the weights 0.1, 0.3, 0.6 (course
notebook 13). Unigram: lexicon frequency. Bigrams and trigrams: chat train split and the Kazakh
reference sentences. 200 candidates come from the TF-IDF shortlist.

Settings were chosen on the 68 typos of the dev set (`tune_ranking.py`, `ranking_grid.json`):

| Typos right at top-1 of 68 | weighted distance | plain distance |
|---|---|---|
| unigram, shortlist 40 | 53 | 54 |
| unigram, shortlist 200 | 57 | 59 |
| n-gram on chat, shortlist 200 | 55 | 57 |
| n-gram on chat + reference, shortlist 200 | 56 | 59 |

- A longer shortlist and the plain distance help. Shortlist 500 adds nothing over 200.
- The context does not help here: the best n-gram model equals the unigram. The chat train split
  is small (about 40 000 words) and the reference text is formal.
- Differences of one or two words are noise. We kept the lecture weights.

## Keyboard metrics

| System | Accuracy | Change precision | Kazakh letters | Typos fixed | Correct words broken | Right form in top-3 |
|---|---|---|---|---|---|---|
| M0: change nothing | 32.4% | – | 0% | 0% | 0% | 0% |
| B1: nearest known word | 54.0% | 71.1% | 15.3% | 86.8% | 3.4% | 76.5% |
| v1: restore letters | 77.5% | 97.8% | 94.4% | 0% | 1.1% | 70.1% |
| v1 + partly typed Kazakh letters | 78.6% | 97.9% | 97.2% | 0% | 1.1% | 70.1% |
| v2: + spelling, loose (≤1.0) | 83.5% | 87.8% | 97.2% | 26.5% | 2.2% | 94.0% |
| **v2: + spelling, strict (≤0.6, gap 0.5), default** | **81.5%** | **98.0%** | **97.2%** | **14.7%** | **1.1%** | **94.0%** |

Change precision: of all words the system changed, the share changed to the right form.
We prefer the strict variant: a wrong replacement annoys more than a missed one, and the
loose variant gets its extra typos at the cost of 22 wrong replacements. Typos the strict
variant does not replace still show up as suggestions (top-3: 94%).

B1 replaces every unknown word and keeps every known one. It fixes most typos but restores few
Kazakh letters, because a word like `калай` already counts as known chat language.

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
uv run --project packages/qazaq_nlp python research/autocorrect/tune_ranking.py
uv run --project packages/qazaq_nlp python research/autocorrect/eval_autocorrect.py
```
