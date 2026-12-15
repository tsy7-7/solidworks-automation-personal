"""@brief 受力零件结构规则判定回归测试（无需 SolidWorks）。"""
import pytest

from scripts.sw_structural_rules import (
    check_assembly,
    check_part,
    confirm_manual,
    load_rules,
    render_report,
    required_fillet_radius,
)


def test_rules_file_loads_with_calibration_values():
    rules = load_rules()
    assert rules["rules"]["plate_thickness"]["min_mm"] == 2.0
    assert rules["rules"]["hole_ligament"]["min_ratio_of_diameter"] == 0.5
    assert rules["rules"]["pin"]["min_diameter_mm"] == 2.8
    assert rules["rules"]["slenderness"]["warn_above"] == 15
    assert rules["rules"]["slenderness"]["fail_above"] == 25
    assert rules["rules"]["internal_fillet"]["min_radius_mm"] == 1.0


@pytest.mark.parametrize("thickness,expected", [(2.0, 1.0), (0.8, 1.0), (4.0, 2.0), (None, 1.0)])
def test_required_fillet_radius_is_max_of_ratio_and_floor(thickness, expected):
    assert required_fillet_radius(thickness) == pytest.approx(expected)


def _status(checks, rule):
    return [c["status"] for c in checks if c["rule"] == rule]


def test_plate_thickness_boundary():
    ok = check_part({"name": "p", "role": "plate", "bbox_mm": [2.0, 8.0, 30.0]})
    assert _status(ok["checks"], "plate_thickness") == ["pass"]
    bad = check_part({"name": "p", "role": "plate", "bbox_mm": [1.99, 8.0, 30.0]})
    assert _status(bad["checks"], "plate_thickness") == ["fail"]
    assert bad["status"] == "fail"


def test_restored_crank_fails_every_structural_gate():
    """实测：R18_Rear_B27_Crank 厚 1.2、孔 Φ2.16 孔边肉 0.88、1 条尖内角。"""
    report = check_part({"name": "Crank", "role": "plate", "bbox_mm": [1.2, 4.67, 8.7],
                         "min_wall_mm": 1.2, "holes": [{"d_mm": 2.16, "ligament_mm": 0.88}],
                         "sharp_corners": [{"length_mm": 1.2, "mid_mm": [1.08, 1.96, 0.0]}]})
    assert _status(report["checks"], "plate_thickness") == ["fail"]
    assert _status(report["checks"], "hole_ligament") == ["fail"]
    assert _status(report["checks"], "internal_fillet") == ["fail"]


def test_v31_link_passes_with_only_ligament_tight():
    """实测：电机轴输出连杆 厚 2.0、Φ2.6 孔、孔边肉 1.2 < 0.5d=1.3。"""
    report = check_part({"name": "电机轴输出连杆", "role": "plate", "bbox_mm": [2.0, 5.0, 11.0],
                         "min_wall_mm": 2.0, "holes": [{"d_mm": 2.6, "ligament_mm": 1.2}]})
    assert _status(report["checks"], "plate_thickness") == ["pass"]
    assert _status(report["checks"], "hole_ligament") == ["fail"]


def test_v31_link_with_enough_ligament_passes():
    report = check_part({"name": "MCP固定连杆", "role": "plate", "bbox_mm": [2.0, 8.81, 11.08],
                         "min_wall_mm": 1.5, "holes": [{"d_mm": 2.6, "ligament_mm": 1.35}],
                         "fillets": [{"r_mm": 1.0}]})
    assert report["status"] == "pass"


def test_ligament_ratio_scales_with_diameter():
    small = check_part({"name": "s", "role": "plate", "bbox_mm": [2.0, 5, 10],
                        "holes": [{"d_mm": 2.0, "ligament_mm": 1.1}]})
    big = check_part({"name": "b", "role": "plate", "bbox_mm": [2.0, 5, 10],
                      "holes": [{"d_mm": 6.0, "ligament_mm": 1.1}]})
    assert _status(small["checks"], "hole_ligament") == ["pass"]
    assert _status(big["checks"], "hole_ligament") == ["warning"] or \
        _status(big["checks"], "hole_ligament") == ["fail"]


def test_missing_ligament_is_warning_not_pass():
    report = check_part({"name": "h", "role": "plate", "bbox_mm": [2.0, 5, 10],
                         "holes": [{"d_mm": 2.6, "ligament_mm": None}]})
    assert _status(report["checks"], "hole_ligament") == ["warning"]
    assert report["status"] == "warning"


@pytest.mark.parametrize("bbox,state", [([3, 20, 30], "pass"), ([2, 31, 30], "warning"), ([2, 52, 30], "fail")])
def test_slenderness_thresholds(bbox, state):
    report = check_part({"name": "s", "role": "block", "bbox_mm": bbox})
    assert _status(report["checks"], "slenderness") == [state]


def test_hollow_pin_and_min_diameter():
    report = check_part({"name": "MainShaft", "role": "pin", "bbox_mm": [2.58, 3.6, 14.12],
                         "pin": {"d_mm": 3.6, "hollow": True}})
    assert "fail" in _status(report["checks"], "pin")

    small = check_part({"name": "Hook_Axle", "role": "pin", "bbox_mm": [2.15, 2.15, 6.76],
                        "pin": {"d_mm": 2.15, "hollow": False}})
    assert "fail" in _status(small["checks"], "pin")

    good = check_part({"name": "快拆转轴", "role": "pin", "bbox_mm": [2.8, 2.8, 13.0],
                       "pin": {"d_mm": 2.8, "hollow": False}})
    assert _status(good["checks"], "pin") == ["pass"]
    assert "横卧" in [c["message"] for c in good["checks"] if c["rule"] == "pin_orientation"][0]


def test_min_feature_gate():
    bad = check_part({"name": "PivotPin", "role": "pin", "bbox_mm": [2.68, 2.68, 3.02],
                      "min_wall_mm": 0.34, "pin": {"d_mm": 2.0, "hollow": False}})
    assert _status(bad["checks"], "min_feature") == ["fail"]
    unknown = check_part({"name": "x", "role": "block", "bbox_mm": [5, 5, 5]})
    assert _status(unknown["checks"], "min_feature") == ["warning"]


def test_sharp_corner_fails_but_can_be_exempted():
    m = {"name": "p", "role": "plate", "bbox_mm": [2.0, 5.0, 20.0],
         "sharp_corners": [{"length_mm": 4.0, "mid_mm": [0, 0, 0]}, {"length_mm": 3.0, "mid_mm": [1, 0, 0]}]}
    assert _status(check_part(m)["checks"], "internal_fillet") == ["fail", "fail"]
    exempt = check_part(m, exempt_corners={0: "销孔安装面"})
    states = _status(exempt["checks"], "internal_fillet")
    assert states == ["exempt", "fail"]


def test_small_fillet_fails_and_radius_follows_thickness():
    m = {"name": "p", "role": "block", "bbox_mm": [4.0, 6.0, 10.0], "fillet": None,
         "fillets": [{"r_mm": 1.5}]}
    # 4 mm 壁要求 r ≥ 2.0
    assert _status(check_part(m)["checks"], "internal_fillet") == ["fail"]


def test_assembly_status_goes_through_manual_pending():
    good = {"name": "连杆", "role": "plate", "bbox_mm": [4.89, 8.0, 43.2], "min_wall_mm": 4.89,
            "holes": [{"d_mm": 2.6, "ligament_mm": 1.4}]}
    report = check_assembly([good], reference_part_count=8)
    assert report["status"] == "manual_pending"
    assert report["part_count"] == 1
    confirm_manual(report, "pin_support", "销轴装在主体块上")
    assert report["status"] == "manual_pending"
    confirm_manual(report, "load_path", "合并为 8 件")
    assert report["status"] == "pass"


def test_assembly_fail_wins_over_manual():
    bad = {"name": "Crank", "role": "plate", "bbox_mm": [1.2, 4.67, 8.7]}
    report = check_assembly([bad])
    confirm_manual(report, "pin_support", "ok")
    confirm_manual(report, "load_path", "ok")
    assert report["status"] == "fail"


def test_part_count_sums_instances():
    part = {"name": "销", "role": "pin", "bbox_mm": [3, 3, 20], "pin": {"d_mm": 3, "hollow": False},
            "count": 4}
    report = check_assembly([part])
    assert report["part_count"] == 4


def test_render_report_mentions_status_and_pending_manual_items():
    text = render_report(check_assembly([{"name": "连杆", "role": "plate", "bbox_mm": [1.2, 5, 9]}]))
    assert "fail" in text
    assert "待确认" in text
