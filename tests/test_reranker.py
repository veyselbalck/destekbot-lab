"""Cross-encoder sarmalayıcısı: modele doğru çiftler gidiyor mu. Gerçek model yüklenmez."""

from destekbot.rag.reranker import CrossEncoderReranker


class RecordingModel:
    def __init__(self):
        self.pairs = None

    def predict(self, pairs):
        self.pairs = pairs
        return [len(text) for _, text in pairs]


def test_model_gets_question_text_pairs_and_scores_come_back_in_order():
    model = RecordingModel()
    scores = CrossEncoderReranker(model).score("soru", ["a", "abc", "ab"])
    assert model.pairs == [("soru", "a"), ("soru", "abc"), ("soru", "ab")]
    assert scores == [1.0, 3.0, 2.0]
    assert all(type(s) is float for s in scores)  # numpy sayısı dışarı sızmasın
