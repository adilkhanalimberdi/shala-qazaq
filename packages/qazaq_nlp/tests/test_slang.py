from __future__ import annotations

from qazaq_nlp.alphabet import is_cyrillic_word
from qazaq_nlp.data import SlangEntry
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.ngram import NGramModel
from qazaq_nlp.profanity import is_profane
from qazaq_nlp.slang import SlangSuggester
from qazaq_nlp.slang_lexicon import DEFAULT_SLANG_CUES

SLANG = {
    "крч": SlangEntry("крч", "короче", "ru"),
    "блмим": SlangEntry("блмим", "білмеймін", "kk"),
    "кринж": SlangEntry("кринж", "стыдно", "mixed"),
    "бзр": SlangEntry("бзр", "базар жоқ", "kk"),
    "ойбай": SlangEntry("ойбай", "ойбай", "kk"),
    "пздц": SlangEntry("пздц", "пиздец", "ru"),
}

CHATS = [
    "бүгін сабаққа блмим барам ба",
    "бүгін сабаққа блмим кім келеді",
    "сабаққа кешігіп блмим не істеймін",
    "мен айтайын крч үйге қайттым",
    "мен айтайын крч ертең кездесейік",
    "мынау видео өте ұят кринж болды",
    "әдейі ұят әңгіме айтты кринж екен",
    "бүгін сабаққа пздц кешіктім",
]


def _build(texts: list[str] = CHATS, hidden: set[str] | None = None) -> SlangSuggester:
    lexicon = Lexicon.build(texts, texts, {"короче": 0.01, "стыдно": 0.01})
    model = NGramModel(lexicon.vocabulary(), texts)
    return SlangSuggester(SLANG, model, texts, hidden=hidden or set(), cues=())


def test_reverse_lookup_matches_exact_skeleton_and_prefix() -> None:
    suggester = _build()
    assert suggester.for_word([], "короче") == ["крч"]
    assert suggester.for_word([], "Короче") == ["Крч"]
    assert suggester.for_word([], "короч") == ["крч"]
    assert suggester.for_word([], "білмеймін") == ["блмим"]
    assert suggester.for_word([], "билмеймин") == ["блмим"]
    assert suggester.for_word([], "былмей") == ["блмим"]
    assert suggester.for_word([], "стыдно") == ["кринж"]


def test_prefix_completion_ranks_by_context() -> None:
    suggester = _build()
    assert suggester.for_word(["мынау", "өте", "ұят"], "кр")[0] == "кринж"
    assert suggester.for_word(["мен", "айтайын"], "кр")[0] == "крч"


def test_next_slang_combines_ngrams_and_tfidf() -> None:
    suggester = _build()
    assert suggester.next_slang([]) == []
    assert suggester.next_slang(["бүгін", "сабаққа"])[0] == "блмим"
    assert suggester.next_slang(["видео", "ұят", "екен"])[0] == "кринж"
    # Never repeats the slang word that was just typed.
    assert "крч" not in suggester.next_slang(["мен", "айтайын", "крч"])


def test_filters_profanity_and_hidden_names() -> None:
    slang = {**SLANG, "ару": SlangEntry("ару", "аружан", "kk")}
    lexicon = Lexicon.build(CHATS, CHATS, {})
    model = NGramModel(lexicon.vocabulary(), CHATS)
    suggester = SlangSuggester(slang, model, CHATS, hidden={"ару"}, cues=())

    assert "пздц" not in suggester.vocab
    assert "ару" not in suggester.vocab
    assert suggester.for_word([], "пиздец") == []
    assert suggester.for_word([], "аружан") == []
    assert "пздц" not in suggester.next_slang(["бүгін", "сабаққа"], k=5)


def test_works_without_chat_texts_from_bigrams_and_definitions() -> None:
    lexicon = Lexicon.build(CHATS, CHATS, {"короче": 0.01, "стыдно": 0.01})
    model = NGramModel(lexicon.vocabulary(), CHATS)
    # Shared-model mode: no raw texts passed, only n-gram counts + slang definitions.
    shared = SlangSuggester(SLANG, model, cues=())
    assert shared.next_slang(["бүгін", "сабаққа"])[0] == "блмим"
    assert shared.for_word([], "стыдно") == ["кринж"]

    # Public-only mode: empty n-gram model, definitions alone still match.
    public = SlangSuggester(SLANG, NGramModel({}, ()), cues=())
    assert public.for_word([], "короче") == ["крч"]
    assert public.next_slang(["базар"]) == ["бзр"]


def test_default_slang_lexicon_is_clean_rich_and_stem_aware() -> None:
    words = [cue.word for cue in DEFAULT_SLANG_CUES]
    assert len(words) >= 80
    assert len(words) == len(set(words))
    for cue in DEFAULT_SLANG_CUES:
        assert is_cyrillic_word(cue.word) and not is_profane(cue.word)
        assert all(not is_profane(t) for t in cue.triggers)

    suggester = SlangSuggester({}, NGramModel({}, ()))
    assert "жынды" in suggester.for_word([], "крутой", k=3)
    assert "сорян" in suggester.for_word([], "кешір", k=3)
    assert "қума" in suggester.for_word([], "өтірік", k=3)
    assert "бро" in suggester.for_word([], "досым", k=3)
    # Kazakh agglutinative inflections match stems via TF-IDF (экзаменге -> ~экзам).
    exam_slang = set(suggester.next_slang(["ертең", "экзаменге", "дайындалам"], k=5))
    assert exam_slang & {"изи", "күйдім", "автомат", "тильт", "препод", "фейл", "гг", "қатырды"}


def test_matches_writer_script_without_kazakh_letters() -> None:
    suggester = SlangSuggester({}, NGramModel({}, ()))
    # No Kazakh letters typed -> slang suggestions also omit Kazakh letters.
    assert "кума" in suggester.for_word([], "отирик", k=3)
    assert "орт" in suggester.for_word([], "тамаша", k=3)
    assert "зын" in suggester.for_word([], "идеально", k=3)
    assert "кума" in suggester.for_word([], "кум", k=3)
    assert "кума" not in suggester.for_word([], "кума", k=3)
    plain_next = suggester.next_slang(["бугин", "экзаменге"], k=3)
    assert plain_next and all(not any(ch in "әғқңөұүһі" for ch in w) for w in plain_next)

    # Once any Kazakh letter is present -> slang keeps Kazakh letters.
    assert "қума" in suggester.for_word([], "өтірік", k=3)
    assert "зың" in suggester.for_word(["бүгін"], "идеально", k=3)
    assert "қума" in suggester.for_word([], "қум", k=3)
    kz_next = suggester.next_slang(["бүгін", "экзаменге"], k=3)
    assert any(any(ch in "әғқңөұүһі" for ch in w) for w in kz_next)

    # Plain-script input still hits n-grams learned on restored Kazakh text.
    ngram_suggester = _build()
    assert ngram_suggester.next_slang(["бугин", "сабакка"])[0] == "блмим"


def test_review_edge_cases_yo_synonyms_profanity_and_dedup() -> None:
    # 1. ё/е folding and partial Kazakh-letter reverse lookup.
    suggester = SlangSuggester({}, NGramModel({}, ()))
    assert "го" in suggester.for_word([], "пойдем", k=3)
    assert "рилли" in suggester.for_word([], "серьезно", k=3)
    assert "афк" in suggester.for_word([], "отошел", k=3)
    assert "блмим" in suggester.for_word([], "білмеймин", k=3)
    assert suggester.for_word([], "КОРОЧЕ", k=2)[0] == "КРЧ"
    assert suggester.for_word([], "python", k=2) == []
    assert suggester.for_word([], "", k=2) == []

    # 2. next_slang never echoes a slang word right after its own synonym/full form.
    assert "прив" not in suggester.next_slang(["привет"], k=5)
    assert "спс" not in suggester.next_slang(["спасибо"], k=5)
    assert "крч" not in suggester.next_slang(["короче"], k=5)
    assert "сорян" not in suggester.next_slang(["извини"], k=5)

    # 3. Multi-word profane full form is excluded.
    bad = {"хзх": SlangEntry("хзх", "хер знает", "ru")}
    clean = SlangSuggester(bad, NGramModel({}, ()), cues=())
    assert "хзх" not in clean.vocab

    # 4. Plain-script slang.csv entry merges with Kazakh-script cue without duplicates.
    dup = {"кума": SlangEntry("кума", "өтірік", "kk")}
    merged = SlangSuggester(dup, NGramModel({}, ()))
    assert "қума" in merged.vocab and "кума" not in merged.vocab
    res = merged.for_word(["бүгін"], "өтірік", k=5)
    assert res.count("қума") == 1 and "кума" not in res
