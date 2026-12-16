# Data

Description of the datasets. The data itself is never in git: it lives in the team Drive
(`shalaQazaq/data/processed/`) and locally in `data/processed/` (gitignored).

## corpus.csv: real chat messages

Columns: `source, chat_id, message_id, user_id, date, text`.

| Source | Groups | Messages |
|---|---|---|
| Telegram | 5 chats | 14 316 |
| TikTok comments | 15 videos | 1 971 |
| Threads replies | 11 posts | 1 183 |
| **Total** | | **17 470** |

Collected by the team (notebook `01_data_parsing.ipynb`, checked by 20 rules).

Filtering, in order (messages left after each step):

| Step | Telegram | Threads | TikTok |
|---|---|---|---|
| all | 163 539 | 1 478 | 2 845 |
| duplicates removed | 162 604 | 1 455 | 2 845 |
| service messages removed | 162 436 | 1 455 | 2 845 |
| bots removed | 162 432 | 1 455 | 2 845 |
| forwarded removed | 161 348 | 1 455 | 2 845 |
| empty removed | 147 221 | 1 423 | 2 738 |
| no letters removed | 138 836 | 1 248 | 2 012 |
| longer than 40 words removed | 138 427 | 1 186 | 2 007 |
| link only removed | 135 861 | 1 186 | 1 972 |
| copy-paste removed | 135 761 | 1 183 | 1 971 |
| at most 3 500 newest per chat | 14 316 | 1 183 | 1 971 |

The cap of 3 500 per chat keeps one big chat from dominating the corpus.

Privacy:
- `user_id` and `chat_id` are salted hashes. The salt is not in the data.
- Names, usernames, links, phones and e-mails are replaced with `<NAME>`, `<USER>`, `<URL>`,
  `<PHONE>`, `<EMAIL>`. Names come from a list of 80, so a name outside it can remain.
  The corpus is never published; examples for slides and the paper are picked by hand.
- Texts are kept exactly as typed. No spelling fixes, no LLM rewriting.

## typos.csv: labelled test pairs

Columns: `typed, correct, is_slang, context`. 346 rows, all real words from the corpus,
checked by a person. About 40% are Kazakh words typed without Kazakh letters
(`калай → қалай`), 26% have no error (`typed = correct`), 47 are slang abbreviations
(`пж → пожалуйста`). `context` is the message the word came from; those messages are
removed from train (`drop_test_contexts`).

Note: autocorrect keeps the user's style (see `decisions.md`), so for slang rows the expected
behaviour is a suggestion, not a silent replacement.

## slang.csv: slang dictionary

Columns: `short, full, lang`. 147 entries. `full = short` means "no full form, leave as is".
Entries that are synonyms or translations (`кринж → стыдно`) are treated as "leave alone".

## kk_reference.txt: correct Kazakh forms

96 838 sentences of Kazakh Wikipedia (Leipzig corpus, 2021). Used only as a list of correct
word forms, not as chat data.

## Survey answers

Collected by survey.alimberdi.tech, exported with `survey-manage export`. `rewrite` answers
give pairs "correct sentence → how a person typed it". They are an independent test set.
People often reword the sentence, not only drop letters (made-up example: `Мен сені күтіп тұрмын, тезірек шық` →
`тез шык кутып турм`), so the pairs are not aligned word by word. To score autocorrect on them,
each typed answer gets a hand-written expected form in the user's own style
(made-up: `бугын погода суык` → `бүгін погода суық`). This labelling is done by the team, not by an LLM.

## Do not use

`token_freq.csv` and `name_candidates.csv` were computed on the whole corpus, test included.
Using them would leak the test set into training.

## Split

`research/data/make_split.py` splits by whole group (chat, video, post), separately per source,
largest groups first, each to the split furthest below its target (70/15/15). With four
Telegram chats of 3 500 messages one whole chat goes to test and the small chat to dev.
The manifest `research/data/split_manifest.json` stores group ids and counts only.
