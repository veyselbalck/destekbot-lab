"""BM25 kelime araması: sorudaki kelimeleri geçiren parçaları puanlar.

Puan üç şeye bakar: kelime parçada kaç kez geçiyor (artış giderek azalır), kelime ne kadar
nadir (az belgede geçen daha değerli) ve parça ne kadar uzun (uzun parça avantaj sağlamasın).

Her sorguda verilen metinlerin tamamını baştan sayar. 63 parça için yeterli; büyük bir bilgi
tabanında bunun yerine hazır bir arama indeksi gerekir.
"""

import math
import re
from collections import Counter
from collections.abc import Sequence

K1 = 1.5  # aynı kelimenin tekrarı puanı ne kadar artırsın
B = 0.75  # parça uzunluğu ne kadar cezalandırılsın (0: hiç, 1: tam)
STEM_LENGTH = 5  # Türkçe ekleri atmanın basit yolu: kelimenin ilk 5 harfi

# Sayılar ("75.000") bütün, harfli kelimeler ayrı yakalanır.
_TOKEN = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+")


def tokenize(text: str) -> list[str]:
    # I, ı, İ, i tek harf sayılır: "IBAN" ile "iban", "IŞIK" ile "ışık" eşleşsin.
    low = text.replace("İ", "i").lower().replace("ı", "i")
    return [t if t[0].isdigit() else t[:STEM_LENGTH] for t in _TOKEN.findall(low)]


def rank(query: str, documents: Sequence[str]) -> list[tuple[int, float]]:
    """(belge sırası, puan) listesi, en yüksek puan önde. Hiç ortak kelimesi olmayan dönmez."""
    counts = [Counter(tokenize(d)) for d in documents]
    if not counts:
        return []
    lengths = [sum(c.values()) for c in counts]
    avg_length = sum(lengths) / len(lengths) or 1

    scores = [0.0] * len(counts)
    for term in dict.fromkeys(tokenize(query)):  # tekrarsız, sıra korunur
        containing = sum(1 for c in counts if term in c)
        if not containing:
            continue
        # nadirlik (IDF); bu biçim hiçbir zaman eksiye düşmez
        idf = math.log(1 + (len(counts) - containing + 0.5) / (containing + 0.5))
        for i, c in enumerate(counts):
            tf = c[term]
            if tf:
                norm = 1 - B + B * lengths[i] / avg_length
                scores[i] += idf * tf * (K1 + 1) / (tf + K1 * norm)

    ranked = [(i, s) for i, s in enumerate(scores) if s > 0]
    return sorted(ranked, key=lambda x: x[1], reverse=True)
