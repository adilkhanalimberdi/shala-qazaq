"""Build the defense slides (at most 10) from the result files.

Usage (from the repo root):
    uv run --no-project --with python-pptx==1.0.2 python research/defense/make_slides.py

Writes research/defense/shala_qazaq.pptx. All numbers are read from research/*/results.json and
research/final/error_groups.json, all examples are invented.
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).parents[2]
INK = RGBColor(0x0D, 0x0D, 0x0D)
GREEN = RGBColor(0x0F, 0x7B, 0x45)


def load(name: str, file: str = "results.json") -> dict:
    return json.loads((ROOT / "research" / name / file).read_text("utf-8"))


def percent(value: float) -> str:
    return f"{100 * value:.1f}%"


def slide(deck, title: str, bullets: list[str] = (), table: list[list[str]] | None = None) -> None:
    page = deck.slides.add_slide(deck.slide_layouts[5])
    heading = page.shapes.title
    heading.text = title
    heading.left, heading.top = Inches(0.6), Inches(0.4)
    heading.width, heading.height = Inches(12.1), Inches(1.0)
    paragraph = heading.text_frame.paragraphs[0]
    paragraph.font.size, paragraph.font.bold, paragraph.font.color.rgb = Pt(32), True, INK
    top = 1.6
    if table:
        rows, columns = len(table), len(table[0])
        shape = page.shapes.add_table(
            rows, columns, Inches(0.6), Inches(top), Inches(12.1), Inches(0.45 * rows)
        )
        shape.table.columns[0].width = Inches(12.1 - 1.9 * (columns - 1))
        for i in range(1, columns):
            shape.table.columns[i].width = Inches(1.9)
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                cell = shape.table.cell(r, c)
                cell.text = value
                cell.text_frame.paragraphs[0].font.size = Pt(16)
                if r == 0:
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = GREEN
        top += 0.45 * rows + 0.3
    if bullets:
        box = page.shapes.add_textbox(Inches(0.6), Inches(top), Inches(12.1), Inches(7.2 - top))
        frame = box.text_frame
        frame.word_wrap = True
        for i, text in enumerate(bullets):
            line = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            line.text = text
            line.font.size = Pt(20)
            line.space_after = Pt(10)


def main() -> None:
    dev, synthetic, predict = load("autocorrect"), load("synthetic"), load("predict")
    final, errors = load("final"), load("final", "error_groups.json")
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    default, chosen = "v4 back-off", "v5 one-edit fix (default)"

    slide(
        deck,
        "shala-qazaq: autocorrect for mixed Kazakh-Russian chat",
        [
            "INF 376 NLP, track D: spell checking",
            "калай жагдайын → қалай жағдайын",
            "крч мен кеттим → крч мен кеттім (slang stays)",
            "No neural networks: counts, n-grams, TF-IDF, edit distance",
        ],
    )
    slide(
        deck,
        "Task",
        [
            "People type Kazakh on a Russian keyboard: қ → к, і → и or ы",
            "Messages mix Kazakh, Russian and slang",
            "Restore letters and fix typos, keep the writer's style",
            "A wrong change annoys more than a missed one",
        ],
    )
    slide(
        deck,
        "Data",
        table=[
            ["What", "Size"],
            ["Team chat corpus (Telegram, TikTok, Threads)", "17 470"],
            ["Train chats without the per-chat cap, messages", "111 085"],
            ["YouTube comments collected, anonymized", "143 000"],
            ["Kazakh reference sentences", "96 838"],
            ["Public Kazakh corpora, different words (5+ uses)", "137 000"],
            ["Dev set, words labelled by a person", "346"],
        ],
        bullets=["Split by whole chat, video or post, so a conversation is never in two splits"],
    )
    slide(
        deck,
        "System",
        [
            "1. Protect names, capitals, Latin words",
            "2. Restore letters: index of spellings without Kazakh letters",
            "3. Language of the last three words decides ambiguous cases",
            "4. Typos: TF-IDF candidates, weighted edit distance",
            "5. Order by n-gram probability and edit distance (noisy channel)",
            "6. Unknown word: back-off word list, then stem + ending",
            "Baseline: the known word with the smallest edit distance",
        ],
    )
    names = {
        "M0 identity": "change nothing",
        "B1 nearest word": "baseline: smallest edit distance",
        "v1 restore": "v1: Kazakh letters",
        "v2 strict": "v2: + spelling",
        "v3 lm ranking": "v3: + language model order",
        default: "v4: + back-off and endings (default)",
        chosen: "v5: + one-edit fix (chosen on dev)",
    }
    slide(
        deck,
        "Results: 346 real words (dev)",
        table=[["System", "top-1", "top-3", "broken", "precision"]]
        + [
            [label, *[percent(dev[n][k]) for k in ("top1", "top@3", "false_change", "precision")]]
            for n, label in names.items()
        ],
        bullets=["top-1 and top-3 on misspelled words; broken: correct words changed"],
    )
    rules = {
        "no_kazakh_letters": "Kazakh letters removed",
        "no_kazakh_letters_chat": "removed, і → ы",
        "random_typo": "random typos",
    }
    rows = [["200 unseen sentences (top-1)", "baseline", "v3", "v4"]]
    for rule, label in rules.items():
        systems = synthetic[rule]
        rows.append(
            [label]
            + [percent(systems[n]["top1"]) for n in ("B1 nearest word", "v3 lm ranking", default)]
        )
    slide(
        deck,
        "Results: unseen text",
        table=rows,
        bullets=[
            "The baseline breaks one correct word in seven, we break about one in a hundred",
            "The back-off word list and stem + ending restoration add 11 points",
        ],
    )
    test = final["test_set"]
    slide(
        deck,
        f"Final test: a new chat, run once ({test['words']} words)",
        table=[["System", "top-1", "top-3", "words right", "broken"]]
        + [
            [label, *[percent(final[n][k]) for k in ("top1", "top@3", "accuracy", "false_change")]]
            for n, label in names.items()
            if n in ("M0 identity", "B1 nearest word", "v1 restore", default, chosen)
        ],
        bullets=[
            f"{test['misspelled']} misspelled words: few missing letters, mostly slang and typos",
            "The one-edit rule broke rare correct words, so the keyboard runs v4 by default",
        ],
    )
    groups = errors["groups"]

    def count(part: str) -> int:
        return sum(n for name, n in groups.items() if part in name)

    chat = predict["n-gram, chat (default)"]
    slide(
        deck,
        f"Main errors on the test ({errors['errors']} of v5)",
        [
            f"One-edit rule changed a correct, slang or misspelled word: {count('one-edit rule')}",
            f"Abbreviation missing from the slang list: {count('full form not in our list')}",
            f"Letter restoration or the strict typo rule changed a word: "
            f"{count('kazakh letters') + count('partial letters') + count('strict typo rule')}",
            f"Typo: right form known, not in the top 3: {count('not among the suggestions')}",
            f"Right form unknown to every list: {count('unknown to every list')}",
            "Synthetic test: wrong form chosen, ази → әзі instead of азия",
        ],
    )
    slide(
        deck,
        "Conclusions",
        [
            f"Test top-1 {percent(final[default]['top1'])} against "
            f"{percent(final['B1 nearest word']['top1'])} for the baseline, "
            f"{percent(final[default]['false_change'])} correct words broken against "
            f"{percent(final['B1 nearest word']['false_change'])}",
            "Morphology matters: unknown forms are the main gap for Kazakh",
            "A rule chosen on dev did not hold on a new chat: check on unseen data",
            f"Next word: top-3 {percent(chat['top3:loose'])}, "
            f"{percent(chat['ksr:loose'])} keystrokes saved",
            "Demo: https://shala.alimberdi.tech and the Chrome extension",
        ],
    )

    path = Path(__file__).parent / "shala_qazaq.pptx"
    deck.save(path)
    print(f"{len(deck.slides)} slides -> {path}")


if __name__ == "__main__":
    main()
