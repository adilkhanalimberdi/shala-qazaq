"""Word frequencies the models are built from.

- kk: counts of correct Kazakh word forms (reference text plus chat words typed with Kazakh letters)
- ru: relative frequency of Russian words (from a general Russian word list)

Saved as one JSON file under data/models/ (never in git: it is derived from the team corpus).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .alphabet import has_kazakh_letters, is_cyrillic_word
from .tokenize import words


def count_words(texts: Iterable[str]) -> Counter[str]:
    counts: Counter[str] = Counter()
    for text in texts:
        counts.update(w.lower() for w in words(text) if is_cyrillic_word(w))
    return counts


@dataclass
class Lexicon:
    kk: Counter[str] = field(default_factory=Counter)
    ru: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.kk_total = sum(self.kk.values()) or 1

    def p_kk(self, word: str) -> float:
        return self.kk.get(word, 0) / self.kk_total

    def p_ru(self, word: str) -> float:
        return self.ru.get(word, 0.0)

    @classmethod
    def build(
        cls,
        reference_texts: Iterable[str],
        chat_texts: Iterable[str] = (),
        ru_freq: Mapping[str, float] | None = None,
        min_count: int = 2,
        chat_min_count: int = 2,
    ) -> Lexicon:
        """Reference text gives correct forms. From chat we only take words that already
        contain Kazakh letters: they show how people really write (барам ғой), and words
        typed without them are exactly what we cannot trust."""
        kk = Counter({w: c for w, c in count_words(reference_texts).items() if c >= min_count})
        chat = count_words(chat_texts)
        for w, c in chat.items():
            if c >= chat_min_count and has_kazakh_letters(w):
                kk[w] += c
        return cls(kk=kk, ru=dict(ru_freq or {}))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"kk": dict(self.kk.most_common()), "ru": self.ru}
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Lexicon:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(kk=Counter(data["kk"]), ru=data["ru"])
