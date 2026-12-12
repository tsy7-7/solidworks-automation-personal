"""零件模板的“规划层”：由主参数一次算出轮廓、各孔草图（含基准面）和设计意图清单。

纯数学，不碰 COM；建模脚本直接取用 plan 的坐标，不再现场推变换。
当前只含直角角码（L 型截面沿长度拉伸 + 底板孔 + 立板孔）。

约定（与 2060 角码复盘一致，单位 mm）：
  * L 截面画在前视面：(0,0)->(D,0)->(D,H)->(D-t,H)->(D-t,b)->(0,b)，
    其中 D=深度(50)、H=总高、t=立板厚、b=底板厚。
  * 沿 -Z 拉伸长度 L，故模型 Z 范围 [-L, 0]，孔沿长度方向的位置 u 对应模型 Z=-u。
  * 底板孔：上视面草图 (x, u)；上视面草图 y = 模型 -Z，所以直接填 u。
    轴向模型 Y，贯穿底板。
  * 立板孔：右视面草图 (u, y)；右视面草图 x = 模型 -Z，所以直接填 u。
    轴向模型 X；孔心高度 y = H - 孔到顶边距离。
"""
from __future__ import annotations

try:
    from .sw_design_intent import DesignIntent
except ImportError:
    from sw_design_intent import DesignIntent


def centered_row(length_mm, pitch_mm, count):
    """沿长度居中的等距孔位置 u 列表，例如 52、20、3 -> [6, 26, 46]。"""
    span = pitch_mm * (count - 1)
    if span > length_mm:
        raise ValueError("孔距总跨度超过长度")
    start = (length_mm - span) / 2.0
    return [start + pitch_mm * i for i in range(count)]


def plan_angle_bracket(*, length_mm, depth_mm, base_thickness_mm, wall_thickness_mm, height_mm,
                       hole_diameter_mm, wall_hole_us, wall_hole_from_top_mm,
                       base_hole_us, base_hole_x_mm=None, sources=None, reference_note=""):
    """返回 dict: profile_mm、extrude_mm、cut_planes、intent。

    sources: {'wall_holes': ..., 'base_holes': ..., 'height': ..., 'wall_thickness': ...,
              'base_hole_x': ...} 每项取 DesignIntent 的 source 值；缺省按
    wall_holes=annotated，其余 estimated，让用户必须确认。
    """
    src = {"wall_holes": "annotated", "base_holes": "estimated", "height": "estimated",
           "wall_thickness": "estimated", "base_hole_x": "estimated"}
    src.update(sources or {})
    d, h, t, b = depth_mm, height_mm, wall_thickness_mm, base_thickness_mm
    if not (0 < b < h and 0 < t < d):
        raise ValueError("厚度必须小于总高/深度")
    wall_y = h - wall_hole_from_top_mm
    if wall_y <= b:
        raise ValueError("立板孔心落在底板内，检查孔到顶边距离")
    x_base = d / 2.0 if base_hole_x_mm is None else base_hole_x_mm
    profile = [(0, 0), (d, 0), (d, h), (d - t, h), (d - t, b), (0, b)]

    intent = DesignIntent("直角角码", reference_note)
    intent.add("size", "envelope", f"长 {length_mm}、深 {d}", "annotated")
    intent.add("base_t", "thickness", f"底板厚 {b}", "annotated")
    intent.add("height", "thickness", f"总高 {h}", src["height"])
    intent.add("wall_t", "thickness", f"立板厚 {t}", src["wall_thickness"])
    intent.add_holes("wall", f"立板孔 {len(wall_hole_us)} 个 Ø{hole_diameter_mm}，距顶边 {wall_hole_from_top_mm}",
                     src["wall_holes"], plane="Right Plane", diameter_mm=hole_diameter_mm,
                     centers_mm=[(u, wall_y) for u in wall_hole_us], offset_mm=d)
    intent.add_holes("base", f"底板孔 {len(base_hole_us)} 个 Ø{hole_diameter_mm}，居深度 x={x_base}",
                     src["base_holes"], plane="Top Plane", diameter_mm=hole_diameter_mm,
                     centers_mm=[(x_base, u) for u in base_hole_us])
    return {
        "profile_mm": profile,
        "profile_plane": "Front Plane",
        "extrude_mm": length_mm,
        "extrude_toward": "-Z",
        "cut_planes": {"wall": "Right Plane", "base": "Top Plane"},
        "intent": intent,
    }
