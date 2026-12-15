from qazaq_nlp.evaluate import perplexity
from qazaq_nlp.ngram import NGramModel
from qazaq_nlp.predict import Predictor, names, typed_frequencies

UNIGRAM = {"үйге": 0.3, "келдім": 0.2, "бардым": 0.1, "қалай": 0.25, "кино": 0.15}
TEXTS = ["үйге келдім", "мектепке бардым"]


def predictor() -> Predictor:
    return Predictor(NGramModel(UNIGRAM, TEXTS))


def test_next_word_follows_context() -> None:
    assert predictor().next_words(["үйге"], 1) == ["келдім"]
    assert predictor().next_words(["мектепке"], 1) == ["бардым"]


def test_completion_without_kazakh_letters() -> None:
    assert predictor().complete([], "ка", 3) == ["қалай"]
    assert predictor().complete([], "Ка", 1) == ["Қалай"]
    assert predictor().complete([], "к", 2) == ["қалай", "келдім"]


def test_typed_kazakh_letter_must_match() -> None:
    assert predictor().complete([], "қ", 3) == ["қалай"]
    assert predictor().complete([], "ү", 3) == ["үйге"]


def test_context_word_beats_more_frequent_one() -> None:
    assert predictor().complete(["мектепке"], "б", 1) == ["бардым"]
    assert predictor().complete([], "щ", 3) == []


def test_typed_frequencies_follow_chats_not_the_general_list() -> None:
    table = typed_frequencies(["кино кино келдім"], UNIGRAM)
    assert table["кино"] > table["келдім"] > table["үйге"] > table["бардым"] > 0


def test_perplexity_of_a_uniform_model_is_the_vocabulary_size() -> None:
    assert round(perplexity(lambda word, left: 0.25, [["а", "б"], ["в"]]), 6) == 4.0


def test_names_are_words_written_with_a_capital_inside_a_sentence() -> None:
    texts = ["вчера видел Айдоса", "сен Айдоспен бардың ба", "Кино керемет", "мен кино көрдім"]
    assert names(texts) == {"айдоса", "айдоспен"}


def test_hidden_words_are_never_offered() -> None:
    hidden = Predictor(NGramModel(UNIGRAM, TEXTS), hidden={"келдім"})
    assert "келдім" not in hidden.next_words(["үйге"], 3)
    assert hidden.complete([], "ке", 3) == []
