"""@brief 基准面映射与设计意图清单回归测试（无需 SolidWorks）。"""
import math
import random

import pytest

from scripts.sw_design_intent import DesignIntent, IntentNotReady
from scripts.sw_plane_map import model_to_sketch, plane_axes, plane_key, sketch_to_model


@pytest.mark.parametrize("name,key", [("Front Plane", "front"), ("上视基准面", "top"), ("Right Plane", "right"),
                                      ("右视", "right")])
def test_plane_key_aliases(name, key):
    assert plane_key(name) == key


def test_unknown_plane_rejected():
    with pytest.raises(ValueError):
        plane_key("Plane1")


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


@pytest.mark.parametrize("plane", ["front", "top", "right"])
def test_right_handed_frame(plane):
    x, y, n = plane_axes(plane)
    assert _cross(x, y) == n


@pytest.mark.parametrize("plane", ["front", "top", "right"])
def test_round_trip(plane):
    rnd = random.Random(1)
    for _ in range(50):
        x, y, off = (rnd.uniform(-100, 100) for _ in range(3))
        back = model_to_sketch(plane, sketch_to_model(plane, x, y, off))
        assert all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(back, (x, y, off)))


def test_matches_2060_bracket_brep_readback():
    # 复盘中 SolidWorks B-Rep 实测：草图坐标 -> 模型孔轴线中心
    assert sketch_to_model("Top Plane", 25, 16) == (25, 0, -16)
    assert sketch_to_model("Top Plane", 25, 36) == (25, 0, -36)
    assert sketch_to_model("Right Plane", 6, 28, offset=50) == (50, 28, -6)
    assert sketch_to_model("Right Plane", 46, 28, offset=50) == (50, 28, -46)


def _bracket_intent(base_holes=3):
    it = DesignIntent("2060角码", "商品图，比例不可信，只信标注")
    it.add_holes("wall", "立板 3 孔 Ø6.5，间距20，距顶边10", "annotated", plane="Right Plane",
                 diameter_mm=6.5, centers_mm=[(6, 28), (26, 28), (46, 28)], offset_mm=50)
    it.add_holes("base", "底板孔 Ø6.5", "estimated", plane="Top Plane",
                 diameter_mm=6.5, centers_mm=[(25, 6), (25, 26), (25, 46)][:base_holes])
    it.add("rib", "rib", "两端三角加强筋", "estimated")
    return it


def _hole(x, y, z, axis, d=6.5):
    return {"diameter_mm": d, "position_mm": [x, y, z], "axis": axis}


def _measure(holes):
    return {"holes": holes}


def test_gate_blocks_until_confirmed():
    it = _bracket_intent()
    assert {p.id for p in it.pending_items()} == {"base", "rib"}
    with pytest.raises(IntentNotReady):
        it.assert_ready()
    it.confirm()
    it.assert_ready()


def test_unknown_blocks_even_after_confirm():
    it = _bracket_intent()
    it.add("h", "other", "立板高度", "unknown")
    it.confirm()
    with pytest.raises(IntentNotReady):
        it.assert_ready()


def test_expected_holes_in_model_coords():
    holes = {h["id"]: h["position_mm"] for h in _bracket_intent().expected_holes()}
    assert holes["wall-1"] == [50, 28, -6]
    assert holes["base-3"] == [25, 0, -46]


def _good_holes():
    wall = [_hole(50, 28, -z, [1, 0, 0]) for z in (6, 26, 46)]
    base = [_hole(25, 0, -z, [0, 1, 0]) for z in (6, 26, 46)]
    return wall + base


def test_verify_pass_brep_stays_unverified_without_visual():
    it = _bracket_intent()
    result = it.verify(_measure(_good_holes()))
    assert result["overall"] == "unverified"
    assert result["ribs_need_geometry_check"] == ["rib"]
    it.record_visual_comparison("ref.png", "iso.png", "孔 3+3、两端有筋，已对照")
    assert it.verify(_measure(_good_holes()))["overall"] == "pass"


def test_verify_fails_when_base_hole_missing():
    # 复盘的真实错误：设计表写 3 个底孔，模型只做了 2 个
    holes = _good_holes()[:-1]
    result = _bracket_intent().verify(_measure(holes))
    assert result["overall"] == "fail"


def test_verify_fails_on_extra_hole():
    holes = _good_holes() + [_hole(10, 0, -10, [0, 1, 0])]
    assert _bracket_intent().verify(_measure(holes))["overall"] == "fail"


def test_verify_fails_on_shifted_hole():
    holes = _good_holes()
    holes[3] = _hole(25.5, 0, -6, [0, 1, 0])
    assert _bracket_intent().verify(_measure(holes))["overall"] == "fail"


def test_visual_comparison_needs_notes():
    with pytest.raises(ValueError):
        _bracket_intent().record_visual_comparison("a", "b", "  ")


def test_angle_bracket_plan_matches_2060_readback():
    from scripts.sw_templates import centered_row, plan_angle_bracket
    assert centered_row(52, 20, 3) == [6, 26, 46]
    plan = plan_angle_bracket(length_mm=52, depth_mm=50, base_thickness_mm=8, wall_thickness_mm=8,
                              height_mm=38, hole_diameter_mm=6.5, wall_hole_us=centered_row(52, 20, 3),
                              wall_hole_from_top_mm=10, base_hole_us=centered_row(52, 20, 3))
    assert plan["profile_mm"] == [(0, 0), (50, 0), (50, 38), (42, 38), (42, 8), (0, 8)]
    pos = {h["id"]: h["position_mm"] for h in plan["intent"].expected_holes()}
    assert pos["wall-1"] == [50, 28, -6] and pos["wall-3"] == [50, 28, -46]
    assert pos["base-1"] == [25, 0, -6]
    assert {p.id for p in plan["intent"].pending_items()} == {"height", "wall_t", "base"}
