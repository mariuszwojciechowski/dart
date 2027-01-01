"""Testy akceptacyjne analizy trafień z tarczy i porównania zestawów (karta T21.1)."""
import pytest

from app.games.board import field_centre
from app.services.board_stats import BoardDart, compare_sets, group, heatmap
from app.services.stats import set_stats
from test_stats_match import A, m1


def bd(x, y, seg=25, ring="D", set_id=1):
    return BoardDart(x_mm=x, y_mm=y, target_seg=seg, target_ring=ring, set_id=set_id)


BASE = [bd(3, 4), bd(-3, 4), bd(0, -2)]


def test_1_group_offset_spread_centre():
    g = group(BASE)
    assert g["darts"] == 3
    assert g["offset"] == [0.0, 2.0] and g["offset_mm"] == 2.0
    assert g["spread_mm"] == 3.74 and g["centre"] == [0.0, 2.0]


def test_2_darts_without_coordinates_or_with_any_target_are_skipped():
    extra = [bd(None, None), bd(5, 5, 20, "ANY")]
    assert group(BASE + extra) == group(BASE)


def test_3_no_darts():
    g = group([])
    assert g["darts"] == 0
    assert g["offset"] is None and g["offset_mm"] is None
    assert g["spread_mm"] is None and g["centre"] is None


def test_4_heatmap_cells():
    h = heatmap(BASE)
    assert h["cells"] == {"0,0": 1, "-1,0": 1, "0,-1": 1}
    assert h["cell_mm"] == 10 and h["darts"] == 3


def test_5_dart_in_the_centre_of_target_has_no_offset():
    x, y = field_centre(20, "T")
    g = group([bd(x, y, 20, "T")])
    assert g["offset"] == [0.0, 0.0] and g["spread_mm"] == 0.0


def test_6_compare_sets_reuses_set_stats():
    matches, legs, darts = m1()
    result = compare_sets(A, [11, 12], matches, legs, darts, [])
    assert [r["set_id"] for r in result] == [11, 12]
    assert result[0]["stats"] == set_stats(A, 11, matches, legs, darts)
    assert result[1]["stats"] == set_stats(A, 12, matches, legs, darts)
    assert (result[0]["stats"]["darts"], result[0]["stats"]["avg3"]) == (5, 60.6)
    assert (result[1]["stats"]["darts"], result[1]["stats"]["avg3"]) == (8, 36.38)
    assert result[0]["board"]["darts"] == 0 and result[1]["board"]["darts"] == 0


def test_6b_compare_sets_groups_board_darts_per_set():
    matches, legs, darts = m1()
    board = [bd(3, 4, set_id=11), bd(-3, 4, set_id=11), bd(1, 1, set_id=12)]
    result = compare_sets(A, [11, 12], matches, legs, darts, board)
    assert result[0]["board"]["darts"] == 2 and result[1]["board"]["darts"] == 1


@pytest.mark.parametrize("set_ids", [[11], [11, 12, 21, 1]])
def test_7_wrong_number_of_sets(set_ids):
    matches, legs, darts = m1()
    with pytest.raises(ValueError):
        compare_sets(A, set_ids, matches, legs, darts, [])


def test_single_target_uses_the_single_field_centre():
    x, y = field_centre(20, "S")
    g = group([bd(x, y, 20, "S")])
    assert g["darts"] == 1 and g["offset"] == [0.0, 0.0]
