"""Telling abbreviations from synonyms in the slang list, plus context-aware slang suggestions.

`крч → короче` is an abbreviation: autocorrect may suggest the full form.
`кринж → стыдно` is a translation: by our style rule the word is left as typed.

`SlangSuggester` works in the opposite direction when the user asks for slang hints:
1. Reverse lookup: standard words (`короче`, `стыдно`, `білмеймін` / `билмеймин`) map back to slang.
2. Context ranking: combines n-gram continuation probabilities with TF-IDF cosine similarity over
   each slang word's contextual cues, bigram co-occurrences and optional chat windows.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence

from .alphabet import KAZAKH_ONLY, has_kazakh_letters, is_cyrillic_word, match_case, skeleton
from .data import SlangEntry
from .ngram import START, NGramModel
from .profanity import is_profane
from .slang_lexicon import DEFAULT_SLANG_CUES, SlangCue
from .tokenize import words as extract_words

CONTEXT_WINDOW = 3
MAX_CONTEXT_WORDS = 6
MIN_REVERSE_PREFIX = 3
MIN_STEM_LEN = 5
MIN_TFIDF_SCORE = 0.05

# High-frequency function words (Kazakh & Russian, in folded skeleton form) carry no topic signal.
_STOPWORDS = frozenset(
    {
        "не",
        "вот",
        "это",
        "бул",
        "осы",
        "анау",
        "мынау",
        "мен",
        "сен",
        "ол",
        "биз",
        "сиз",
        "да",
        "де",
        "та",
        "те",
        "ма",
        "ме",
        "ба",
        "бе",
        "па",
        "пе",
        "иа",
        "жок",
        "ты",
        "он",
        "она",
        "мы",
        "вы",
        "они",
        "но",
        "по",
        "за",
        "из",
        "от",
        "для",
        "как",
        "что",
        "где",
        "кто",
        "тут",
        "там",
        "уже",
        "еще",
        "просто",
        "тоже",
        "очень",
        "оте",
        "бир",
        "бари",
        "все",
        "бар",
        "болды",
        "екен",
        "жатыр",
        "тур",
        "былай",
        "солай",
        "болса",
        "олай",
        "емес",
        "дейди",
        "деп",
    }
)


def common_subsequence(a: str, b: str) -> int:
    prev = [0] * (len(b) + 1)
    for ch in a:
        cur = [0]
        for j, other in enumerate(b):
            cur.append(prev[j] + 1 if ch == other else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def is_abbreviation(short: str, full: str) -> bool:
    """`крч` is short for `короче`, `блмим` for `білмеймін`; `кринж` is not short for `стыдно`.

    Same first letter, almost all letters of the short form appear in order in the full form
    (one may differ), and the last letter appears near the end of the full form.
    """
    s, f = skeleton(short), skeleton(full).replace(" ", "")
    if not s or not f or s[0] != f[0] or len(s) >= len(f):
        return False
    common = common_subsequence(s, f)
    if common < len(s) - (1 if len(s) >= 4 else 0):
        return False
    return s[-1] in f[-3:] or common == len(s)


def _lower(word: str) -> str:
    return word.lower().replace("ё", "е")


def _fold(word: str, chat: bool = False) -> str:
    return skeleton(_lower(word), chat=chat)


def _has_profanity(text: str) -> bool:
    return is_profane(text) or any(is_profane(w) for w in extract_words(text))


def _matches_kazakh_letters(word: str, query: str) -> bool:
    """Any Kazakh-only letter the writer explicitly typed must match at the same position."""
    w, q = _lower(word), _lower(query)
    return len(w) >= len(q) and all(w[i] == ch for i, ch in enumerate(q) if ch in KAZAKH_ONLY)


def _starts(word: str, prefix: str) -> bool:
    q = _lower(prefix)
    if not (_fold(word).startswith(_fold(q)) or _fold(word, chat=True).startswith(_fold(q))):
        return False
    return _matches_kazakh_letters(word, q)


def _terms(word: str) -> list[tuple[str, float]]:
    skel = _fold(word)
    if len(skel) < 2 or skel in _STOPWORDS:
        return []
    if len(skel) < MIN_STEM_LEN:
        return [(skel, 1.0)]
    out: list[tuple[str, float]] = [("~" + skel[:MIN_STEM_LEN], 1.0)]
    if len(skel) > MIN_STEM_LEN:
        out.append((skel, 0.5))
    return out


class SlangSuggester:
    """Classical NLP (n-gram + TF-IDF + reverse lexicon) slang suggester.

    Profane entries and hidden names are excluded. Works with full chat texts, a saved shared
    n-gram model (`keyboard.json.gz`), or dictionary definitions + built-in cues alone (`--public`).
    """

    def __init__(
        self,
        slang: Mapping[str, SlangEntry],
        model: NGramModel,
        texts: Iterable[str] = (),
        hidden: Iterable[str] = (),
        cues: Iterable[SlangCue] = DEFAULT_SLANG_CUES,
    ) -> None:
        self.model = model
        hidden_set = {_lower(w) for w in hidden}
        hidden_skels = {_fold(w) for w in hidden_set}
        self.entries: dict[str, SlangEntry] = {}
        skel_to_key: dict[str, str] = {}

        for raw_key, entry in sorted(slang.items()):
            short = _lower(entry.short if entry.short else raw_key)
            full = _lower(entry.full)
            if (
                len(short) < 2
                or not is_cyrillic_word(short)
                or short in hidden_set
                or _fold(short) in hidden_skels
                or _has_profanity(short)
                or _has_profanity(full)
            ):
                continue
            skel = _fold(short)
            if skel in skel_to_key:
                existing = skel_to_key[skel]
                if has_kazakh_letters(short) and not has_kazakh_letters(existing):
                    del self.entries[existing]
                else:
                    continue
            self.entries[short] = SlangEntry(short, full, entry.lang)
            skel_to_key[skel] = short

        self._cues: dict[str, SlangCue] = {}
        for cue in cues:
            short = _lower(cue.word)
            if (
                len(short) < 2
                or not is_cyrillic_word(short)
                or short in hidden_set
                or _fold(short) in hidden_skels
                or _has_profanity(short)
            ):
                continue
            skel = _fold(short)
            if skel in skel_to_key:
                existing = skel_to_key[skel]
                if has_kazakh_letters(short) and not has_kazakh_letters(existing):
                    old_entry = self.entries.pop(existing)
                    self.entries[short] = SlangEntry(short, old_entry.full, old_entry.lang)
                    skel_to_key[skel] = short
                else:
                    short = existing
            else:
                first_trigger = _lower(cue.triggers[0]) if cue.triggers else short
                self.entries[short] = SlangEntry(short, first_trigger, cue.lang)
                skel_to_key[skel] = short
            self._cues[short] = cue

        self.vocab = set(self.entries)
        self._skel_to_slang: dict[str, str] = {
            skel: short
            for short in sorted(self.vocab)
            for skel in (_fold(short), _fold(short, chat=True))
        }
        self._reverse_exact: dict[str, list[str]] = defaultdict(list)
        self._reverse_entries: list[tuple[str, str]] = []
        self._trigger_to_slang: dict[str, set[str]] = defaultdict(set)
        self._build_reverse()

        self._idf: dict[str, float] = {}
        self._inverted: dict[str, list[tuple[str, float]]] = defaultdict(list)
        self._skel_to_word: dict[str, str] = {}
        self._build_skel_index()
        self._build_tfidf(texts)

    def _build_skel_index(self) -> None:
        best: dict[str, tuple[int, str]] = {}
        for word, count in self.model.bigram_contexts.items():
            if word == START:
                continue
            for skel in {_fold(word), _fold(word, chat=True)}:
                prev = best.get(skel)
                if prev is None or (count, word) > prev:
                    best[skel] = (count, word)
        self._skel_to_word = {skel: word for skel, (_, word) in best.items()}

    def _normalize_ngram_left(self, left: Sequence[str]) -> list[str]:
        out: list[str] = []
        for word in left[-2:]:
            low = word.lower()
            if low in self.model.bigram_contexts or has_kazakh_letters(low):
                out.append(low)
            elif mapped := self._skel_to_word.get(_fold(low)):
                out.append(mapped)
            else:
                out.append(low)
        return out

    def _add_reverse_pair(
        self, full_word: str, short: str, seen_exact: set[tuple[str, str]]
    ) -> None:
        full_word = _lower(full_word)
        if not full_word or _fold(full_word) == _fold(short) or _has_profanity(full_word):
            return
        self._trigger_to_slang[_fold(full_word)].add(short)
        keys = {full_word, _fold(full_word), _fold(full_word, chat=True)}
        added = False
        for key in keys:
            if (key, short) not in seen_exact:
                seen_exact.add((key, short))
                self._reverse_exact[key].append(short)
                added = True
        if added:
            self._reverse_entries.append((full_word, short))

    def _build_reverse(self) -> None:
        seen_exact: set[tuple[str, str]] = set()
        for short, entry in sorted(self.entries.items()):
            if not entry.keep:
                full_words = [_lower(w) for w in extract_words(entry.full)]
                if len(full_words) == 1:
                    self._add_reverse_pair(full_words[0], short, seen_exact)
            if cue := self._cues.get(short):
                for trigger in cue.triggers:
                    self._add_reverse_pair(trigger, short, seen_exact)

    def _canonical_slang(self, token: str) -> str | None:
        low = _lower(token)
        if low in self.vocab:
            return low
        return self._skel_to_slang.get(_fold(low))

    def _build_tfidf(self, texts: Iterable[str]) -> None:
        if not self.vocab:
            return
        docs: dict[str, dict[str, float]] = {short: defaultdict(float) for short in self.vocab}

        # 1. Contextual cues & multi-word definitions (single-word synonyms stay in reverse lookup).
        for short, entry in self.entries.items():
            full_words = [_lower(w) for w in extract_words(entry.full)]
            if len(full_words) >= 2:
                for low in full_words:
                    if low == short or len(low) < 2:
                        continue
                    for term, scale in _terms(low):
                        docs[short][term] += 2.0 * scale
            if cue := self._cues.get(short):
                for ctx in cue.context:
                    low = _lower(ctx)
                    if low == short or len(low) < 2:
                        continue
                    for term, scale in _terms(low):
                        docs[short][term] += 1.5 * scale

        # 2. Bigram co-occurrences from the n-gram model work in both full and --shared modes.
        for (prev, nxt), count in self.model.bigrams.items():
            weight = math.log1p(count)
            nxt_slang = self._canonical_slang(nxt)
            if nxt_slang and prev != START and len(prev) >= 2 and _fold(prev) != _fold(nxt_slang):
                for term, scale in _terms(prev):
                    docs[nxt_slang][term] += weight * scale
            prev_slang = self._canonical_slang(prev)
            if prev_slang and nxt != START and len(nxt) >= 2 and _fold(nxt) != _fold(prev_slang):
                for term, scale in _terms(nxt):
                    docs[prev_slang][term] += 0.5 * weight * scale

        # 3. Optional chat context windows (±CONTEXT_WINDOW tokens around each slang word).
        for text in texts:
            tokens = [_lower(w) for w in extract_words(text)]
            for i, token in enumerate(tokens):
                canonical = self._canonical_slang(token)
                if not canonical:
                    continue
                lo = max(0, i - CONTEXT_WINDOW)
                hi = min(len(tokens), i + CONTEXT_WINDOW + 1)
                for j in range(lo, hi):
                    if j == i:
                        continue
                    neighbor = tokens[j]
                    if len(neighbor) < 2 or _fold(neighbor) == _fold(canonical):
                        continue
                    for term, scale in _terms(neighbor):
                        docs[canonical][term] += scale

        df: Counter[str] = Counter()
        for weights in docs.values():
            for term in weights:
                df[term] += 1

        n_docs = len(docs)
        self._idf = {term: math.log((n_docs + 1) / (count + 1)) + 1.0 for term, count in df.items()}

        for short, weights in docs.items():
            if not weights:
                continue
            vec = {term: math.log1p(raw) * self._idf[term] for term, raw in weights.items()}
            norm = math.sqrt(sum(val * val for val in vec.values()))
            if norm <= 0.0:
                continue
            for term, val in vec.items():
                self._inverted[term].append((short, val / norm))

    def _tfidf_scores(self, left: Sequence[str]) -> dict[str, float]:
        recent = [_lower(w) for w in extract_words(" ".join(left))][-MAX_CONTEXT_WORDS:]
        if not recent or not self._idf:
            return {}
        query_counts: dict[str, float] = defaultdict(float)
        n = len(recent)
        for pos, word in enumerate(recent):
            if len(word) < 2:
                continue
            # Words closer to the cursor weigh more than earlier words in the sentence.
            recency = 0.5 + 0.5 * ((pos + 1) / n)
            for term, scale in _terms(word):
                if term in self._idf:
                    query_counts[term] += recency * scale
        if not query_counts:
            return {}
        query = {term: math.log1p(count) * self._idf[term] for term, count in query_counts.items()}
        q_norm = math.sqrt(sum(val * val for val in query.values()))
        if q_norm <= 0.0:
            return {}
        scores: dict[str, float] = defaultdict(float)
        for term, q_val in query.items():
            q_unit = q_val / q_norm
            for short, doc_unit in self._inverted.get(term, ()):
                scores[short] += q_unit * doc_unit
        return scores

    def _ngram_score_for_context(self, short: str, a: str, b: str) -> float:
        score = 0.0
        if (seen := self.model.bigram_contexts[b]) and (count := self.model.bigrams[b, short]):
            score += 0.35 * (count / seen)
        if (seen := self.model.trigram_contexts[a, b]) and (
            count := self.model.trigrams[a, b, short]
        ):
            score += 0.65 * (count / seen)
        return score

    def _format(self, short: str, plain_script: bool, case_source: str = "") -> str:
        rendered = skeleton(short) if plain_script else short
        return match_case(case_source, rendered) if case_source else rendered

    def _context_score(self, short: str, a: str, b: str, tfidf: Mapping[str, float]) -> float:
        ngram = self._ngram_score_for_context(short, a, b)
        sim = tfidf.get(short, 0.0)
        if ngram <= 0.0 and sim < MIN_TFIDF_SCORE:
            return 0.0
        prior = self.model.unigram.get(short, 0.0)
        return 2.0 * ngram + sim + 0.05 * math.log1p(prior * 1e4)

    def next_slang(
        self, left: Sequence[str], k: int = 2, *, plain_script: bool | None = None
    ) -> list[str]:
        """Context-fitting slang words to offer after `left` (empty when nothing fits).

        When `plain_script` is None, follows the writer's script: if `left` has no Kazakh-only
        letters, suggestions are also rendered without Kazakh letters.
        """
        if k <= 0 or not self.vocab:
            return []
        recent = [w.lower() for w in extract_words(" ".join(left))]
        if not recent:
            return []
        if plain_script is None:
            plain_script = not any(has_kazakh_letters(w) for w in recent)
        recent_tail = recent[-2:]
        avoid_skels = {_fold(w) for w in recent_tail}
        avoid_synonyms = {s for w in recent_tail for s in self._trigger_to_slang.get(_fold(w), ())}
        tfidf = self._tfidf_scores(recent)
        norm_left = self._normalize_ngram_left(recent)
        a, b = self.model.context(norm_left)
        followers = {
            c
            for raw in self.model.followers(norm_left)
            if (c := self._canonical_slang(raw)) is not None
        }
        candidates = {
            w
            for w in (followers | set(tfidf))
            if _fold(w) not in avoid_skels and w not in avoid_synonyms
        }
        scored: list[tuple[float, str]] = []
        for short in candidates:
            score = self._context_score(short, a, b, tfidf)
            if score > 0.0:
                scored.append((score, short))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        out: list[str] = []
        seen_skels: set[str] = set()
        for _, short in scored:
            skel = _fold(short)
            if skel in seen_skels:
                continue
            seen_skels.add(skel)
            out.append(self._format(short, plain_script))
            if len(out) >= k:
                break
        return out

    def for_word(
        self, left: Sequence[str], typed: str, k: int = 2, *, plain_script: bool | None = None
    ) -> list[str]:
        """Slang alternatives for the word being typed: reverse lookup first, then prefix.

        When `plain_script` is None, follows the writer's script: if neither `left` nor `typed`
        uses Kazakh-only letters, suggestions are also rendered without Kazakh letters.
        """
        if k <= 0 or not typed or not self.vocab:
            return []
        lowered = _lower(typed)
        if not is_cyrillic_word(lowered):
            return []
        if plain_script is None:
            plain_script = not has_kazakh_letters(lowered) and not any(
                has_kazakh_letters(w) for w in left
            )
        tfidf = self._tfidf_scores(left)
        a, b = self.model.context(self._normalize_ngram_left(left))

        def rank_key(short: str) -> tuple[float, float, str]:
            return (
                self._context_score(short, a, b, tfidf),
                self.model.unigram.get(short, 0.0),
                short,
            )

        out: list[str] = []
        seen_skels: set[str] = {_fold(lowered)}

        def add_ranked(pool: Iterable[str]) -> None:
            fresh = [w for w in set(pool) if _fold(w) not in seen_skels]
            for short in sorted(fresh, key=rank_key, reverse=True):
                if len(out) >= k:
                    return
                seen_skels.add(_fold(short))
                out.append(self._format(short, plain_script, typed))

        # 1. Exact reverse match: короче → крч, стыдно → кринж, билмеймин / білмеймин → блмим.
        exact_keys = (lowered, _fold(lowered), _fold(lowered, chat=True))
        exact_hits = [s for key in exact_keys for s in self._reverse_exact.get(key, ())]
        if has_kazakh_letters(lowered):
            matching = [
                short
                for full_word, short in self._reverse_entries
                if len(full_word) == len(lowered)
                and _fold(full_word) == _fold(lowered)
                and _matches_kazakh_letters(full_word, lowered)
            ]
            exact_hits = matching or exact_hits
        add_ranked(exact_hits)

        # 2. Reverse prefix match when typing a longer standard word (короч → крч, былмей → блмим).
        if len(out) < k and len(lowered) >= MIN_REVERSE_PREFIX:
            rev_prefix = [
                short for full_word, short in self._reverse_entries if _starts(full_word, lowered)
            ]
            add_ranked(rev_prefix)

        # 3. Direct slang prefix completion (блм → блмим, кри → кринж, кум → кума).
        if len(out) < k:
            prefix_hits = [short for short in self.vocab if _starts(short, lowered)]
            add_ranked(prefix_hits)

        return out
