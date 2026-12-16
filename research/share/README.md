# A model that may leave the team

The full keyboard learns from the team's chats. A server on the internet would have to carry
that model, and anyone can download the files of a public Hugging Face Space. Word counts and
word pair counts from private chats can give away a rare word, or a whole phrase to anyone who
types its first words.

So the shared model learns only the **common language** of the chats (`qazaq_nlp.share`):

- a word stays when it is in at least 5 messages and in at least 2 different chats;
- a word pair or triple stays on the same rule, counted inside runs of kept words;
- a name never stays (`predict.names`: written with a capital letter inside a sentence at least
  half the time);
- the messages are cut at every removed word before counting, so no pair spans one;
- word sequences of the public reference text (Wikipedia, news) stay as they are.

The server then loads one file of counts (`qazaq_nlp.export`), not the chats.

## Results (dev only)

`eval_share.py` builds the full model and four shared variants and scores them on the same dev
data: autocorrect on `typos.csv` (346 words), next words on the dev split.

| | words right | precision | broken | top-1 | top-3 | next top-3 | keystrokes saved | chat words | prediction pairs and triples |
|---|---|---|---|---|---|---|---|---|---|
| full (local only) | 82.4% | 97.5% | 1.1% | 93.6% | 97.0% | 9.4% | 19.9% | 2 034 | 1 042 102 |
| 3 messages, 2 chats | 81.8% | 98.1% | 1.1% | 93.2% | 96.2% | 9.1% | 19.3% | 1 910 | 73 543 |
| **5 messages, 2 chats** | 81.8% | 98.1% | 1.1% | 93.6% | 96.2% | 8.7% | 18.7% | 1 910 | 52 334 |
| 10 messages, 2 chats | 81.8% | 98.1% | 1.1% | 94.0% | 96.2% | 7.7% | 17.9% | 1 910 | 34 375 |
| 5 messages, any chat | 82.1% | 97.4% | 1.1% | 94.4% | 97.0% | 8.8% | 18.7% | 1 989 | 58 700 |

Autocorrect hardly notices: it learns from public text too, and its chat words already had to be
seen 20 times. Next-word suggestions lose a little: 95% of the word pairs and triples are gone,
the keystrokes saved fall from 19.9% to 18.7%.

Chosen: **5 messages, 2 chats** (`keyboard.SHARED_THRESHOLDS`). "Any chat" is no better and
lets a phrase that one chat repeats stay; 10 messages costs more for little gain in privacy.

Next-word numbers here are the "loose" ones of `research/predict`: a suggestion with Kazakh letters counts for the same word typed without them.

```bash
uv run --project packages/qazaq_nlp python research/share/eval_share.py
```

It needs about 3 GB of memory and 15 minutes. `results.json` holds only aggregate numbers.
