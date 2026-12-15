"""Build and run the defense notebook.

Usage (from the repo root, needs the local data/ folder):
    uv run --project packages/qazaq_nlp --with nbformat==5.11.1 --with nbclient==0.11.0 \
        --with ipykernel==7.4.0 python research/defense/make_notebook.py

Writes research/defense/shala_qazaq.ipynb with its outputs. No cell prints team data: examples
are invented or come from the public reference text.
"""

from __future__ import annotations

from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

TEXT, CODE = "text", "code"

CELLS: list[tuple[str, str]] = [
    (
        TEXT,
        """# shala-qazaq: autocorrect for mixed Kazakh-Russian chat text

INF 376, track D (spell checking). No neural networks: word counts, n-grams, TF-IDF and edit
distance.

**Task.** The input is a chat message as typed, the output is the same message with Kazakh
letters restored and clear typos fixed, in the writer's own style.

| typed | wanted |
|---|---|
| `калай жагдайын` | `қалай жағдайын` |
| `бугин келмеймин` | `бүгін келмеймін` |
| `крч мен кеттим` | `крч мен кеттім` (slang is kept) |""",
    ),
    (TEXT, "## 1. Data\n\nOnly counts are printed: the messages are real people's chats."),
    (
        CODE,
        """import json
from collections import Counter
from pathlib import Path

from qazaq_nlp.data import load_corpus, load_typos

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "AGENTS.md").exists())
DATA = ROOT / "data"

corpus = load_corpus(DATA / "processed" / "corpus.csv")
print("team corpus:", len(corpus), "messages", dict(Counter(m.source for m in corpus)))
for split in ("train_full", "dev", "test"):
    part = load_corpus(DATA / "splits" / f"{split}.csv")
    print(f"{split}: {len(part)} messages, {sum(len(m.text.split()) for m in part)} words")
reference = (DATA / "processed" / "kk_reference.txt").read_text("utf-8").splitlines()
print("Kazakh reference sentences:", len(reference))
pairs = load_typos(DATA / "processed" / "typos.csv")
print("dev set:", len(pairs), "labelled words,",
      sum(p.typed.lower() != p.correct.lower() for p in pairs), "where the typed word differs")""",
    ),
    (
        TEXT,
        """## 2. The system

1. **Protect** names, capitals, Latin words.
2. **Kazakh letters:** every known form is indexed by its spelling without them.
3. **Context:** the three words before say whether the message is Kazakh or Russian.
4. **Typos:** character TF-IDF finds close words, weighted edit distance ranks them; a word is
   replaced only when one candidate is clearly closest.
5. **Suggestions** are ordered by `log P(word | two words before) - 3 * distance` (1/2/3-gram
   interpolation).
6. **Unknown words:** ask a big public word list, then cut the word into stem + ending.

Baseline: the known word with the smallest edit distance.""",
    ),
    (
        CODE,
        """from qazaq_nlp.keyboard import load_autocorrect
from qazaq_nlp.tokenize import Kind, tokenize

keyboard = load_autocorrect(DATA)


def fix(text: str) -> str:
    out, left = [], []
    for token in tokenize(text):
        word = token.text
        if token.kind is Kind.WORD:
            out.append(keyboard.correct(word, left))
            left.append(word)
        else:
            out.append(word)
    return "".join(out)


for phrase in ["калай жагдайын", "бугин сабакка бармаймын", "бзр жок крч",
               "привет как дела", "мен казакстанда турамын"]:
    print(f"{phrase!r:32} -> {fix(phrase)!r}")""",
    ),
    (TEXT, "Try your own input:"),
    (CODE, 'fix("кешке уйде боласын ба")'),
    (
        TEXT,
        """## 3. Results

Read from the result files of the evaluation scripts in `research/`.""",
    ),
    (
        CODE,
        """def load(name, file="results.json"):
    return json.loads((ROOT / "research" / name / file).read_text("utf-8"))


def table(header, rows):
    widths = [max(len(str(r[i])) for r in [header, *rows]) for i in range(len(header))]
    for row in [header, *rows]:
        print("  ".join(str(c).ljust(w) for c, w in zip(row, widths, strict=True)))


def percent(x):
    return f"{100 * x:.1f}%"


dev = load("autocorrect")
# The result files keep the key "(default)" for v5, the system chosen on dev. After the final
# test the keyboard runs v4 by default.
names = {"M0 identity": "M0 change nothing", "B1 nearest word": "B1 nearest word",
         "v1 restore": "v1 restore", "v2 strict": "v2 strict", "v3 lm ranking": "v3 lm ranking",
         "v4 back-off": "v4 back-off (default)",
         "v5 one-edit fix (default)": "v5 one-edit fix (chosen on dev)"}
print("Dev set, 346 real words")
table(["system", "top-1", "top-3", "accuracy", "precision", "correct words broken"],
      [[label, *[percent(dev[n][k]) for k in ("top1", "top@3", "accuracy", "precision",
                                              "false_change")]] for n, label in names.items()])""",
    ),
    (
        CODE,
        """synthetic = load("synthetic")
for rule, systems in synthetic.items():
    print(f"\\n200 unseen reference sentences, rule: {rule}")
    table(["system", "top-1", "top-3", "accuracy", "correct words broken"],
          [[n, *[percent(r[k]) for k in ("top1", "top@3", "accuracy", "false_change")]]
           for n, r in systems.items()])""",
    ),
    (
        CODE,
        """predict = load("predict")
print("Next word on dev chats (Kazakh letters ignored)")
table(["model", "top-1", "top-3", "keystrokes saved"],
      [[n, percent(r["top1:loose"]), percent(r["top3:loose"]), percent(r["ksr:loose"])]
       for n, r in predict.items()])""",
    ),
    (
        TEXT,
        """## 4. Final test

A new set labelled from the test chat, never used for training or tuning. It was run once, on
2026-12-16, with `research/final/final_test.py --all-labelled`, and every version was scored in
that one run. It has fewer than 200 misspelled words, so the 200+ come from the synthetic test
above (the course allows a rule-generated set). top-1 and top-3 are over the misspelled words
that are Kazakh letters, typos and abbreviations.

The one-edit rule of v5 broke many rare correct words here, so the keyboard now runs v4 by
default and the rule is a switch. This was decided after seeing the test: the report keeps v5 as
the system chosen on dev and shows v4 next to it. Nothing was tuned on the test.""",
    ),
    (
        CODE,
        """final = load("final")
print("Test set:", final["test_set"]["words"], "words,", final["test_set"]["misspelled"],
      "misspelled")
table(["system", "top-1", "top-3", "accuracy", "precision", "correct words broken"],
      [[label, *[percent(final[n][k]) for k in ("top1", "top@3", "accuracy", "precision",
                                                "false_change")]]
       for n, label in names.items() if n in final])""",
    ),
    (
        TEXT,
        """Mistakes of v5 on the test, by cause. Counts only: the words are real people's
messages.""",
    ),
    (
        CODE,
        """errors = load("final", "error_groups.json")
print("mistakes:", errors["errors"])
table(["cause", "words"], [[g, n] for g, n in errors["groups"].items()])""",
    ),
    (
        TEXT,
        """## 5. Error analysis with examples

The default system (v4) on the synthetic test. The sentences are from the public reference text, so
examples can be shown. The word list and the language model are rebuilt without them.""",
    ),
    (
        CODE,
        """import random
import sys

sys.path.insert(0, str(ROOT / "research" / "synthetic"))
from eval_synthetic import SEED, split_reference

from qazaq_nlp.data import load_slang
from qazaq_nlp.evaluate import left_context
from qazaq_nlp.keyboard import build_autocorrect, read_messages
from qazaq_nlp.synthetic import make_pairs, no_kazakh_letters, random_typo

held, rest = split_reference(reference)
unseen = build_autocorrect(
    rest,
    read_messages(DATA / "splits" / "train_full.csv"),
    json.loads((DATA / "models" / "ru_freq.json").read_text("utf-8")),
    load_slang(DATA / "processed" / "slang.csv"),
    json.loads((DATA / "external" / "kk_words_eval.json").read_text("utf-8")),
)

groups = {}
for rule in (no_kazakh_letters, random_typo(random.Random(SEED))):  # noqa: S311
    letters = rule is no_kazakh_letters
    for pair in make_pairs(held, rule):
        got = unseen.correct(pair.typed, left_context(pair))
        if got == pair.correct:
            continue
        if pair.typed == pair.correct:
            group = "a correct word was changed"
        elif letters and got == pair.typed:
            known = unseen.lexicon.p_kk(pair.correct) or unseen.backoff.knows(pair.correct)
            group = ("letters missed: both spellings are words" if unseen.known(pair.typed)
                     else "letters missed: right form known, not chosen" if known
                     else "letters missed: form never seen")
        elif letters:
            group = "letters: wrong form chosen"
        elif got == pair.typed:
            group = "typo left as typed"
        else:
            group = "typo replaced by a wrong word"
        groups.setdefault(group, []).append((pair.typed, pair.correct, got))

for group, errors in sorted(groups.items(), key=lambda g: -len(g[1])):
    print(f"\\n{group}: {len(errors)}")
    sample = random.Random(1).sample(errors, min(5, len(errors)))  # noqa: S311
    table(["typed", "right", "got"], [list(e) for e in sample])""",
    ),
    (
        TEXT,
        """## 6. Conclusions

- Against the baseline (smallest edit distance) the system is far ahead on top-1 overall, because
  the baseline does not restore Kazakh letters in words that already count as chat language. On
  typos alone the baseline is as good or better.
- The baseline breaks many correct words; we break about 1 in 100. For a keyboard that matters
  most.
- Kazakh morphology is the main source of unseen words. A back-off word list and stem + ending
  restoration raised letter restoration on unseen text from 82.8% to 94.1% (top-1).
- More data is not always better: YouTube comments made autocorrect worse and helped next-word
  suggestions only a little.
- Context from n-grams helps to order suggestions, but hardly changes what gets replaced.
- On a new chat the test is much harder than dev (top-1 38.9% against 93.6%): few missing Kazakh
  letters, mostly slang and typos. The system still has 2.6 times the baseline's top-1 and breaks
  2.0% of correct words against 28.7%.
- A rule chosen on dev did not hold: replacing an unknown word one edit away broke 6.9% of the
  test's correct words, because many of them are unknown to the keyboard. It is now off by
  default.

**Limits.** All thresholds were chosen on 346 dev words. The final test has fewer than 200
misspelled words, and the default was changed after seeing it. The synthetic text is formal, not
chat.""",
    ),
]


def main() -> None:
    cells = [new_markdown_cell(s) if kind == TEXT else new_code_cell(s) for kind, s in CELLS]
    notebook = new_notebook(cells=cells)
    notebook.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3"}
    path = Path(__file__).parent / "shala_qazaq.ipynb"
    NotebookClient(
        notebook, timeout=900, resources={"metadata": {"path": str(path.parent)}}
    ).execute()
    nbformat.write(notebook, path)
    print(f"written {path}")


if __name__ == "__main__":
    main()
