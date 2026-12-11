# Kazakh letter restoration: first experiment

Question: how far do plain counts get us on `калай → қалай` style restoration, with no neural
networks and no third-party dictionaries?

## Setup

- Training text: Kazakh Wikipedia, dump 2023-11-01 (`wikimedia/wikipedia`, `20231101.kk`),
  238,615 articles, 28.7M words. Word table keeps forms seen at least 3 times (297,256 forms).
- Kazakh test: UD Kazakh-KTB test split, documents taken from Wikipedia removed.
  789 sentences, 5,179 words where the model has a choice.
- Russian test: UD Russian-GSD test split. We count Russian words the model changes by mistake.
- Input is built by stripping Kazakh letters from the correct text:
  `ә→а ғ→г қ→к ң→н ө→о ұ→у ү→у һ→х і→и` (chat variant: `і→ы`).

## Methods

- `M0`: change nothing.
- `M1`: word table. For each stripped form, take the most frequent Wikipedia form.
- `M2`: `M1` plus a per-letter character model (context up to 4 letters, backoff) for unseen words.
- `M3`: `M2` plus a word bigram rerank.
- `guard`: `M2`, but words frequent in a Russian word list (UD Russian-GSD train) are left alone.
- `lid`: `M2`, but a sentence is left alone when most of its words look Russian
  (in the wordfreq top 50k Russian list and rare in Kazakh Wikipedia).

## Results

| Method | Word accuracy | Kazakh letters restored | Plain words left alone |
|---|---|---|---|
| M0 | 32.40% | 0% | 100% |
| M1 | 95.69% | 93.77% | 99.70% |
| M2 | 98.76% | 98.34% | 99.64% |
| M3 | 98.82% | 98.46% | 99.58% |
| guard | 98.74% | 98.31% | 99.64% |
| lid | 98.47% | 97.91% | 99.64% |

Chat style input (`і` typed as `ы`):

| Model | Word accuracy | Kazakh letters restored |
|---|---|---|
| M2, trained on clean forms only | 71.15% | 57.50% |
| M2, with chat variants in the table | 97.80% | 97.06% |

Russian words changed by mistake: M2 6.99%, guard 6.0%, lid 0.0%.

Main remaining errors are short ambiguous words (`бұ`, `тұр`, `тұра`, `ар`) that need context.

## Caveats

- Some UD-KTB texts may also be in Wikipedia. Treat 98.8% as an upper bound for clean text.
- This is synthetic input. Real chat (slang, dropped vowels, merged particles, mixed languages)
  is harder. The real test sets come from the survey and team chats.

## Run

Data is not in git. Download the parquet and the two UD treebanks, then:

```bash
python -I experiment.py kkwiki.parquet UD_Kazakh-KTB/kk_ktb-ud-test.conllu UD_Russian-GSD out.json
```
