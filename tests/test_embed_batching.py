"""AI-17: büyük embedding listesi sağlayıcı limitine uygun parçalara bölünür, sıra korunur."""

from fakes import FakeLLM


def test_toplu_istekler_parcalara_bolunur():
    llm = FakeLLM(dim=8, batch_size=50)
    texts = [f"metin {i}" for i in range(120)]
    vectors = llm.embed(texts)
    assert llm.batch_sizes == [50, 50, 20]
    assert len(vectors) == 120


def test_sira_korunur():
    llm = FakeLLM(dim=8, batch_size=3)
    texts = [f"metin {i}" for i in range(7)]
    assert llm.embed(texts) == [llm.embed([t])[0] for t in texts]


def test_bos_liste_istek_atmaz():
    llm = FakeLLM(dim=8)
    assert llm.embed([]) == []
    assert llm.batch_sizes == []
