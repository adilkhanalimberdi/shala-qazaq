"""Swear words the keyboard never offers: Russian mat and Kazakh obscenities.

People may type them; the keyboard leaves such a word as typed. But it never suggests one, never
completes to one and never turns another word into one.

Plain substrings would block ordinary words (`хлеб` has `еб`, `корабля` has `бля`, `тихую` has
`хую`), so most roots match only at the start of a word or after a known prefix. Kazakh words
are matched both with Kazakh letters and as people type them without (`сігейін`, `сигейин`),
except where the plain spelling is an ordinary word (`кот` is "cat", so `көт` needs `ө`).

To block another word, add it to `_EXACT` or a pattern to `_PATTERNS`, then add it to the test.
"""

from __future__ import annotations

import re

# Whole words only.
_EXACT = frozenset(
    {
        # Russian
        "бл",
        "мудо",
        "хера",
        # Kazakh
        "ам",
        "амың",
        "амын",
        "амыңды",
        "амынды",
        "амыңа",
        "амына",
        "амыңнан",
        "амыннан",
        "амы",
        "көт",
        "көтің",
        "көтіңе",
        "көтіңді",
        "көтіңнен",
        "көті",
        "көтін",
        "көтіне",
        "көтінді",
        "көтке",
        "көттен",
        "көтті",
    }
)

# Russian prefixes before the root `еб` (`заебал`, `долбоеб`).
_EB_PREFIXES = "за|у|вы|про|на|съ|отъ|до|по|разъ|въ|объ|пере|недо|изъ|подъ|взъ|долбо|долба"

_PATTERNS = re.compile(
    "|".join(
        [
            # Russian. `ё` is read as `е` before matching.
            r"пизд",
            r"^пизь",
            r"пзд",
            r"пезд",
            r"залуп",
            r"шлюх",
            r"дроч",
            r"(?<!стра)ху[йеи]",  # `страхуй` is "insure"
            r"(?<!стра)хуя",
            r"^(?:на|по|ни|за|от|до)?хую",  # not inside a word: `тихую`, `плохую`
            rf"^(?:{_EB_PREFIXES})еб",
            r"^еб(?:а[лнтшк]|л|н|у|ет|ись|ыр|ок)",  # not `ебі`, Kazakh "knack"
            r"^еба+$",
            # Chat spellings with `й` or `и` for `е` (`зайбал`, `заибал`), only after a prefix and
            # before a swear ending: not `наиболее`, `шайба`, Kazakh `айбалта`, `ибалы`.
            rf"^(?:{_EB_PREFIXES})(?:й|и|йе|йо)б(?:а[лнтшк]|у|ну|л|ок|ись)",
            r"^йоб",
            r"^[её]пт(?:а|ь)?$",
            r"^гр[её]бан",
            r"^бля+(?:$|д|т)",  # not `корабля`
            r"^су(?:ка|ки|ку|кой|ке|кам|ками|ках)$",
            r"^сукин",
            r"^суч(?:к|ар|ий|ья|ье|ьи)",
            r"^муда[кч]",
            r"^мудил",
            r"^мудозв",
            r"^пид[оа]р",
            r"^пидр",
            r"^педик",
            r"^педрил",
            r"^педераст",
            r"^г[ао]ндон",
            r"^манд(?:а|ы|у|ой|е)$",
            r"^мандавош",
            r"^хер(?:$|ня|ни|ню|не|ов)",
            r"^(?:на|по|ни)хер",
            # Kazakh.
            r"^сі[кг]",
            r"^сик(?:$|[тпкеиы])",  # not `сикх`, `сиквел`
            r"^сиг[еиу]",  # not `сигнал`, `сигара`
            r"^[қк]от[аә][қкғг]",  # `қотақ`, `қотағым`
            r"^[қк]аншы[қк]",
        ]
    )
)


def is_profane(word: str) -> bool:
    """Whether `word` is a swear word the keyboard must never offer."""
    w = word.lower().replace("ё", "е")
    return w in _EXACT or _PATTERNS.search(w) is not None
