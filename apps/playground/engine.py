"""The keyboard behind the playground page: one decision per finished word, plus suggestions.

The switches on the page arrive as `Settings`. The models are loaded once; a request only
changes a shallow copy of the autocorrect.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path

from qazaq_nlp.alphabet import has_kazakh_letters, is_cyrillic_word, match_case
from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import SlangEntry, load_slang
from qazaq_nlp.export import load_keyboard
from qazaq_nlp.guard import is_sentence_start
from qazaq_nlp.keyboard import (
    TYPO_FIX_EDITS,
    build_predictor,
    load_autocorrect,
    read_messages,
    read_public_counts,
    read_reference,
)
from qazaq_nlp.predict import Predictor, names
from qazaq_nlp.tokenize import Kind, Token, tokenize


@dataclass(frozen=True)
class Settings:
    autocorrect: bool = True
    accept_on_space: bool = True
    restore_letters: bool = True
    complete_partial: bool = True
    fix_typos: bool = True
    one_edit_fix: bool = False
    use_context: bool = True
    guess_letters: bool = False
    replace_slang: bool = False
    protect_names: bool = True
    protect_caps: bool = True
    margin: float = 1.0
    typo_reach: float = 0.6
    suggest_fixes: bool = True
    complete_word: bool = True
    next_word: bool = True
    use_language_model: bool = True
    count: int = 3

    @classmethod
    def parse(cls, data: object) -> Settings:
        """Settings from a request; unknown keys and wrong types are rejected."""
        if not isinstance(data, Mapping):
            raise ValueError("settings")
        defaults = {f.name: f.default for f in fields(cls)}
        values = {}
        for name, value in data.items():
            if name not in defaults:
                raise ValueError("settings")
            kind = type(defaults[name])
            number = kind is float and type(value) is int
            if type(value) is not kind and not number:
                raise ValueError("settings")
            values[name] = kind(value)
        settings = cls(**values)
        if not (0 <= settings.margin <= 5 and 0 <= settings.typo_reach <= 2):
            raise ValueError("settings")
        if not 1 <= settings.count <= 8:
            raise ValueError("settings")
        return settings


def split_last_word(text: str) -> tuple[list[Token], int | None]:
    """Tokens of the current line and the index of the word that ends it, if one does."""
    tokens = tokenize(text.rsplit("\n", 1)[-1])
    ends_with_word = bool(tokens) and tokens[-1].kind is Kind.WORD
    return tokens, len(tokens) - 1 if ends_with_word else None


def words_of(tokens: list[Token]) -> list[str]:
    return [t.text for t in tokens if t.kind is Kind.WORD]


class Engine:
    def __init__(self, autocorrect: Autocorrect, predictor: Predictor) -> None:
        """`autocorrect` needs a spelling index and a language model."""
        self.base = autocorrect
        self.predictor = predictor

    @classmethod
    def load(cls, data: Path, public_only: bool = False) -> Engine:
        """Models from the local `data/` folder (never in git).

        `public_only`: no chats. Next-word suggestions then learn from the reference text.
        """
        reference = read_reference(data / "processed")
        ru = json.loads((data / "models" / "ru_freq.json").read_text("utf-8"))
        autocorrect = load_autocorrect(data, public_only)
        # Prediction also learns from the Kazakh YouTube comments when they were collected;
        # autocorrect does worse with them (research/coverage).
        path = data / "splits" / "train_kk_youtube.csv"
        if public_only:
            chat = reference
        else:
            chat = read_messages(path if path.exists() else data / "splits" / "train_full.csv")
        # Names of people from the chats are never offered (`names`).
        predictor = build_predictor(reference, chat, ru, names(chat))
        return cls(autocorrect, predictor)

    @classmethod
    def from_file(cls, path: Path, data: Path) -> Engine:
        """The keyboard saved by `qazaq_nlp.export` (no chat needed), with the public files
        from `data/`: Russian frequencies, the slang list, the public word counts."""
        autocorrect, predictor = load_keyboard(
            path,
            json.loads((data / "models" / "ru_freq.json").read_text("utf-8")),
            load_slang(data / "processed" / "slang.csv"),
            read_public_counts(data),
        )
        return cls(autocorrect, predictor)

    def _configured(self, settings: Settings) -> Autocorrect:
        keyboard = copy.copy(self.base)
        keyboard.margin = settings.margin
        keyboard.use_context = settings.use_context
        keyboard.use_letters = settings.guess_letters
        keyboard.use_partial = settings.complete_partial
        keyboard.spell_max_distance = settings.typo_reach
        keyboard.fix_edits = TYPO_FIX_EDITS if settings.one_edit_fix else 0
        if not settings.use_language_model:
            keyboard.language_model = None
        return keyboard

    def decide(self, tokens: list[Token], index: int, settings: Settings) -> tuple[str, str]:
        """(word to put in the text, why). The word is unchanged for every `keep_*` reason."""
        word = tokens[index].text
        lowered = word.lower()
        keyboard = self._configured(settings)
        if not settings.autocorrect:
            return word, "keep_off"
        if not is_cyrillic_word(word):
            return word, "keep_latin"
        if settings.protect_caps and len(word) > 1 and word.isupper():
            return word, "keep_caps"
        capital = word[:1].isupper() and not word.isupper()
        if settings.protect_names and capital and not is_sentence_start(tokens, index):
            return word, "keep_name"
        slang: SlangEntry | None = keyboard.slang.get(lowered)
        if slang and settings.replace_slang:
            return match_case(word, slang.full), "slang"
        if lowered in keyboard.slang_words:
            return word, "keep_slang"

        left = words_of(tokens[:index])
        partial = has_kazakh_letters(lowered)
        if (partial or settings.restore_letters) and (fixed := keyboard._restore(word, left)):
            return match_case(word, fixed), "partial" if partial else "letters"
        if settings.fix_typos and (fixed := keyboard._spell(word)):
            return match_case(word, fixed), "typo"
        if keyboard.known(word) or (keyboard.backoff and keyboard.backoff.knows(word)):
            return word, "keep_known"
        # The best guess for an unknown word, but only one letter away: a further guess would
        # often change the meaning of a word that was typed correctly.
        if settings.fix_typos and (fixed := keyboard._closest(word, left)):
            return match_case(word, fixed), "close"
        return word, "keep_unsure"

    def correct(self, text: str, settings: Settings) -> dict:
        """What happens to the word that ends `text` when the writer finishes it."""
        tokens, index = split_last_word(text)
        if index is None:
            return {"word": "", "result": "", "reason": "keep_off", "options": []}
        word = tokens[index].text
        result, reason = self.decide(tokens, index, settings)
        keyboard = self._configured(settings)
        options = keyboard.suggest(word, words_of(tokens[:index]), settings.count)
        return {"word": word, "result": result, "reason": reason, "options": options}

    def suggest(self, text: str, settings: Settings) -> dict:
        """The suggestion strip for the cursor at the end of `text`."""
        tokens, index = split_last_word(text)
        if index is None:
            left = words_of(tokens)
            found = self.predictor.next_words(left, settings.count) if settings.next_word else []
            return {"word": "", "result": "", "reason": "", "items": _items(found, "next")}

        word, left = tokens[index].text, words_of(tokens[:index])
        result, reason = self.decide(tokens, index, settings)
        items = []
        if settings.suggest_fixes:
            items += _items(self._configured(settings).suggest(word, left, settings.count), "fix")
        if settings.complete_word:
            seen = {item["word"].lower() for item in items} | {word.lower()}
            found = self.predictor.complete(left, word, settings.count)
            items += _items([w for w in found if w.lower() not in seen], "complete")
        return {"word": word, "result": result, "reason": reason, "items": _mix(items, settings)}


def _items(found: list[str], kind: str) -> list[dict[str, str]]:
    return [{"word": word, "kind": kind} for word in found]


def _mix(items: list[dict[str, str]], settings: Settings) -> list[dict[str, str]]:
    """At most `count` items, keeping room for at least one completion."""
    fixes = [i for i in items if i["kind"] == "fix"]
    completions = [i for i in items if i["kind"] == "complete"]
    room = settings.count - min(1, len(completions))
    fixes = fixes[:room]
    return fixes + completions[: settings.count - len(fixes)]
