"""İki sıralamayı birleştirme (RRF): ağ ve veritabanı gerektirmez."""

from destekbot.rag.fusion import rrf


def test_item_good_in_both_lists_beats_item_first_in_only_one():
    assert rrf([["a", "b", "c"], ["b", "c", "d"]]) == ["b", "c", "a", "d"]


def test_tie_keeps_the_order_of_the_first_list():
    assert rrf([["a"], ["b"]]) == ["a", "b"]


def test_empty_rankings_give_empty_result():
    assert rrf([[], []]) == []
