# Words the program has never seen

Kazakh adds endings to words, so no list holds every form. When a form was unknown, the program
could not restore its letters. This experiment compares ways to fix that.

All choices are made on development data only (`dev_sets.py`): the 346 dev words and 300
reference sentences spoiled by rule, which are not the 200 of the synthetic test.

## Ways tried

- **endings:** cut the unknown word into a known stem and a known ending (`morphology.py`).
- **merged:** add the public corpora words to our own word list.
- **back-off:** ask the public corpora words only about a word nobody knows (`backoff.py`).

| Variant | Dev top-1 | Dev change precision | Unseen text: letters top-1 |
|---|---|---|---|
| before (v3) | 93.6% | 98.1% | 85.4% |
| endings only | 94.0% | 98.1% | 91.8% |
| merged, words seen 20+ times | 93.2% | 97.4% | 87.8% |
| merged, 5+ times, with endings | 91.9% | 96.8% | 95.7% |
| back-off, 5+ times | 93.6% | 97.5% | 91.6% |
| **back-off, 5+ times, common endings** | **93.6%** | **97.5%** | **94.9%** |

The first four rows were counted before the held-out sentences were removed from the public
counts (see `research/corpus`); the last two were counted after. For the chosen variant the
removal moved the last column from 95.1% to 94.9%.

Merging the public words into our list makes formal forms compete with chat forms, and real chat
words get worse. Asking them only as a back-off keeps what worked and adds what was missing.

## YouTube comments

143 000 comments from 32 videos (`research/collect`).

| Training data for autocorrect | Dev top-1 | Correct words broken |
|---|---|---|
| chats | **93.6%** | **1.1%** |
| chats + all comments | 91.5% | 2.3% |
| chats + comments with Kazakh letters | 91.0% | 2.3% |

So autocorrect learns from chats only. Next-word suggestions do gain a little from the comments
with Kazakh letters (`research/predict`), and use them.

## Run

```bash
uv run --project packages/qazaq_nlp python research/coverage/experiment.py current "backoff>=5 + common endings"
```

`results.json` has every variant, `predict_*.json` the two other prediction runs.
