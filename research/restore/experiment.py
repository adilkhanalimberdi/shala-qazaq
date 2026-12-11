"""Baseline experiment: restore Kazakh letters in text typed without them.

Simulates a Russian keyboard: ә→а ғ→г қ→к ң→н ө→о ұ→у ү→у һ→х і→и,
then restores with simple count-based methods (no neural networks):

  M0  identity (do nothing)
  M1  word table: most frequent spelling for each stripped "skeleton"
  M2  M1 + per-letter character context model for unseen words
  M3  M2 + previous-word bigram to choose between known spellings

Extra checks:
  chat   і typed as ы instead of и (common in chat: "негызы")
  ru     Russian sentences (UD Russian-GSD test): how many words get wrongly changed
  guard  M2 + leave words alone that are frequent in a Russian word list (UD Russian-GSD train)
  lid    M2 + sentence-level language check: if most decidable words look Russian
         (wordfreq top-50k Russian, rare in Kazakh Wikipedia), leave the sentence alone

Usage:
  python -I experiment.py kkwiki.parquet UD_Kazakh-KTB/kk_ktb-ud-test.conllu \
      UD_Russian-GSD out.json
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
from collections import Counter, defaultdict

STRIP = str.maketrans("әғқңөұүһі", "агкноуухи")
CHAT = str.maketrans("әғқңөұүһі", "агкноуухы")
SPECIAL = set("әғқңөұүһі")
AMBIG = set("агкноухиы")  # stripped letters that may hide a Kazakh letter
WORD_RE = re.compile(r"[а-яёәғқңөұүһі]+(?:-[а-яёәғқңөұүһі]+)*")
# Documents in the UD test set that come from (or overlap) Wikipedia: excluded,
# because the word counts are learned from Wikipedia.
WIKI_DOCS = ("Иран", "wikipedia", "Шымкент", "Футболдан", "Радиан", "Eurovision")


def strip(w: str) -> str:
    return w.translate(STRIP)


def tokens(text: str) -> list[str]:
    return WORD_RE.findall(text.lower())


def wiki_counts(path: str, limit_articles: int | None = None):
    import pyarrow.parquet as pq

    uni: Counter[str] = Counter()
    bi: Counter[tuple[str, str]] = Counter()
    pf = pq.ParquetFile(path)
    n = 0
    for batch in pf.iter_batches(columns=["text"], batch_size=2000):
        for text in batch.column(0).to_pylist():
            for line in text.split("\n"):
                toks = tokens(line)
                uni.update(toks)
                bi.update(zip(toks, toks[1:], strict=False))
            n += 1
            if limit_articles and n >= limit_articles:
                return uni, bi, n
    return uni, bi, n


def ud_sentences(path: str) -> list[str]:
    sents, keep = [], True
    for line in open(path, encoding="utf-8"):
        if line.startswith("# sent_id"):
            keep = not any(d in line for d in WIKI_DOCS)
        elif line.startswith("# text = ") and keep:
            sents.append(line[len("# text = ") :].strip())
    return sents


class Restorer:
    def __init__(
        self,
        uni: Counter[str],
        bi: Counter[tuple[str, str]],
        min_count: int = 3,
        chat: bool = False,
    ):
        self.table: dict[str, Counter[str]] = defaultdict(Counter)
        for w, c in uni.items():
            if c >= min_count:
                self.table[strip(w)][w] += c
                if chat and "і" in w:  # chat typing: і as ы
                    self.table[w.translate(CHAT)][w] += c
        self.uni = uni
        self.bi = bi
        self.total = sum(uni.values())
        # per-letter context counts: (left, right, stripped letter) -> Counter(original)
        self.ctx: dict[tuple[str, str, str], Counter[str]] = defaultdict(Counter)
        for w, c in uni.items():
            if c < min_count:
                continue
            weight = 1 + math.log(c)
            o = "^" + w + "$"
            variants = {"^" + strip(w) + "$"}
            if chat:
                variants.add("^" + w.translate(CHAT) + "$")
            for s in variants:
                self._count_ctx(s, o, weight)

    def _count_ctx(self, s: str, o: str, weight: float) -> None:
        for i in range(1, len(s) - 1):
            if s[i] not in AMBIG:
                continue
            for k in range(0, 5):
                left = s[max(0, i - k) : i]
                right = s[i + 1 : i + 1 + k]
                self.ctx[(left, right, s[i])][o[i]] += weight

    def by_letters(self, skel: str) -> str:
        s = "^" + skel + "$"
        out = []
        for i in range(1, len(s) - 1):
            ch = s[i]
            if ch not in AMBIG:
                out.append(ch)
                continue
            choice = ch
            for k in range(4, -1, -1):
                c = self.ctx.get((s[max(0, i - k) : i], s[i + 1 : i + 1 + k], ch))
                if c and sum(c.values()) >= 3:
                    choice = c.most_common(1)[0][0]
                    break
            out.append(choice)
        return "".join(out)

    ru_vocab: set[str] = set()

    def word(self, w: str, use_chars: bool, guard: bool = False) -> str:
        if SPECIAL & set(w):  # already typed with Kazakh letters
            return w
        if guard and w in self.ru_vocab and self.uni.get(w, 0) < 50:
            return w  # looks Russian and is rare as a Kazakh-wiki word
        cands = self.table.get(w)
        if cands:
            return cands.most_common(1)[0][0]
        return self.by_letters(w) if use_chars else w

    ru_top: set[str] = set()

    def sentence(self, toks: list[str], mode: str) -> list[str]:
        if mode == "lid":
            words = [t for t in toks if len(t) > 1]
            ru = sum(1 for t in words if t in self.ru_top and not SPECIAL & set(t))
            kz = sum(
                1 for t in words if SPECIAL & set(t) or (t in self.table and t not in self.ru_top)
            )
            if words and ru > kz:
                return list(toks)
            mode = "M2"
        out: list[str] = []
        for t in toks:
            if mode == "M0":
                out.append(t)
            elif mode == "M1":
                out.append(self.word(t, use_chars=False))
            elif mode == "M2":
                out.append(self.word(t, use_chars=True))
            elif mode == "guard":
                out.append(self.word(t, use_chars=True, guard=True))
            else:  # M3
                cands = self.table.get(t)
                if not cands or len(cands) == 1 or not out:
                    out.append(self.word(t, use_chars=True))
                    continue
                prev = out[-1]
                prev_c = self.uni.get(prev, 0)

                def score(c: str, prev: str = prev, prev_c: int = prev_c) -> float:
                    p_uni = (self.uni[c] + 0.1) / self.total
                    if prev_c:
                        p_bi = self.bi.get((prev, c), 0) / prev_c
                        return 0.7 * p_bi + 0.3 * p_uni
                    return p_uni

                out.append(max(cands, key=score))
        return out


def evaluate(r: Restorer, sents: list[str], mode: str, noise=strip) -> dict[str, float]:
    decide = right = special = special_ok = plain = plain_ok = 0
    errors: Counter[tuple[str, str]] = Counter()
    for s in sents:
        gold = tokens(s)
        pred = r.sentence([noise(t) for t in gold], mode)
        for g, p in zip(gold, pred, strict=True):
            if not (AMBIG | SPECIAL) & set(g):
                continue  # nothing to decide in this word
            decide += 1
            right += p == g
            if SPECIAL & set(g):
                special += 1
                special_ok += p == g
            else:
                plain += 1
                plain_ok += p == g
            if p != g:
                errors[(g, p)] += 1
    return {
        "words_to_decide": decide,
        "word_accuracy": round(100 * right / decide, 2),
        "kazakh_letters_restored": round(100 * special_ok / special, 2),
        "plain_words_left_alone": round(100 * plain_ok / plain, 2),
        "top_errors": [f"{g} -> {p} ({n})" for (g, p), n in errors.most_common(15)],
    }


def ud_tokens(path: str) -> list[str]:
    out: list[str] = []
    for line in open(path, encoding="utf-8"):
        if line.startswith("# text = "):
            out.extend(tokens(line[len("# text = ") :]))
    return out


def changed_share(r: Restorer, words: list[str], mode: str) -> tuple[float, list[str]]:
    changes = Counter()
    n = 0
    for t in words:
        p = r.sentence([t], mode)[0]
        if p != t:
            n += 1
            changes[f"{t} -> {p}"] += 1
    return round(100 * n / len(words), 2), [x for x, _ in changes.most_common(12)]


def main() -> None:
    wiki, ud, ud_ru, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    t0 = time.time()
    uni, bi, n_articles = wiki_counts(wiki)
    t1 = time.time()
    r = Restorer(uni, bi)
    sents = ud_sentences(ud)
    result = {
        "wiki_articles": n_articles,
        "wiki_tokens": sum(uni.values()),
        "word_types_min3": sum(1 for c in uni.values() if c >= 3),
        "ambiguous_skeletons": sum(1 for c in r.table.values() if len(c) > 1),
        "test_sentences": len(sents),
        "count_seconds": round(t1 - t0),
    }
    ru_train = Counter(ud_tokens(f"{ud_ru}/ru_gsd-ud-train.conllu"))
    r.ru_vocab = {w for w, c in ru_train.items() if c >= 2}
    from wordfreq import top_n_list

    r.ru_top = set(top_n_list("ru", 50000))
    for mode in ("M0", "M1", "M2", "M3", "guard", "lid"):
        result[mode] = evaluate(r, sents, mode)
    chat_noise = lambda w: w.translate(CHAT)  # noqa: E731
    result["chat_M2_plain_model"] = evaluate(r, sents, "M2", noise=chat_noise)
    rc = Restorer(uni, bi, chat=True)
    result["chat_M2_chat_model"] = evaluate(rc, sents, "M2", noise=chat_noise)
    ru_test = ud_tokens(f"{ud_ru}/ru_gsd-ud-test.conllu")
    result["russian_test_tokens"] = len(ru_test)
    for mode in ("M2", "guard"):
        share, examples = changed_share(r, ru_test, mode)
        result[f"russian_words_changed_{mode}"] = {"percent": share, "examples": examples}
    # lid works per sentence, so measure it on whole Russian sentences
    ch = tot = 0
    for line in open(f"{ud_ru}/ru_gsd-ud-test.conllu", encoding="utf-8"):
        if line.startswith("# text = "):
            toks = tokens(line[len("# text = ") :])
            pred = r.sentence(toks, "lid")
            ch += sum(a != b for a, b in zip(toks, pred, strict=True))
            tot += len(toks)
    result["russian_words_changed_lid"] = {"percent": round(100 * ch / tot, 2)}
    for mode in ():
        result[f"russian_words_changed_{mode}"] = {"percent": share, "examples": examples}
    json.dump(result, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in result.items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
