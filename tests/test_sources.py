"""Belge seti sağlam mı: meta veri tam, kimlikler tekil, AI-7 için kısıtlı belge var."""

from pathlib import Path

from destekbot.sources import load_sources

SRC = Path(__file__).resolve().parent.parent / "data" / "sources"


def test_belge_seti_tam_ve_uc_bicim_kullaniliyor():
    docs = load_sources(SRC)
    assert len(docs) == 24
    assert {d.format for d in docs} == {"md", "docx", "pdf"}


def test_kimlikler_tekil():
    ids = [d.id for d in load_sources(SRC)]
    assert len(ids) == len(set(ids))


def test_kisitli_belge_var():
    # AI-7: "sadece İK görür" testi için en az bir kısıtlı belge şart
    restricted = [d for d in load_sources(SRC) if d.access != ["herkes"]]
    assert any(d.access == ["ik"] for d in restricted)


def test_govde_bos_degil():
    for d in load_sources(SRC):
        assert len(d.body) > 300, d.stem
