# Next word and completion: results on the dev split

Dev split: 784 chat messages (3 537 words, 2 754 next-word positions) from chats, videos and posts
that are not in train. The test split has not been run.

- **top-1 / top-3:** the next word is the first / among the first three suggestions.
- **KSR:** share of letters the user does not have to type when tapping suggestions.
- **Perplexity:** how surprised the model is by the real text, lower is better. One fixed
  vocabulary for every row, unknown words as one token.

All numbers except perplexity are `loose`: Kazakh letters are ignored, so `қалай` counts for a
typed `калай`. `results.json` also has the `exact` numbers.

Train: the chats without the per-chat cap plus YouTube comments with Kazakh letters, 158 565
messages, 760 000 words.

## Results

| Model | top-1 | top-3 | KSR | Perplexity |
|---|---|---|---|---|
| Baseline: frequent chat words, no context | 0.7% | 3.4% | 17.0% | 2064 |
| **n-gram, chat (default)** | **5.5%** | **9.4%** | **19.9%** | **1397** |
| n-gram, chat, names from the chats hidden (playground) | 5.5% | 9.4% | 19.8% | – |
| word frequencies from the general list | 4.9% | 7.8% | 18.5% | 1397 |
| n-gram, chat x10 + reference text | 5.5% | 9.4% | 19.9% | 1411 |
| n-gram, reference text only | 1.1% | 3.8% | 16.8% | 20152 |

The playground hides about 5 500 words that people write with a capital letter inside a sentence
(names of people and places), so it never offers a name from the training chats. It costs
nothing visible on dev.

Perplexity can be compared between rows of one run only: the vocabulary depends on the train text.

## What more data gave

| Train | Words | top-1 | top-3 | KSR |
|---|---|---|---|---|
| chats with the 3 500 cap | 40 000 | 2.8% | 5.7% | 16.6% |
| chats, full | 337 000 | 4.7% | 8.8% | 19.3% |
| + all YouTube comments | 1 516 000 | 5.6% | 9.0% | 19.4% |
| **+ YouTube comments with Kazakh letters** | **760 000** | **5.5%** | **9.4%** | **19.9%** |

The full chats helped most. Comments are a different kind of text: four times more of them in
total added little, and the Kazakh ones alone worked better than all.

## Choices

- **Word frequencies come from chats.** The general word list puts `и`, `в` first.
- **No reference text.** Encyclopedia sentences do not help to predict chat.
- **Weights 0.6, 0.3, 0.1** (unigram, bigram, trigram), not the lecture's 0.1, 0.3, 0.6:
  perplexity 1397 against 2138. top-3 and KSR are about the same.

## Learning curve

| Part of the train data | top-3 | KSR |
|---|---|---|
| 25% | 8.5% | 18.3% |
| 50% | 9.1% | 19.3% |
| 100% | 9.4% | 19.9% |

The curve is flattening: more text of the same kind will not change much.

## Run

```bash
uv run --project packages/qazaq_nlp python research/predict/eval_predict.py
```
