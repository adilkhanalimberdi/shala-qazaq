# Autocorrect for mixed Kazakh-Russian chat text with n-grams and edit distance

Draft. Authors: to be filled in. INF 376, SDU.

## Abstract

People in Kazakhstan often type Kazakh on a Russian keyboard and mix the two languages in one
message. Kazakh letters are then written with Russian ones (`қ` as `к`, `і` as `и` or `ы`). We
build a keyboard helper that restores these letters and fixes typos while keeping the writer's
style, using only classical methods: word counts, n-gram language models, character TF-IDF and
weighted edit distance. On a development set of real chat words it reaches 93.6% top-1 on
misspelled words, against 65.8% for the nearest word by edit distance, and changes 1.1% of
correct words. On a test set from a held-out chat, run once, it reaches 38.9% top-1 against
15.0% and changes 2.0% of correct words against 28.7%. A back-off word list from public corpora and learned stem + ending splits raise
letter restoration on unseen text from 82.8% to 94.1%.

## 1. Introduction

The task has two sides. The system has to restore what the keyboard made hard to type, and it has
to leave alone what the writer meant: slang, short forms, Russian words and colloquial grammar.
A wrong replacement costs more than a missed one, because the writer may not notice it.

We ask:

1. How far do counts and edit distance get on real mixed chat text?
2. How should a morphologically rich language be handled when a word form was never seen?
3. Does more data help, and which data?

## 2. Related work

Spelling correction as a noisy channel goes back to Kernighan, Church and Gale [1], edit
distance to Levenshtein [2] and Damerau [3]. For Kazakh, Makazhanov et al. [4] combine error and
language models over morphologically analysed text. Slamova and Mukhanova [5] normalize informal
Kazakh with a keyboard error model and replacement rules. Toleu et al. [6] present QazSpell, a
data-driven spelling corrector, and Baitenova et al. [7] a hybrid of rules and neural models.
For code-switched Kazakh-Russian text, Borisov et al. [8] study machine translation.

Our setting differs in that the input mixes two languages in one message, the errors are mostly a
keyboard habit and not ignorance of spelling, and informal forms must be kept. In our search we
did not find published results for this setting. This is not a claim that none exist.

## 3. Data

| Data | Size | Use |
|---|---|---|
| Team chat corpus: Telegram, TikTok, Threads | 17 470 messages | splits, dev, test |
| The same Telegram chats without the per-chat cap | 111 085 train messages | counts, n-grams |
| YouTube comments, anonymized, 32 videos | 143 000 | next-word only |
| Kazakh reference text, Leipzig Wikipedia | 96 838 sentences | correct spellings |
| Leipzig news 2016 (1M) and Wikipedia 2021 (300K) [9] | 137 000 words seen 5+ times | back-off |
| Russian frequency list (wordfreq) | 50 000 words | keep Russian words |
| Slang list | 147 entries | suggestions |

Train, dev and test are split by whole chat, video or post. Personal data is replaced by
placeholders, identifiers are salted hashes, and messages are not published.

The development set has 346 words labelled by a person: missing Kazakh letters (144), typos (68),
slang (22), synonym labels that are not errors (23) and correct words (89).

## 4. Method

A word goes through these steps.

1. **Guard.** Latin words, all capitals and names in the middle of a sentence stay.
2. **Letter restoration.** Every known word is indexed by its skeleton, its spelling without
   Kazakh letters. `калай` finds `қалай`.
3. **Language of the context.** The three previous words give a prior for Kazakh or Russian, so a
   word that exists in both is not changed inside a Russian phrase.
4. **Spelling.** Candidates come from character n-gram TF-IDF and are scored by weighted
   Damerau-Levenshtein distance. A word is replaced only if the best candidate is within 0.6 and
   0.5 closer than the next one.
5. **Ordering suggestions.** `log P(c | two previous words) - 3 · distance`, where `P`
   interpolates unigram, bigram and trigram with 0.1, 0.3, 0.6.
6. **Unknown words.** First a large public word list, used only for words our own lists do not
   know. Then a split into a known stem and an ending that at least 100 stems take, with vowel
   harmony checked.

A chat form counts as a word only from 20 uses, so that frequent typos do not become words.

Next-word suggestions and completion use a separate n-gram model over chat text only.

## 5. Evaluation

Metrics: top-1 and top-3 on misspelled words (the track metrics), the share of correct words
changed, and change precision. Baseline: the known word with the smallest Levenshtein distance.

All thresholds were chosen on the development set and on reference sentences set aside for
development. A synthetic test corrupts 200 other reference sentences by rule. The word list and
the language model are rebuilt without them, and they are removed from the public corpus counts.

A test set was labelled from the held-out chat and run once, with every version scored in that
one run. It has 1 379 words, 168 of them misspelled, below the 200 the course asks for; the
synthetic test has more than 200.

## 6. Results

Development set:

| System | top-1 | top-3 | Correct words broken | Change precision |
|---|---|---|---|---|
| change nothing | 0% | 0% | 0% | - |
| baseline: nearest word | 65.8% | 77.3% | 3.4% | 72.3% |
| + letter restoration | 69.7% | 70.1% | 1.1% | 98.6% |
| + spelling | 86.3% | 94.0% | 1.1% | 98.1% |
| + language model order | 93.6% | 96.6% | 1.1% | 98.1% |
| + back-off and endings | 93.6% | 97.0% | 1.1% | 97.5% |

Synthetic test on unseen sentences:

| Corruption | System | top-1 | top-3 | Correct words broken |
|---|---|---|---|---|
| Kazakh letters removed | baseline | 53.6% | 67.2% | 12.4% |
| | without back-off | 82.8% | 83.5% | 0.6% |
| | full system | 94.1% | 94.8% | 0.6% |
| removed, `і` typed as `ы` | baseline | 52.8% | 66.1% | 12.4% |
| | without back-off | 82.7% | 83.5% | 0.6% |
| | full system | 93.8% | 94.6% | 0.6% |
| random typos | baseline | 65.7% | 75.6% | 14.4% |
| | without back-off | 67.0% | 74.0% | 0.4% |
| | full system | 66.7% | 74.0% | 0.4% |

Test set from the held-out chat, run once (top-1 and top-3 over 113 words with missing letters,
typos and abbreviations; accuracy over all 1 379 words):

| System | top-1 | top-3 | Accuracy | Correct words broken |
|---|---|---|---|---|
| change nothing | 0% | 0% | 91.8% | 0% |
| baseline: nearest word | 15.0% | 24.8% | 64.8% | 28.7% |
| + letter restoration | 25.7% | 25.7% | 92.8% | 0.8% |
| full system (+ spelling, language model order, back-off) | 38.9% | 42.5% | 92.0% | 2.0% |
| + replace an unknown word one edit away (chosen on dev) | 38.9% | 42.5% | 86.6% | 6.9% |

Next word on development chats, Kazakh letters ignored:

| Model | top-3 | Keystrokes saved |
|---|---|---|
| frequent words, no context | 3.4% | 17.0% |
| n-gram on reference text | 3.8% | 16.8% |
| n-gram on chat | 9.4% | 19.9% |

## 7. Analysis

**Morphology is the main gap.** With one word list, about one in six stripped words in unseen text
had a form never seen before. Adding the public words to the list made real chat words worse
(top-1 91.9% against 93.6% on dev), because formal forms competed with chat forms. Using them as
a back-off kept dev unchanged and recovered the unseen forms.

**More data is not always better.** The full chats raised next-word top-3 from 5.7% to 8.8%.
YouTube comments doubled the share of correct words broken by autocorrect (1.1% to 2.3%). Only
those with Kazakh letters helped prediction, to 9.4%.

**Context orders suggestions but rarely decides.** Ordering by the language model raised top-1
from 86.3% to 93.6%, mostly through word frequency. On the 68 typos, unigrams did as well as
trigrams.

**Typos remain the weak part.** On typos alone the baseline has a higher top-1 on development
data (88.2% against 80.9%), and it breaks three times as many correct words. We replace only when
one candidate is clearly closest.

**The test chat is harder than dev.** It has few missing Kazakh letters (19 words) and mostly
slang and typos, so top-1 falls from 93.6% to 38.9%. The system is still 2.6 times the baseline
and breaks 2.0% of correct words against 28.7%.

**A rule chosen on dev did not hold.** On dev, replacing an unknown word by its best suggestion
one edit away fixed 78% of typos instead of 15%. On the test it broke 6.9% of correct words: 242
of the 1 211 correct words are unknown to the system, and the rule fires exactly on unknown
words. The keyboard now leaves the rule off by default. This was decided after seeing the test,
so we report both versions from the same run and tuned nothing on it.

**Errors.** Of the 185 test errors of the version chosen on dev, 79 come from the one-edit rule,
27 are abbreviations missing from the slang list, 17 typos whose right form is known but not in
the top 3, and 16 right forms unknown to every list. On the synthetic test the remaining errors
are typos left as typed, forms never seen (mostly long compounds), a wrong form among several
possible ones, and pairs where both spellings are words. The defense notebook lists examples
from public text.

## 8. Limitations

- One development set of 346 words, used for all choices. One word is 0.3 points.
- The test on a new chat has 168 misspelled words, fewer than 200, and the default was changed
  after seeing it.
- The synthetic text is formal Wikipedia prose, and the random typos are simpler than real ones.
- The chats come from a few groups, mostly of students.

## 9. Conclusion

Counts, n-grams and edit distance restore Kazakh letters in mixed chat text with few wrong
changes. For an agglutinative language the important addition is a safe way to handle forms never
seen: a back-off list and learned endings. Typos and slang in real chats remain hard. The next
steps are a second labelled chat, a larger slang list and a study with real users of the
keyboard.

## References

1. M. Kernighan, K. Church, W. Gale. A spelling correction program based on a noisy channel
   model. COLING 1990.
2. V. Levenshtein. Binary codes capable of correcting deletions, insertions, and reversals.
   Soviet Physics Doklady 10(8), 1966.
3. F. Damerau. A technique for computer detection and correction of spelling errors.
   Communications of the ACM 7(3), 1964.
4. A. Makazhanov, O. Makhambetov, I. Sabyrgaliyev, Zh. Yessenbayev. Spelling correction for
   Kazakh. CICLing 2014, LNCS 8404. doi:10.1007/978-3-642-54903-8_44
5. G. Slamova, M. Mukhanova. Text normalization and spelling correction in Kazakh language.
   CEUR Workshop Proceedings, vol. 2268. https://ceur-ws.org/Vol-2268/paper25.pdf
6. A. Toleu, G. Tolegen, R. Mussabayev, A. Krassovitskiy, I. Ualiyeva. Data-driven approach for
   spellchecking and autocorrection. Symmetry 14(11), 2261, 2022. doi:10.3390/sym14112261
7. L. Baitenova, S. Tussupova, S. Mambetov, G. Munaitbas, G. Mukhamejanova. Hybrid artificial
   intelligence architectures for automatic text correction in the Kazakh language. Frontiers in
   Artificial Intelligence 8, 2025. doi:10.3389/frai.2025.1708566
8. M. Borisov, Zh. Kozhirbayev, V. Malykh. Low-resource machine translation for code-switched
   Kazakh-Russian language pair. NAACL Student Research Workshop, 2025. arXiv:2503.20007
9. D. Goldhahn, T. Eckart, U. Quasthoff. Building large monolingual dictionaries at the Leipzig
   Corpora Collection: from 100 to 200 languages. LREC 2012.
