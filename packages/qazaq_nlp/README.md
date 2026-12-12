# qazaq_nlp

Python core of shala-qazaq: autocorrect and suggestions for mixed Kazakh-Russian chat text.
No runtime dependencies, so the same logic can be exported to the browser extension.

## Modules

| Module | What it does |
|---|---|
| `tokenize` | Splits text into words, numbers, links, @mentions, #tags, `<NAME>` placeholders, spaces and symbols. Keeps offsets, so joining tokens gives the input back. |
| `alphabet` | Kazakh-only letters, the word skeleton (`қалай → калай`, chat variant `бізге → бызге`), case matching. |
| `guard` | Words autocorrect must leave alone: names in mid-sentence, Latin, all caps, words already typed with Kazakh letters. |
| `data` | Loaders for corpus/typos/slang, split by whole chat/video/post, removal of test contexts from train. |
| `lexicon` | Word frequencies: correct Kazakh forms, Russian list, chat forms. Saved as JSON in `data/models/`. |
| `restore` | Kazakh letter restoration: word table by skeleton (plus chat variant і → ы), partial restoration, letter model. |
| `spell` | Typo candidates: char 2/3-gram TF-IDF retrieval, weighted Damerau-Levenshtein (keyboard neighbours, dropped vowels, қ/к). |
| `slang` | Tells abbreviations (`крч → короче`) from synonyms (`кринж → стыдно`). |
| `autocorrect` | Puts it together: guard rules, language prior from previous words, restore, strict spelling, slang as suggestion. |
| `evaluate` | Shared metrics: fixed, false change, accuracy, suggest@k for autocorrect; top-1/top-3 and keystroke saving rate for suggestions. `Identity` is the do-nothing baseline. |

Planned: n-gram model for next word and completion. See `docs/decisions.md` for what autocorrect may and may not change.

## Commands

```bash
cd packages/qazaq_nlp
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pytest
```
