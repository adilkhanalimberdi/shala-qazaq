# Final project: what the course asks and where we cover it

Course: INF 376 NLP, Fall 2026. Track **D. Spell checking**, for mixed Kazakh-Russian chat text.
Next-word suggestions and completion are extra product features; the grade is for track D.

## Track D requirements

| Requirement | Ours |
|---|---|
| A word list and a language model built from a text corpus | `qazaq_nlp.lexicon` (Kazakh reference text + chat train split + Russian list), n-gram LM over the chat train split and the reference text (`qazaq_nlp.ngram`) |
| Candidates by edit distance | `qazaq_nlp.spell` (weighted Damerau-Levenshtein, char n-gram TF-IDF retrieval), plus Kazakh letter restoration `qazaq_nlp.restore` |
| Test set: at least 200 misspelled words with corrections | **new set** labelled from the test chat (see protocol below), plus a rule-generated set |
| Baseline: the candidate with the smallest edit distance | `evaluate`: plain Levenshtein, nearest known word |
| Metric: accuracy at top-1 and top-3 | `evaluate`: top-1 / top-3 on misspelled words; extra keyboard metrics (change precision, correct words broken) |

## Every project needs

| Item | Where |
|---|---|
| Task and data: what goes in and out, source, size | `docs/data.md`, notebook part 1 |
| A baseline the system has to beat | smallest edit distance; also "change nothing" |
| A test set put aside before tuning, used once at the end | protocol below |
| Results table: baseline and every version, same test, same metric | `research/autocorrect/README.md`, notebook |
| Error analysis: at least 20 errors of the best system, in groups, with examples | notebook part "errors" |
| Conclusions backed by numbers | notebook and slides |

## Evaluation protocol

The course rule: put the test examples aside before tuning anything and use them once.

- **dev = `typos.csv`** (346 rows). We already looked at it while building v1 and v2 and chose
  thresholds on it, so it is a development set, not a test set.
- **test = a new labelled set** from the test chat of the split (`research/data/split_manifest.json`),
  at least 200 misspelled words plus correct words, labelled by a person on the team with the same
  columns as `typos.csv`. Nobody tunes on it. It is run once, at the end, for the final table.
- **synthetic test by rule**: held-out Kazakh reference sentences with Kazakh letters stripped
  (`қ → к`, `і → и` or `ы`, ...). The rule is described, so the set is reproducible.
- Survey `rewrite` answers labelled in the user's own style: an extra real-world set.

## What to bring to the defense

- Notebook with saved outputs, runs top to bottom without errors.
- The data, or the code that collects it (the corpus is private: show the collection notebook).
- Up to 10 slides: task, data, results table, main errors, conclusions.
- Demo on 2-3 inputs the instructor gives.

## Grading (100)

| Criterion | Points |
|---|---|
| Task and data | 15 |
| System: working baseline and the track's system | 25 |
| Evaluation: separate test set, results table with the track metrics | 25 |
| Analysis: error groups with examples, conclusions with numbers | 20 |
| Presentation and defense | 15 |

## Course methods we lean on

Counting and n-gram models with add-k, backoff and interpolation, perplexity (nb 13);
TF-IDF and character n-grams for typos (nb 08); honest train / validation / test (nb 07, 11);
tokenization for Kazakh and Russian (nb 04, 05). Methods outside the lectures (weighted edit
distance, Kneser-Ney) are allowed but kept small and explained.
