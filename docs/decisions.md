# Decisions

Short log of design decisions and why. Newest last. Each entry: date, decision, reason.

## 2026-12-11 Own pipeline, qazfix only as a baseline

We write our own restoration pipeline instead of using qazfix. The course needs our own work,
and qazfix model data is GPL-3.0. qazfix stays an external baseline in the evaluation.

## 2026-12-12 Survey: Kazakh UI by default, no minimum length

Kazakh is the base of the project, a Russian UI pulls answers towards plain Russian.
The 10-word minimum blocked real short messages; junk is cleaned at export instead.
The rewrite task was reworded after 36% of answers in the first wave were replies.

## 2026-12-12 Autocorrect keeps the user's style

Autocorrect restores Kazakh letters and fixes typos, but keeps colloquial forms and slang.
`калай → қалай`, `бызге → бізге`, but `барам` stays `барам` and `кринж` stays `кринж`.
A keyboard must not turn a chat into a formal letter.

Consequences:
- Abbreviations (`крч`, `пж`) are offered as a suggestion, not replaced silently.
- Entries in `slang.csv` that are synonyms or translations (`кринж → стыдно`, `кайф → удовольствие`)
  are treated as "leave alone".
- Colloquial verb forms (`барам`, `жатырм`) are not expanded to literary forms by autocorrect.

## 2026-12-12 Monorepo layout

```
packages/qazaq_nlp/   Python core: normalization, word language, restoration, slang, n-grams
research/             experiments and evaluation; every number in the paper comes from here
apps/survey-*         survey (data collection)
apps/extension/       browser extension, loads the exported model as JSON
paper/                research paper text
data/                 local only, never in git
```

## 2026-12-12 Git flow

`main` is production, `dev` is integration, work happens on short-lived branches.
See `docs/git-workflow.md`.

## 2026-12-12 Spelling: precision over recall

Autocorrect replaces a typo only when one known word is very close (weighted distance ≤ 0.6)
and the next candidate is clearly further (gap ≥ 0.5). Everything else goes to suggestions.
On typos.csv this keeps change precision at 98% (vs 88% for a looser setting), at the cost of
2 points of accuracy. A wrong replacement annoys more than a missed one.
Results: `research/autocorrect/README.md`.

## 2026-12-12 Russian word list from wordfreq, research only

The Russian frequency list comes from `wordfreq` (top 50 000). It is a research-only dependency
(`--group research`); the core package stays dependency-free and loads the list from the lexicon file.

## 2026-12-12 Track D protocol: typos.csv is dev, a new test set is labelled

The course asks to put the test set aside before tuning. We chose spelling thresholds while
looking at `typos.csv`, so from now on `typos.csv` is the dev set. The test set is new:
words from the test chat, labelled by a person on the team, run once at the end.
Track D metrics (top-1, top-3 on misspelled words, baseline = smallest edit distance) are
reported next to our keyboard metrics (change precision, correct words broken).
See `docs/final-project.md`.

## 2026-12-12 Track D metrics: what is ranked and what the baseline is

- top-1 and top-3 are measured on misspelled words: `kazakh_letters`, `typo` and slang
  abbreviations. Synonym labels (`slang_keep`) are not errors under our style rule.
- The ranking of a system is its replacement (if any) followed by its suggestions.
- Baseline: plain Levenshtein to the nearest word of the same word list our system uses.
  Ties go to the more frequent word, which keeps the baseline fair and not artificially weak.

## 2026-12-14 Suggestions are ordered by a language model and plain Levenshtein

`log P(candidate | left) - 3 * distance`, interpolated 1/2/3-grams, 200 candidates. On dev typos
top-1 rose from 39 to 59 of 68. Replacing is unchanged (weighted distance, 40 candidates),
because the longer shortlist lowered change precision from 98.0% to 97.4%.

Open for the synthetic test: the lexicon and the language model use all reference sentences. The
sentences of that test must be held out and both rebuilt without them.

## 2026-12-14 Prediction uses chat frequencies and no reference text

Next word and completion take unigram counts and n-grams from the chat train split only, with
weights 0.6, 0.3, 0.1 chosen on the dev split by perplexity. The general word list ranks function
words of books first, and the reference text does not help to predict chat.
Numbers: `research/predict/README.md`.

## 2026-12-14 Synthetic test holds out 200 reference sentences

The test script builds its own word list and language model without them, so the models used
elsewhere stay as they were. Text is lowercased, as in chats. Numbers: `research/synthetic/README.md`.
