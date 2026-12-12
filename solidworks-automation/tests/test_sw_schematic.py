"""@brief 设计示意图生成回归测试（无需 SolidWorks，需要 plotly）。"""
import pytest

plotly = pytest.importorskip("plotly")

from scripts.sw_schematic import _triangulate, preview_from_requirements


def _area(poly, tri):
    (ax, ay), (bx, by), (cx, cy) = (poly[i] for i in tri)
    return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2


def test_l_profile_triangulation_covers_area():
    poly = [(0, 0), (50, 0), (50, 38), (42, 38), (42, 8), (0, 8)]
    tris = _triangulate(poly)
    assert len(tris) == len(poly) - 2
    # L 形面积 = 50*8 + 8*30 = 640
    assert sum(_area(poly, t) for t in tris) == pytest.approx(640)


def test_preview_writes_both_files(tmp_path):
    result = preview_from_requirements(
        name="bracket", length_mm=52, depth_mm=50, base_thickness_mm=8, wall_thickness_mm=8,
        height_mm=38, hole_diameter_mm=6.5, wall_hole_pitch_mm=20, wall_hole_count=3,
        wall_hole_from_top_mm=10, base_hole_pitch_mm=20, base_hole_count=3,
        output_dir=str(tmp_path), open_browser=False)
    for key in ("schematic_html", "3d_html"):
        text = open(result[key], encoding="utf-8").read()
        assert "plotly" in text.lower()
    assert result["plan"]["intent"].expected_hole_count() == 6
    assert "孔总数应为 6 个" in result["checklist"]
