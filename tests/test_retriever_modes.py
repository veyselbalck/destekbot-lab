"""Arama modları (vector / bm25 / hybrid). Veritabanı yerine hazır satır döndüren sahte bağlantı:
satırların sırası "vektör aramasının sıralaması" demektir. SQL'in kendisi test_retriever_db.py'de.
"""

import pytest

from destekbot.rag.retriever import search
from fakes import FakeLLM


class RowsConn:
    def __init__(self, contents):
        self.rows = [(f"d{i}", "Belge", "Bölüm", text, 0.5, "1", None) for i, text in enumerate(contents)]

    def execute(self, sql, params):
        rows = self.rows[: params["k"]] if "LIMIT" in sql else self.rows
        return type("Cursor", (), {"fetchall": lambda _: rows})()


# 30 parça; aranan kelime yalnızca vektör aramasının 26. sıraya koyduğu parçada
CONTENTS = ["genel metin"] * 25 + ["babalık izni beş gündür"] + ["genel metin"] * 4


def _ids(mode, question="babalık"):
    hits = search(RowsConn(CONTENTS), FakeLLM(), question, k=5, mode=mode)
    return [h.document_id for h in hits]


def test_vector_mode_is_default_and_keeps_database_order():
    assert _ids("vector") == ["d0", "d1", "d2", "d3", "d4"]
    hits = search(RowsConn(CONTENTS), FakeLLM(), "babalık", k=5)
    assert [h.document_id for h in hits] == _ids("vector")


def test_bm25_mode_returns_only_keyword_matches():
    assert _ids("bm25") == ["d25"]


def test_hybrid_lifts_a_keyword_match_that_vector_search_ranks_low():
    assert _ids("hybrid") == ["d0", "d25", "d1", "d2", "d3"]


def test_hybrid_without_keyword_match_equals_vector_order():
    assert _ids("hybrid", "olmayankelime") == _ids("vector")


def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError):
        _ids("sihirli")
