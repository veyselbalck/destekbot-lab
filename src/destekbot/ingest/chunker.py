"""Parçalayıcı: bölüm metnini arama için uygun büyüklükte parçalara (chunk) böler.

Bölümler zaten anlamlı birimlerdir (ör. "4. İznin devri"). Çoğu parça tek bölümdür.
Çok uzun bölüm satır sınırlarından bölünür, bir madde ortadan kesilmez.
"""

MAX_CHARS = 1000


def split_text(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    current = ""
    for line in text.splitlines():
        if current and len(current) + len(line) + 1 > max_chars:
            chunks.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    return chunks
