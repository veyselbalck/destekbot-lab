"""BM25 kelime araması: ağ ve veritabanı gerektirmez."""

from destekbot.rag.bm25 import rank, tokenize


def _order(query, documents):
    return [i for i, _ in rank(query, documents)]


def test_turkish_i_variants_are_the_same_letter():
    # I/ı/İ/i ayrımı eşleşmeyi bozmasın: "IBAN" yazan da "iban" yazan da bulsun
    assert tokenize("IBAN İzin ışık") == ["iban", "izin", "işik"]
    assert tokenize("iban izin IŞIK") == ["iban", "izin", "işik"]


def test_suffixes_are_cut_so_word_forms_match():
    assert tokenize("tedarikçi Tedarikçisiyle") == ["tedar", "tedar"]


def test_numbers_are_kept_whole():
    # sayılar kısaltılsaydı 100000 ile 10000 aynı görünürdü
    assert tokenize("100000 TL ve 75.000") == ["100000", "tl", "ve", "75.000"]


def test_only_documents_sharing_a_word_are_returned():
    docs = ["yıllık izin süreleri", "vpn şifre sıfırlama", "laptop yenileme"]
    assert _order("şifre nasıl sıfırlanır", docs) == [1]


def test_rare_word_outweighs_common_word():
    # "talep" her belgede geçiyor, "gümrük" yalnızca birinde
    docs = ["talep talep formu", "gümrük talep", "talep süreci", "talep onayı"]
    assert _order("gümrük talep", docs)[0] == 1


def test_shorter_document_wins_when_match_count_is_equal():
    docs = ["iade süresi ve bunun dışında pek çok başka konu anlatılıyor", "iade süresi"]
    assert _order("iade", docs) == [1, 0]


def test_no_documents_or_no_query_words_gives_empty_result():
    assert rank("izin", []) == []
    assert rank("?!", ["yıllık izin"]) == []
