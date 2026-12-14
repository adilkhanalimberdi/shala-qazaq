# Public Kazakh corpora

Word counts that teach the keyboard forms the team's data does not have.

| Corpus | Sentences | Source |
|---|---|---|
| `kaz_newscrawl_2016_1M` | 1 000 000 | Leipzig Corpora Collection |
| `kaz_wikipedia_2021_300K` | 300 000 | Leipzig Corpora Collection |

License: CC BY ([terms](https://wortschatz.uni-leipzig.de/en/usage)). Cite: D. Goldhahn,
T. Eckart, U. Quasthoff, "Building Large Monolingual Dictionaries at the Leipzig Corpora
Collection", LREC 2012.

Together: 689 000 different words, 137 000 of them seen 5 times or more.

## Run

Download the two `.tar.gz` files from <https://wortschatz.uni-leipzig.de/en/download/Kazakh> into
`data/external/`, unpack them there, then:

```bash
uv run --project packages/qazaq_nlp python research/corpus/external_words.py
```

It writes `kk_words.json` for the keyboard and `kk_words_eval.json` for the evaluations. The
Kazakh reference text comes from the same collection: 86 of the 199 synthetic test sentences are
word for word in the Wikipedia corpus. The evaluation file leaves those sentences out of the
counts. Sentences are matched by their words only, so it also drops template sentences that
differ by a number (about 11 500 lines).
