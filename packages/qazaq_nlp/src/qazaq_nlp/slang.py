"""Telling abbreviations from synonyms in the slang list.

`крч → короче` is an abbreviation: autocorrect may suggest the full form.
`кринж → стыдно` is a translation: by our style rule the word is left as typed.
"""

from __future__ import annotations

from .alphabet import skeleton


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
