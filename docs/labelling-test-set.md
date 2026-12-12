# Labelling the test set

The test set for track D is labelled by a person on the team. Nobody tunes the system on it.

1. Run `research/data/make_annotation_sheet.py`. It writes `data/annotation/test_sheet.csv`
   (local only, never in git): words from the test chat with the message they came from.
2. For every row fill in:
   - `correct`: the word as the writer meant it, **in the writer's own style**. Restore Kazakh
     letters and fix real typos, but keep colloquial forms and slang:
     `калай → қалай`, `керк → керек`, but `барам` stays `барам`, `кринж` stays `кринж`.
     If the word is already right, copy it unchanged.
   - `is_slang`: `1` for a slang abbreviation (`крч`, `пж`), with the full form in `correct`
     (`короче`). Otherwise leave empty or `0`.
   - A row you cannot decide (a name, a word you do not know): delete the row.
3. Do not use an LLM or any tool to fill the sheet. Typos and slang are the data.
4. Aim for at least 200 rows where `typed` and `correct` differ.
5. Save as `data/processed/test_typos.csv` with columns `typed, correct, is_slang, context`
   (the `id` column can stay) and upload it to the team Drive.
