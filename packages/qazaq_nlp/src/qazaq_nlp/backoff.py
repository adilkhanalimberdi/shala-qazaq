"""What to do with a word our own lists do not know: ask a bigger, more formal word list.

The public corpora (Wikipedia, news) know many more forms than the team's chats, but they write
differently. So they never compete with our own frequencies: they are asked only about a word
nobody knows otherwise, as the lower level of a back-off model (course notebook 13).
"""

from __future__ import annotations

from collections.abc import Mapping

from .alphabet import KAZAKH_ONLY, has_kazakh_letters, skeleton
from .morphology import SuffixRestorer

# A word the list also has as typed is changed only to a form this many times more frequent.
RATIO = 10


class Backoff:
    def __init__(self, forms: Mapping[str, int], endings: SuffixRestorer | None = None) -> None:
        """`forms`: word -> count in the big list. `endings`: for words in no list at all."""
        self.forms = forms
        self.endings = endings
        best: dict[str, str] = {}
        for word, count in forms.items():
            if not has_kazakh_letters(word):
                continue
            for typed in (skeleton(word), skeleton(word, chat=True)):
                if typed not in best or count > forms[best[typed]]:
                    best[typed] = word
        self.best = best

    def knows(self, word: str) -> bool:
        return word.lower() in self.forms

    def restore(self, typed: str) -> str | None:
        """The word with its Kazakh letters, or None to leave it as typed."""
        word = typed.lower()
        form = self.best.get(skeleton(word)) or self.best.get(skeleton(word, chat=True))
        if form and all(a == b for a, b in zip(word, form, strict=True) if a in KAZAKH_ONLY):
            if word in self.forms and self.forms[form] < RATIO * self.forms[word]:
                return None
            return form if form != word else None
        if self.endings is None or self.knows(word):
            return None
        return self.endings.restore(word)
