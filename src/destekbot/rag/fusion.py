"""RRF (Reciprocal Rank Fusion): farklı arama sonuçlarını sıra numaralarına bakarak birleştirir.

Her öğe, bulunduğu her listeden 1 / (K + sırası) puan alır. Puanların kendisine (kosinüs
benzerliği, BM25) bakılmaz: ölçekleri farklı olduğu için toplanamazlar, sıra numaraları toplanır.
"""

from collections.abc import Hashable, Sequence
from typing import TypeVar

K = 60  # yaygın varsayılan; büyüdükçe listenin başı ile devamı arasındaki fark azalır
T = TypeVar("T", bound=Hashable)


def rrf(rankings: Sequence[Sequence[T]]) -> list[T]:
    """Eşit puanda ilk listede önce görülen öne geçer (sorted kararlıdır)."""
    scores: dict[T, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (K + position)
    return sorted(scores, key=scores.__getitem__, reverse=True)
