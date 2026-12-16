# Shala Qazaq

<img src="apps/playground/static/icon.svg" alt="" width="72" align="right">

A keyboard helper for mixed Kazakh-Russian chat text ("шала қазақ"), the way people actually
type it: autocorrect on space, completion of the current word and next-word suggestions.

```
калай жагдай крч   →   қалай жағдай крч       Kazakh letters back, slang kept
отрмын             →   отырмын                typo fixed
рахмт              →   рахмет                 unsure: offered, not replaced
кал                →   қалай, қалды           completion of the word
қалай              →   кетті, болады          next word
```

Classic NLP only: n-gram language models, char n-gram TF-IDF and weighted Damerau-Levenshtein
distance. No neural networks. A student project for the SDU NLP course INF 376, track D "Spell
checking", by a team of three.

**Try it:** https://shala.alimberdi.tech · [Chrome extension](apps/extension) ·
[privacy](https://shala.alimberdi.tech/privacy)

## Results

Final test: 1,379 words from a chat the system never saw, run once on 2026-12-16.

| | No change | Baseline | v1 | **v4 (default)** | v5 |
|---|---|---|---|---|---|
| Words right after autocorrect | 91.8% | 64.8% | 92.8% | **92.0%** | 86.6% |
| Correct words broken | 0% | 28.7% | 0.8% | **2.0%** | 6.9% |
| Errors: right form first (113 words) | 0% | 15.0% | 25.7% | **38.9%** | 38.9% |
| Errors: right form in top 3 | 0% | 24.8% | 25.7% | **42.5%** | 42.5% |

- Kazakh letters restored: 99.3% on the dev set (346 words labelled by hand).
- Next word: right one in the top 3 for 9.4% of words, keystrokes saved 19.9%.
- The model online learns only the chats' common language (an n-gram stays only if it is in 5+
  messages from 2+ chats, no names): 81.8% words right on dev against 82.4% for the full model,
  with 20 times fewer word sequences.

The main lesson: in chat most words are already right, so not breaking them matters more than
fixing many. Details: [research/final](research/final/README.md), [paper draft](docs/paper/paper.md).

## How it works

Each finished word goes through five steps and changes only when the change is clearly more
likely than the word as typed:

1. **Guard:** Latin, CAPS, names and slang are left alone.
2. **Letters:** the word's skeleton without Kazakh letters (`қалай → калай`) gives the
   candidates; an n-gram model and the language of the neighbours pick one.
3. **New forms:** stem plus ending with vowel harmony, and a large public word list.
4. **Typos:** char TF-IDF finds close words, weighted edit distance (`қ↔к` costs 0.2) and the
   language model rank them.
5. **Unsure:** keep the word, show suggestions.

## Repository

| Path | What |
|---|---|
| [`packages/qazaq_nlp`](packages/qazaq_nlp) | the NLP core: tokenizer, guard rules, letter restoration, spellchecker, n-grams, prediction (Python, no dependencies) |
| [`apps/playground`](apps/playground) | the site and its API (`/api/correct`, `/api/suggest`), standard library HTTP server |
| [`apps/extension`](apps/extension) | the Chrome extension (Manifest V3, plain JavaScript) and its [store listing](apps/extension/store) |
| [`research`](research) | experiments, each folder a question with a script, a README and `results.json` |
| [`apps/survey-api`](apps/survey-api), [`apps/survey-web`](apps/survey-web), [`db`](db) | the data collection survey (FastAPI, React, Postgres) |
| [`infra`](infra) | Docker Compose, nginx, Caddy, deploy and backup scripts |
| [`docs`](docs) | documentation, stage notes in Russian, defense materials, paper draft |

Real data (chats, survey answers, labels) never goes into git; it stays in the gitignored `data/`
folder and the team Drive.

## Quick start

You need Python 3.13 with [uv](https://docs.astral.sh/uv/) and Node 22.

```bash
# NLP core: lint and tests
cd packages/qazaq_nlp && uv sync && uv run ruff check . && uv run pytest

# extension: unit tests
cd apps/extension && node --test

# the site with the full model on your computer (needs the local data/ folder)
uv run --project packages/qazaq_nlp python apps/playground/server.py   # http://127.0.0.1:8765
```

Install the extension without the store: `chrome://extensions` → Developer mode → Load unpacked →
`apps/extension`, then open its popup on a site and turn on "На этом сайте".

The survey has its own guide: [docs/survey.md](docs/survey.md).

## Documentation

- For the team, in Russian: [all materials in one list](docs/materials.md), stage notes in
  [`docs/stages`](docs/stages), [defense guide](docs/defense/guide.md),
  [cheat sheet](docs/defense/cheatsheet.md).
- How it is built and run: [architecture](docs/architecture.md), [security](docs/security.md),
  [deployment](docs/deployment.md), [public demo](docs/public-demo.md),
  [git workflow](docs/git-workflow.md), [decisions](docs/decisions.md).
- Data: [collection](docs/data-collection.md), [data](docs/data.md),
  [labelling the test set](docs/labelling-test-set.md), [course brief](docs/final-project.md).

## Team

- Adilkhan: code, models, deployment
- Teammates: data collection and labelling ([data collection](docs/data-collection.md))

## License

Private repository, all rights reserved. Third-party code keeps its own license: Inter font (SIL
Open Font License), skills in `.claude/skills/` (Apache-2.0).
