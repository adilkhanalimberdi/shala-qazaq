# Autocorrect: results on typos.csv

Dev set: `typos.csv` from the team corpus, 346 real words checked by a person. The test set
is a separate one (see `docs/final-project.md`); it was run once on 2026-12-16, results below and
in `research/final`.

| Category | Rows | What we expect |
|---|---|---|
| kazakh_letters | 144 | restored Kazakh letters (`калай → қалай`, `адемі → әдемі`) |
| no_error | 89 | word unchanged |
| typo | 68 | fixed typo (`керк → керек`) |
| slang | 22 | abbreviation kept, full form in the top-3 suggestions (`крч`, suggest `короче`) |
| slang_keep | 23 | synonym or translation in the label (`кринж → стыдно`): by our style rule, unchanged |

Model data: Kazakh reference text (Leipzig, 96 838 sentences), the three Telegram train chats
without the per-chat cap plus TikTok and Threads (111 085 messages, 337 000 words,
`research/collect/telegram.py`), a Russian frequency list (wordfreq, top 50 000) and, for v4, word
counts from two public Kazakh corpora (`research/corpus`).

## Track D: ranking on misspelled words

234 misspelled words: 144 kazakh_letters, 68 typo, 22 slang abbreviations. Baseline B1 takes the
known word with the smallest plain Levenshtein distance (ties: the more frequent word).

| System | top-1 | top-3 | Kazakh letters top-1 | Typos top-1 | Typos top-3 | Slang top-1 |
|---|---|---|---|---|---|---|
| M0: change nothing | 0% | 0% | 0% | 0% | 0% | 0% |
| B1: nearest known word | 65.8% | 77.3% | 64.6% | **88.2%** | 91.2% | 4.5% |
| v1: restore letters | 69.7% | 70.1% | 98.6% | 0% | 0% | 95.5% |
| v2: + spelling, weighted distance order | 86.3% | 94.0% | 98.6% | 57.4% | 82.4% | 95.5% |
| v3: + language model order | 93.6% | 96.6% | 98.6% | 82.4% | 91.2% | 95.5% |
| v4: + back-off words and endings | 93.6% | 97.0% | 99.3% | 80.9% | 91.2% | 95.5% |
| **v5: + one-edit replacement (chosen on dev)** | **93.6%** | **97.0%** | **99.3%** | 80.9% | 91.2% | 95.5% |

- v5 beats the baseline by 28 points at top-1 and 20 points at top-3. v5 ranks like v4; it
  differs in what it replaces by itself (next table).
- On typos alone the baseline is ahead at top-1. The overall gain comes from Kazakh letters and
  slang.
- v4 differs from v3 only for words nobody knows. This set has few of them: see
  `research/coverage` and `research/synthetic`, where the difference is large.

## Keyboard metrics

| System | Accuracy | Change precision | Kazakh letters | Typos fixed | Correct words broken |
|---|---|---|---|---|---|
| M0: change nothing | 32.4% | – | 0% | 0% | 0% |
| B1: nearest known word | 55.8% | 72.3% | 18.1% | 88.2% | 3.4% |
| v1: restore letters | 78.0% | 98.6% | 95.8% | 0% | 1.1% |
| v2: + spelling, loose (≤1.0) | 84.1% | 88.4% | 98.6% | 26.5% | 2.2% |
| v2: + spelling, strict (≤0.6, gap 0.5) | 82.1% | 98.1% | 98.6% | 14.7% | 1.1% |
| v4: strict spelling + back-off (product default) | 82.4% | 97.5% | 99.3% | 14.7% | 1.1% |
| **v5: + one-edit replacement (chosen on dev)** | **94.5%** | 93.8% | **99.3%** | **77.9%** | 2.2% |
| v5 with two edits | 94.5% | 92.5% | 99.3% | 77.9% | 2.2% |

Change precision: of all words the system changed, the share changed to the right form. A wrong
replacement annoys more than a missed one, so the strict spelling rule stays, and v5 adds one
narrow rule on top: a word that no list knows is replaced by its best suggestion (the language
model order) when that suggestion is one plain edit away. On dev this fixes 53 typos instead of
10 and breaks one more correct word (2 of 89). On the synthetic test with random typos, where
there are 2 300 words, it fixes 60% of typos instead of 33% and breaks 0.9% of correct words
instead of 0.4% (`research/synthetic`). Two edits fix nothing more on dev and make three more
wrong changes, so v5 stays at one.
Typos it does not replace still show up as suggestions (top-3: 97%).

After the final test the one-edit rule is off by default (see below): the keyboard runs v4, and
the rule is the switch "Смелее с опечатками", on in the "Смелая" preset.

B1 replaces every unknown word and keeps every known one. It fixes most typos but restores few
Kazakh letters, because a word like `калай` already counts as known chat language.

## Final test (run once)

A new set labelled from the test chat, used once on 2026-12-16 with
`research/final/final_test.py --all-labelled`; every version was scored in that one run
(`research/final/results.json`). 1 379 words: 1 211 correct, 19 kazakh_letters, 52 typo,
42 slang, 55 slang_keep. 168 words differ from their label, below the course's 200; the
rule-generated set (`research/synthetic`) has more. top-1 and top-3 are over the 113 words of
kazakh_letters, typo and slang.

| System | top-1 | top-3 | Accuracy | Change precision | Correct words broken |
|---|---|---|---|---|---|
| M0: change nothing | 0% | 0% | 91.8% | - | 0% |
| B1: nearest known word | 15.0% | 24.8% | 64.8% | 5.8% | 28.7% |
| v1: restore letters | 25.7% | 25.7% | **92.8%** | 50.0% | 0.8% |
| **v4: + back-off and endings (product default)** | **38.9%** | **42.5%** | 92.0% | 34.0% | 2.0% |
| v5: + one-edit replacement (chosen on dev) | **38.9%** | **42.5%** | 86.6% | 22.6% | 6.9% |

- The test is much harder than dev: few missing Kazakh letters, mostly slang and typos. v4 gets
  84.2% of the Kazakh letter words at top-1, 38.1% of the abbreviations and 23.1% of the typos.
- The baseline changes every unknown word, breaks 28.7% of the correct ones and ends up below
  changing nothing.
- The one-edit rule breaks 6.9% of the correct words instead of 2.0%. 242 of the 1 211 correct
  words are unknown to the keyboard (rare words, chat forms, lowercase names), and the rule fires
  exactly on unknown words. Dev had few of them.

The 185 mistakes of v5 by cause (`research/final/error_groups.py`, counts only): 79 made by the
one-edit rule (75 correct or slang_keep words changed, 4 typos changed to a wrong word), 27
abbreviations whose full form is not in our list, 18 changes by letter restoration, 17 typos
whose right form is known but not in the top 3, 16 right forms unknown to every list, 12 changes
by the strict typo rule, 12 right forms suggested but not replaced, 4 other. v4 makes 110.

So the product default went back to v4 (`docs/decisions.md`, 2026-12-16). This was decided after
seeing the test, so the report keeps v5 as the system chosen on dev and shows v4 next to it.
Nothing was tuned on the test.

## How candidates are ranked

`score = log P(candidate | two words before) - 3 * Levenshtein(typed, candidate)`

`P` is an interpolation of unigram, bigram and trigram with the weights 0.1, 0.3, 0.6 (course
notebook 13). 200 candidates come from the TF-IDF shortlist.

Checked on the 68 typos of dev (`tune_ranking.py`, `ranking_grid.json`):

| Typos right at top-1 of 68 | weighted distance | plain distance |
|---|---|---|
| unigram, shortlist 40 | 54 | 55 |
| unigram, shortlist 200 | 58 | 60 |
| n-gram on chat, shortlist 200 | 55 | 58 |
| n-gram on chat + reference, shortlist 200 | 53 | 58 |

A longer shortlist and the plain distance help; 500 adds nothing over 200. The context still does
not help on this set, even with eight times more chat text than before.

## How often a chat form must be seen

With 337 000 chat words the same typo appears several times, so the old limits (2 and 3 uses)
taught the program typos as words. On dev, typos at top-1 of 68 by the limit:

| Uses needed | 3 | 10 | **20** | 50 |
|---|---|---|---|---|
| Typos right at top-1 | 43 | 55 | **56** | 56 |
| Change precision | 96.1% | 97.4% | **98.1%** | 97.4% |

## Ablations (strict spelling)

| Variant | Accuracy | Change precision | Kazakh letters |
|---|---|---|---|
| default (language prior from the previous 3 words) | 82.1% | 98.1% | 98.6% |
| no context | 81.8% | 98.1% | 97.9% |
| + letter model for unseen words | 82.1% | 91.0% | 99.3% |
| reference text only, no chat words | 79.8% | 98.0% | 93.1% |

The letter model restores one more word and adds twelve wrong changes, so it stays off. The
stem + ending restoration of v4 gets the same gain with two.

## Caveats

- All thresholds were picked on this set. Final numbers come from the test set above.
- 346 pairs is small: one word is 0.3 points.

## Run

```bash
uv run --project packages/qazaq_nlp --group research \
    python research/autocorrect/build_lexicon.py --ru-freq data/models/ru_freq.json
uv run --project packages/qazaq_nlp python research/autocorrect/tune_ranking.py
uv run --project packages/qazaq_nlp python research/autocorrect/eval_autocorrect.py
```
