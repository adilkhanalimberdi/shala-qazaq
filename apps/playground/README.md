# Playground

A local page to type in and watch the keyboard work: autocorrect, suggestions, and a switch for
every behaviour. For trying things and for the defense. It listens on 127.0.0.1 only, needs no
internet and logs no text.

```bash
uv run --project packages/qazaq_nlp python apps/playground/server.py
```

Then open http://127.0.0.1:8765. It needs the local `data/` folder:

- `data/splits/train_full.csv` (`research/collect/telegram.py`)
- `data/splits/train_kk_youtube.csv` (`research/collect/merge.py --kazakh-only --out ...`),
  optional, for next-word suggestions
- `data/models/lexicon.json` and `ru_freq.json` (`research/autocorrect/build_lexicon.py`)
- `data/processed/kk_reference.txt` and `slang.csv` (team Drive)
- `data/external/kk_words.json` (`research/corpus/external_words.py`); without it the page works,
  but knows fewer words

Tests (no data needed):

```bash
cd packages/qazaq_nlp
uv run pytest -q ../../apps/playground
```

The font is Inter from `@fontsource-variable/inter` 5.3.0 (SIL Open Font License, `static/fonts/LICENSE`),
kept in the repo so the page works offline.
