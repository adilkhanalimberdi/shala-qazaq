# qazaq_nlp

Python core of shala-qazaq: autocorrect and suggestions for mixed Kazakh-Russian chat text.
No runtime dependencies, so the same logic can be exported to the browser extension.

## Modules

| Module | What it does |
|---|---|
| `tokenize` | Splits text into words, numbers, links, @mentions, #tags, `<NAME>` placeholders, spaces and symbols. Keeps offsets, so joining tokens gives the input back. |
| `alphabet` | Kazakh-only letters, the word skeleton (`қалай → калай`, chat variant `бізге → бызге`), case matching. |
| `guard` | Words autocorrect must leave alone: names in mid-sentence, Latin, all caps, words already typed with Kazakh letters. |

Planned: word language (kk/ru) by context, letter restoration, slang dictionary, n-gram model
for next word and completion. See `docs/decisions.md` for what autocorrect may and may not change.

## Commands

```bash
cd packages/qazaq_nlp
uv sync
uv run ruff check . && uv run ruff format --check .
uv run pytest
```
