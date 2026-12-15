from qazaq_nlp.data import SlangEntry
from qazaq_nlp.export import load_keyboard, save_keyboard
from qazaq_nlp.keyboard import build_autocorrect, build_predictor

REFERENCE = ["қалай жағдай", "бүгін сабаққа бармаймын", "менің атым", "қалай барасың"] * 5
CHAT = ["калай жагдай", "сен қалайсың", "бүгін кино"] * 25
RU = {"как": 0.003, "привет": 0.0001}
SLANG = {"крч": SlangEntry("крч", "короче", "ru")}


def test_saved_keyboard_answers_like_the_original(tmp_path) -> None:
    autocorrect = build_autocorrect(REFERENCE, CHAT, RU, SLANG, {})
    predictor = build_predictor(REFERENCE, CHAT, RU)
    path = tmp_path / "keyboard.json.gz"
    save_keyboard(path, autocorrect, predictor)
    loaded, loaded_predictor = load_keyboard(path, RU, SLANG, {})
    for left, word in (([], "калай"), (["бүгін"], "сабакка"), ([], "крч"), ([], "менин")):
        assert loaded.correct(word, left) == autocorrect.correct(word, left)
        assert loaded.suggest(word, left) == autocorrect.suggest(word, left)
    for left, prefix in (([], ""), (["сен"], ""), ([], "ка"), (["бүгін"], "к")):
        assert loaded_predictor.complete(left, prefix) == predictor.complete(left, prefix)
