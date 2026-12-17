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

## 2026-12-15 Train on the full chats, count a chat form from 20 uses

The team corpus keeps 3 500 messages per chat. For train only we rebuild the same chats without
the cap (337 000 words instead of 40 000; the rebuild with the cap gives the corpus back exactly).
Dev and test are unchanged. With more text, common typos repeat, so autocorrect counts a form as
a word only from 20 uses.

## 2026-12-15 Public corpora are a back-off, endings are learned

Word counts from two Leipzig corpora (CC BY) are asked only about a word our own lists do not
know, and unknown forms are cut into a known stem and a common ending. Restoring letters in unseen
text rose from 85% to 95% on development data, dev top-1 stayed. Merging the lists instead made
real chat words worse. Numbers: `research/coverage/README.md`.

## 2026-12-15 YouTube comments only for next-word suggestions

They made autocorrect worse on dev and helped prediction a little, the Kazakh ones most.

## 2026-12-15 The final test is not run yet

The labelled sheet has 76 misspelled words, the course asks for 200. Running the test now and
again after adding rows would mean looking at it twice, so it waits for the second sheet.

## 2026-12-15 A public demo uses a model without chats

The chats are private, and a model made from them holds their words and word pairs, so a public
site must not ship it. `--public` builds the keyboard from public text only (Wikipedia
sentences, the Leipzig word counts, the Russian list, the team's slang list). On dev it reaches
86.8% top-1 and 91.9% top-3, against 93.6% and 97.0% with the chats, and breaks no correct
word. Typos are the weak part (58.8% against 82.4% top-1). Numbers: `research/public/`.

## 2026-12-15 The final test is a script that runs once

`research/final/final_test.py` refuses to run when its result file exists or when the set has
fewer than 200 misspelled words. It scores change nothing, the baseline and the final system.

## 2026-12-15 The Chrome extension is a thin client, off by default on every site

The extension sends the current line up to the caret (at most 300 characters) to the playground
server and shows the answer; the models stay in Python. Shipping them as JSON would put about
2 GB of models into every browser, and the chats' words into a file anyone can copy. It is off on
every site until the writer turns it on in the popup, skips password, card, code and other
private fields, and talks to the server only from its background worker. Plain http only to this
computer. This replaces the earlier plan in "Monorepo layout" to load an exported model.

## 2026-12-15 An unknown word one edit from its best suggestion is replaced

The strict typo rule fixed 15% of the dev typos while the right word was the first suggestion
for 81%. Now a word no list knows is replaced by its best suggestion when the two are one edit
apart. Dev accuracy rose from 82.4% to 94.5%, correct words broken from 1.1% to 2.2%. Checked on
the synthetic test before the choice was kept: typos fixed 33% to 60%, broken 0.4% to 0.9%. Two
edits fix nothing more on dev and make three more wrong changes. The playground had a similar rule of its own; now both use the core one.

## 2026-12-15 Suggestions never offer names from the chats

A word written with a capital letter inside a sentence at least half the time counts as a name
and is never suggested. It hides about 5 500 words and costs nothing measurable (dev next-word
top-3 9.4% before and after).

## 2026-12-16 The final test is run: v5 breaks too many unknown correct words

All labelled rows are in: 1 379 words from the test chat, 168 misspelled (104 of them slang).
That is below the course's 200 real words, but the course takes real or rule-generated
misspelled words, and the synthetic set has over 200, so the real set was run once with
`--all-labelled`. Every version was scored in that one run.

| | change nothing | v1 | v4 | v5 |
|---|---|---|---|---|
| words right | 91.8% | 92.8% | 92.0% | 86.6% |
| correct words broken | 0% | 0.8% | 2.0% | 6.9% |
| top-1 / top-3 | 0 / 0 | 25.7% / 25.7% | 38.9% / 42.5% | 38.9% / 42.5% |

The labelling sheet was mostly words the keyboard did not know, and most of them turned out to
be right (rare words, chat forms, lowercase names). The one-edit rule fires exactly on those: it
made 79 of the 185 mistakes (`research/final/error_groups.json`). On dev it looked like a win
because dev has few unknown correct words. Nothing was tuned on the test after the run.

## 2026-12-16 The keyboard goes back to v4 by default

After the final test the one-edit rule is a switch ("Смелее с опечатками"), off by default and on
in the "Смелая" preset; the extension uses the server's defaults. This choice was made after
seeing the test, between versions that were all scored in that one run, so the report keeps v5
as the system chosen on dev and shows v4 next to it. No setting was tuned on the test.


## 2026-12-16 The model put online learns only the chats' common language

The owner's laptop cannot keep the 2 GB server running, so the keyboard goes to a free Hugging
Face Space. Everything in a public Space can be downloaded, the model too, so it may not carry
what one chat alone says. The shared model keeps a word, word pair or triple only when at least
5 messages from at least 2 chats use it, never keeps a name, and ships counts, not messages
(`qazaq_nlp.share`, `qazaq_nlp.export`). On dev it costs 0.6 points of words right (82.4% to
81.8%), nothing in broken words, and 1.2 points of keystrokes saved (19.9% to 18.7%); it needs
1.6 GB instead of 2 GB. Thresholds picked on dev among four variants (`research/share`). Kaggle
was not used: it runs notebooks for hours, not a server that answers requests all day.

## 2026-12-16 The keyboard runs on the team server, not on Hugging Face

A Docker Space on free hardware now needs a PRO subscription. The team server has 1.9 GB for all
its projects, so the shared model was made to load compactly (each word stored once, no follower
index for autocorrect): 0.9 GB instead of 1.6 GB, with the same answers. It runs as its own
compose project behind nginx at shala.alimberdi.tech; the image is built locally because CI never
sees the data, and sent over SSH (`infra/keyboard/deploy.sh`).

## 2026-12-16 The keyboard never offers swear words

A friend testing the keyboard got Russian and Kazakh mat among the suggestions: the chats have it,
so the model learned it. Swear words now stay out of every suggestion, completion, next word and
fix (`qazaq_nlp.profanity`); a swear word the writer types is left as typed. The filter is in the
code every answer goes through, not in the model, so the list can grow without rebuilding it. Most
roots match only at the start of a word or after a prefix, because plain substrings block
ordinary words (`хлеб`, `корабля`, `тихую`, Kazakh `көтеру`). It blocks 72 of the 111,488 words of
the shared model. Quality numbers are not rerun: these words are rare and never the right fix.

## 2026-12-17 Slang suggestions are an opt-in switch

Part of the team saw the keyboard as a helper that speaks the writer's chat language, not only
one that restores letters. A first step (#59): a "Suggest slang" switch on the site, off by
default. It offers slang for a standard word (`короче` -> `крч`, `білмеймін` -> `блмим`) and slang
that fits the phrase, ranked by n-gram continuation and TF-IDF over a hand-made list of slang
cues (`slang_lexicon.py`). Swear words and names are never offered. With the switch off every
answer is the same as before (checked on 17 phrases against the shared model); it adds about
2 MB and 0.2 s to loading. The extension does not use it yet. It was not evaluated: the final
test stays as it was, and the cue list still needs a native speaker's check. Adapting to one
writer's own style is a separate idea, not done.

## 2026-12-17 The extension also goes to Firefox

The owner uses Firefox, and the extension's code is plain WebExtension JavaScript, so it is one
code for both browsers. `pack.py` writes a second zip whose manifest Firefox accepts: the
background as a module script instead of a service worker, the add-on id, and the data it sends
(`data_collection_permissions`: personal communications and website content, as in the Chrome
form). Firefox 140 is the minimum, the first that shows that consent itself. One fix came from
testing in real Firefox: its site patterns cannot hold a port, so `sitePattern` drops it (a
pattern without a port covers every port in both browsers; the page script still checks the exact
site). Texts say "the browser" instead of "Chrome". `test/e2e_firefox.py` checks the Firefox
build in Firefox 162. Firefox for Android is not checked yet, so it is not offered there.
