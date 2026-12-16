"""Autocorrect: restore Kazakh letters, fix clear typos, keep the user's style.

For a word typed without Kazakh letters we compare two stories:
- keep:   the word is right as typed (a Russian word, or a Kazakh word without special letters)
- change: the user meant a Kazakh form with special letters (`калай` meant `қалай`)

Each story is weighted by how Kazakh the previous words look (the word language prior),
so `он` stays `он` after Russian words and becomes `оң` after Kazakh ones.
We change only when the change story wins by a clear margin (`margin`, in log units).

Words typed with some Kazakh letters but not all (`адемі`) are completed when exactly
the typed Kazakh letters agree with a known form (`әдемі`).

A word nobody knows (not Kazakh, not Russian, not seen in chats) is checked for typos:
it is replaced when one known word is clearly closest, or (`fix_edits`) when the best
suggestion is at most that many plain edits away; otherwise we only suggest.

Slang abbreviations (`крч → короче`) are never replaced, only suggested.

Swear words (`profanity`) are never offered or put in: a typed one stays as typed.

With a language model, spelling suggestions are ordered by it (see `ngram.rank`). Replacing
stays stricter and looks only at the weighted distance.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from .alphabet import has_kazakh_letters, is_cyrillic_word, match_case
from .backoff import Backoff
from .data import SlangEntry
from .lexicon import Lexicon
from .ngram import NGramModel, rank
from .profanity import is_profane
from .restore import Restorer
from .slang import is_abbreviation
from .spell import SpellIndex, levenshtein

__all__ = ["Autocorrect", "is_abbreviation"]

_SENTENCE_END = (".", "!", "?", "…")


class Autocorrect:
    def __init__(
        self,
        lexicon: Lexicon,
        slang: Mapping[str, SlangEntry] | None = None,
        margin: float = 1.0,
        window: int = 3,
        use_context: bool = True,
        use_letters: bool = False,
        use_partial: bool = True,
        use_spell: bool = True,
        spell_max_distance: float = 0.6,
        spell_gap: float = 0.5,
        suggest_shortlist: int = 200,
        language_model: NGramModel | None = None,
        backoff: Backoff | None = None,
        fix_edits: int = 0,
    ) -> None:
        self.lexicon = lexicon
        self.restorer = Restorer(lexicon)
        self.slang = {
            k: v
            for k, v in (slang or {}).items()
            if not v.keep and is_abbreviation(k, v.full) and not is_profane(v.full)
        }
        self.slang_words = set(slang or {})
        self.margin = margin
        self.window = window
        self.use_context = use_context
        self.use_letters = use_letters
        self.use_partial = use_partial
        self.spell_max_distance = spell_max_distance
        self.spell_gap = spell_gap
        self.language_model = language_model
        self.backoff = backoff
        self.suggest_shortlist = suggest_shortlist
        self.fix_edits = fix_edits
        clean = {w: p for w, p in lexicon.vocabulary().items() if not is_profane(w)}
        self.spell = SpellIndex(clean) if use_spell else None

    # Word language ---------------------------------------------------------------------

    def kazakh_score(self, word: str) -> float | None:
        """How Kazakh a single word looks, 0..1, or None when there is no evidence."""
        w = word.lower()
        if not is_cyrillic_word(w):
            return None
        if has_kazakh_letters(w):
            return 1.0
        p_kk = max([self.lexicon.p_kk(w), *map(self.lexicon.p_kk, self.restorer.candidates(w))])
        p_ru = self.lexicon.p_ru(w)
        if p_kk == 0 and p_ru == 0:
            return None
        return p_kk / (p_kk + p_ru)

    def kazakh_prior(self, left: Sequence[str]) -> float:
        if not self.use_context:
            return 0.5
        scores = [s for w in left[-self.window :] if (s := self.kazakh_score(w)) is not None]
        return (1 + sum(scores)) / (2 + len(scores))

    # Decisions -------------------------------------------------------------------------

    def _protected(self, word: str, left: Sequence[str]) -> bool:
        if not is_cyrillic_word(word):
            return True
        if word.isupper() and len(word) > 1:
            return True
        if word[:1].isupper() and left and not left[-1].endswith(_SENTENCE_END):
            return True  # probably a name
        return word.lower() in self.slang_words

    def known(self, word: str) -> bool:
        w = word.lower()
        return bool(self.lexicon.p_kk(w) or self.lexicon.p_ru(w) or self.lexicon.chat.get(w))

    def ranked(self, word: str, left: Sequence[str]) -> list[tuple[str, float]]:
        """Restoration options for a word without Kazakh letters, log scores, best first.
        Includes keeping the word as typed."""
        w = word.lower()
        prior = self.kazakh_prior(left)
        p = self.lexicon
        keep = (1 - prior) * p.p_ru(w) + prior * p.p_kk(w)
        options = {w: keep}
        for cand in self.restorer.candidates(w):
            if cand != w:
                options[cand] = prior * p.p_kk(cand)
        floor = 1e-12
        return sorted(((c, math.log(s + floor)) for c, s in options.items()), key=lambda x: -x[1])

    def _backed_off(self, word: str, left: Sequence[str]) -> str | None:
        """What the big word list says about a word nobody knows, after words that do not
        look Russian."""
        if self.backoff is None or self.known(word) or self.kazakh_prior(left) < 0.5:
            return None
        return self.backoff.restore(word)

    def _restore(self, word: str, left: Sequence[str]) -> str | None:
        """Restored form, or None to keep the word."""
        fixed = self._restore_any(word, left)
        return None if fixed is None or is_profane(fixed) else fixed

    def _restore_any(self, word: str, left: Sequence[str]) -> str | None:
        w = word.lower()
        if has_kazakh_letters(w):
            if not self.use_partial or self.lexicon.p_kk(w):
                return None
            if cands := self.restorer.partial_candidates(w):
                return cands.most_common(1)[0][0]
            return self._backed_off(w, left)
        ranked = self.ranked(word, left)
        best, best_score = ranked[0]
        if best != w:
            return best if best_score - dict(ranked)[w] >= self.margin else None
        if len(ranked) == 1 and (guess := self._backed_off(w, left)):
            return guess
        if self.use_letters and len(ranked) == 1 and not self.known(w):
            guess = self.restorer.by_letters(w)
            return guess if guess != w else None
        return None

    def _spell(self, word: str) -> str | None:
        if self.spell is None or self.known(word) or len(word) < 3:
            return None
        if self.backoff is not None and self.backoff.knows(word):
            return None
        cands = self.spell.candidates(word, max_distance=self.spell_max_distance + self.spell_gap)
        if not cands or cands[0][1] > self.spell_max_distance:
            return None
        if len(cands) > 1 and cands[1][1] - cands[0][1] < self.spell_gap:
            return None  # two words are equally close: do not guess
        return cands[0][0]

    def _closest(self, word: str, left: Sequence[str]) -> str | None:
        """The best suggestion for a word nobody knows, when it is at most `fix_edits` plain
        edits away (research/autocorrect: one edit fixes most typos and rarely a right word)."""
        w = word.lower()
        if not self.fix_edits or len(w) < 3 or self.known(w):
            return None
        if self.backoff is not None and self.backoff.knows(w):
            return None
        best = self.suggest(w, left, 1)  # never a swear word
        if best and levenshtein(w, best[0], self.fix_edits) <= self.fix_edits:
            return best[0]
        return None

    def correct(self, word: str, left: Sequence[str]) -> str:
        if self._protected(word, left):
            return word
        fixed = self._restore(word, left) or self._spell(word) or self._closest(word, left)
        return match_case(word, fixed) if fixed else word

    def suggest(self, word: str, left: Sequence[str], k: int = 3) -> list[str]:
        w = word.lower()
        out: list[str] = []
        if w in self.slang:
            out.append(self.slang[w].full)
        if is_cyrillic_word(w):
            if has_kazakh_letters(w):
                out += [c for c, _ in self.restorer.partial_candidates(w).most_common()]
            else:
                out += [c for c, _ in self.ranked(word, left) if c != w]
            if guess := self._backed_off(w, left):
                out.append(guess)
            if self.spell is not None and not self.known(w) and w not in self.slang_words:
                nearby = self.spell.candidates(w, shortlist=self.suggest_shortlist)
                found = [c for c, _ in nearby]
                if self.language_model is not None:
                    found = rank(w, found, left, self.language_model)
                out += found
        unique: list[str] = []
        for s in out:
            if s != w and s not in unique and not is_profane(s):
                unique.append(s)
        return [match_case(word, s) for s in unique[:k]]
