from qazaq_nlp.ngram import START, NGramModel
from qazaq_nlp.share import CommonLanguage, Message, Thresholds

LOOSE = Thresholds(min_messages=2)
MESSAGES = [
    Message("a", "мен үйге бардым"),
    Message("b", "мен үйге келдім"),
    Message("a", "мен үйге бардым"),
    Message("a", "құпия сөз мен үйге"),
    Message("a", "құпия сөз"),
]


def test_keeps_only_what_several_chats_use() -> None:
    found = CommonLanguage.find(MESSAGES, thresholds=LOOSE)
    assert found.words == {"мен", "үйге"}  # "бардым" and "құпия" come from one chat only
    assert found.pairs == {"мен үйге"}
    assert found.triples == set()


def test_hidden_words_never_stay() -> None:
    found = CommonLanguage.find(MESSAGES, hidden={"үйге"}, thresholds=LOOSE)
    assert found.words == {"мен"}
    assert found.pairs == set()


def test_segments_break_at_removed_words() -> None:
    found = CommonLanguage.find(MESSAGES, thresholds=LOOSE)
    assert found.segments(["мен бардым үйге", "құпия"]) == ["мен", "үйге"]


def test_pruned_model_forgets_rare_sequences_but_keeps_probabilities() -> None:
    found = CommonLanguage.find(MESSAGES, thresholds=LOOSE)
    model = NGramModel({"мен": 0.5, "үйге": 0.5}, ["мен үйге", "үйге мен"])
    before = model.prob("үйге", ["мен"])
    model.prune(found.keeps)
    assert ("мен", "үйге") in model.bigrams
    assert ("үйге", "мен") not in model.bigrams
    assert (START, "мен") in model.bigrams
    assert model.prob("үйге", ["мен"]) == before
    assert model.followers(["үйге"]) == set()
    assert ("үйге", "мен") not in model.trigram_contexts  # a rare pair is not kept as a context
