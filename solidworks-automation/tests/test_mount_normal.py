"""已有安装接口垂直直孔的离线方向验收。无需打开 SolidWorks。"""
import pytest

from scripts.sw_design_intent import DesignIntent, IntentNotReady


def interface(normal, plane="front"):
    d = DesignIntent("支架")
    d.add_holes("base", "底面两孔", "derived", plane=plane, diameter_mm=3.4,
                centers_mm=[(0, 0), (0, 14)], mount_normal=normal)
    d.confirm()
    return d


@pytest.mark.parametrize("normal", [None, (0, 0, 0), (0, 1), (0, float("nan"), 1), (0, 1, 0)])
def test_unusable_or_conflicting_datum_blocks_before_cut(normal):
    d = interface(normal)
    with pytest.raises(IntentNotReady):
        d.assert_ready()
    with pytest.raises(IntentNotReady):
        d.expected_holes()


def test_planning_plane_must_match_independent_datum():
    d = interface((0, 0, 1), plane="top")
    assert "安装面法向" in d.render_checklist()
    with pytest.raises(IntentNotReady):
        d.assert_ready()


@pytest.mark.parametrize("axis, expected", [
    ((0, 1, 0), "fail"), (None, "fail"), ((0, 0, -2), "unverified"), ((0, 0, 1), "unverified"),
])
def test_perpendicular_hole_and_unoriented_axis(axis, expected):
    d = interface((0, 0, 1))
    d.assert_ready()
    obs = [{"diameter_mm": 3.4, "position_mm": [0, y, 0], "axis": axis} for y in (0, 14)]
    assert d.verify({"holes": obs})["overall"] == expected


def test_only_parallel_candidate_can_consume_match():
    d = DesignIntent("两方向孔交于一个基准点")
    for key, plane, normal in [("a", "front", (0, 0, 1)), ("b", "right", (1, 0, 0))]:
        d.add_holes(key, key, "derived", plane=plane, diameter_mm=3, centers_mm=[(0, 0)],
                    mount_normal=normal)
    d.confirm()
    d.assert_ready()
    obs = [{"diameter_mm": 3, "position_mm": [0, 0, 0], "axis": a}
           for a in ([1, 0, 0], [0, 0, 1])]
    result = d.verify({"holes": obs})
    assert result["overall"] == "unverified"
    assert result["hole_positions"]["checks"][0]["matched_axis"] == [0, 0, 1]
