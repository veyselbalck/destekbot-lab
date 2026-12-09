from destekbot.ingest.chunker import split_text


def test_kisa_metin_tek_parca():
    assert split_text("kısa bir metin", max_chars=100) == ["kısa bir metin"]


def test_uzun_metin_satir_sinirindan_bolunur():
    lines = [f"- madde {i} " + "x" * 30 for i in range(20)]
    chunks = split_text("\n".join(lines), max_chars=200)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    # hiçbir madde ortadan kesilmez, hiçbir satır kaybolmaz
    assert "\n".join(chunks).splitlines() == lines
