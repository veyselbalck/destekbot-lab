"""Yeniden sıralama (reranking): aramanın bulduğu adayları ikinci bir modelle yeniden dizer.

Embedding soruyu ve parçayı AYRI AYRI vektöre çevirir. Cross-encoder ikisini BİRLİKTE okuyup
uygunluk puanı verir: daha isabetli ama yavaş, o yüzden yalnızca az sayıda adaya uygulanır.
Model yerelde çalışır, parçalar dışarı gönderilmez.
"""

from collections.abc import Sequence
from typing import Protocol

DEFAULT_MODEL = "BAAI/bge-reranker-v2-m3"


class Reranker(Protocol):
    def score(self, question: str, texts: Sequence[str]) -> list[float]:
        """Her metin için bir puan döndürür; büyük puan = soruya daha uygun."""


class CrossEncoderReranker:
    def __init__(self, model):
        self._model = model

    @classmethod
    def load(cls, name: str = DEFAULT_MODEL, cache_dir: str | None = None) -> "CrossEncoderReranker":
        # torch ağır ve isteğe bağlı bağımlılık (pip install -e .[rerank]): yalnızca kullanılınca
        from sentence_transformers import CrossEncoder

        return cls(CrossEncoder(name, cache_folder=cache_dir, max_length=512))

    def score(self, question: str, texts: Sequence[str]) -> list[float]:
        return [float(s) for s in self._model.predict([(question, t) for t in texts])]
