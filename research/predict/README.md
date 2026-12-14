# Next word and completion: results on the dev split

Dev split: 784 chat messages (3 537 words, 2 754 next-word positions) from chats, videos and posts
that are not in train. The test split has not been run.

- **top-1 / top-3:** the next word is the first / among the first three suggestions.
- **KSR:** share of letters the user does not have to type when tapping suggestions.
- **Perplexity:** how surprised the model is by the real text, lower is better. One fixed
  vocabulary for every row, unknown words as one token.

All numbers except perplexity are `loose`: Kazakh letters are ignored, so `қалай` counts for a
typed `калай`. `results.json` also has the `exact` numbers.

## Results

| Model | top-1 | top-3 | KSR | Perplexity |
|---|---|---|---|---|
| Baseline: frequent chat words, no context | 0.7% | 2.5% | 15.7% | 526 |
| **n-gram, chat (default)** | **2.8%** | **5.7%** | **16.6%** | **462** |
| word frequencies from the general list | 2.7% | 4.8% | 14.8% | 462 |
| n-gram, chat x10 + reference text | 2.8% | 5.6% | 16.6% | 611 |
| n-gram, reference text only | 1.2% | 3.1% | 15.5% | 3104 |

## Choices

- **Word frequencies come from the chat train split.** The general word list puts `и`, `в` first;
  chat frequencies add almost 2 points of KSR and 1 point of top-3.
- **No reference text.** Encyclopedia sentences do not help to predict chat, and leaving them out
  makes the model much smaller.
- **Weights 0.6, 0.3, 0.1** (unigram, bigram, trigram), not the lecture's 0.1, 0.3, 0.6:
  perplexity 462 against 722. top-3 and KSR are the same for all weights tried.

## Why the numbers are low

Only 9% of the neighbouring word pairs in dev appear anywhere in the chat train split, and 30% of
dev words are not in the vocabulary. The model has too little chat text (40 000 words).

## Learning curve

| Part of the chat train split | Words | top-3 | KSR | Perplexity |
|---|---|---|---|---|
| 25% | 10 000 | 5.0% | 14.7% | 682 |
| 50% | 20 000 | 5.4% | 16.0% | 563 |
| 100% | 40 000 | 5.7% | 16.6% | 462 |

Every doubling helps, and the gain in top-3 and KSR gets smaller. More chat text should help,
but we should not expect a jump from twice as much. The parts are random messages from the same
chats, so new chats may behave differently.

## Run

```bash
uv run --project packages/qazaq_nlp python research/predict/eval_predict.py
```
