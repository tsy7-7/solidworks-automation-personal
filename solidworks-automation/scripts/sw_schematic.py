"""设计示意图生成器：从 DesignIntent / plan_angle_bracket 生成 Plotly 交互式预览图。

输出一个 HTML 文件，浏览器打开后可旋转（3D）、缩放、悬停查看尺寸。
深色背景 + 青色轮廓 + 黄色孔位标注风格。
"""
from __future__ import annotations
import json
import math
import webbrowser
from pathlib import Path

try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

DARK_BG = "#0d1117"
GRID_COLOR = "#1e2a3a"
CYAN = "#00e5ff"
YELLOW = "#ffd600"
GREEN = "#00ff9f"
ORANGE = "#ff6d00"
WHITE = "#e0e0e0"
DIM_COLOR = "#7b8fa6"


def _dim_line_2d(fig, x1, y1, x2, y2, label, row=1, col=1, offset=4, color=DIM_COLOR):
    """在 2D 子图中画带箭头的尺寸线。"""
    # 中点放文字
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    # 判断水平/竖直来偏移文字
    if abs(x2 - x1) > abs(y2 - y1):
        my += offset
    else:
        mx += offset
    fig.add_annotation(x=mx, y=my, text=label, showarrow=False,
                       font=dict(color=color, size=11), row=row, col=col)
    fig.add_shape(type="line", x0=x1, y0=y1, x1=x2, y1=y2,
                  line=dict(color=color, width=1, dash="dot"), row=row, col=col)


def _circle_2d(fig, cx, cy, r, color=YELLOW, row=1, col=1):
    theta = [i * math.pi / 18 for i in range(37)]
    xs = [cx + r * math.cos(t) for t in theta]
    ys = [cy + r * math.sin(t) for t in theta]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines",
                             line=dict(color=color, width=2),
                             showlegend=False, hoverinfo="skip"),
                  row=row, col=col)
    fig.add_trace(go.Scatter(x=[cx], y=[cy], mode="markers",
                             marker=dict(color=color, size=5, symbol="cross"),
                             showlegend=False,
                             hovertemplate=f"孔中心 ({cx:.1f}, {cy:.1f})<extra></extra>"),
                  row=row, col=col)


def generate_angle_bracket_schematic(plan: dict, output_path: str | None = None,
                                     open_browser: bool = True) -> str:
    """
    输入 sw_templates.plan_angle_bracket() 的返回值，生成交互式预览 HTML。

    返回输出文件路径。
    """
    if not HAS_PLOTLY:
        raise ImportError("需要 plotly：python -m pip install plotly")

    intent = plan["intent"]
    profile = plan["profile_mm"]          # [(x,y), ...]
    L = plan["extrude_mm"]                # 长度

    # 从 intent 拿各项
    sizes = {it.id: it for it in intent.items}
    d_item = sizes.get("size")
    # 外廓
    px = [p[0] for p in profile] + [profile[0][0]]
    py = [p[1] for p in profile] + [profile[0][1]]
    depth = max(px)   # 50
    height = max(py)  # 38

    # 孔信息
    wall_holes = sizes.get("wall")
    base_holes = sizes.get("base")
    wall_centers = wall_holes.data["centers_mm"] if wall_holes else []
    base_centers = base_holes.data["centers_mm"] if base_holes else []
    hole_d = wall_holes.data["diameter_mm"] if wall_holes else 6.5

    # ── 布局：左=正视图 中=俯视图 右=侧视图 ──
    fig = make_subplots(
        rows=1, cols=3,
        subplot_titles=["正视图（前视）", f"俯视图（底板，宽度 {L} mm）",
                        f"侧视图（立板，宽度 {L} mm）"],
        horizontal_spacing=0.08,
    )

    # ── 正视图：L 形截面 ──
    fig.add_trace(go.Scatter(x=px, y=py, mode="lines",
                             line=dict(color=CYAN, width=3),
                             fill="toself", fillcolor="rgba(0,229,255,0.07)",
                             name="截面轮廓",
                             hovertemplate="截面<extra></extra>"),
                  row=1, col=1)
    # 尺寸线
    _dim_line_2d(fig, 0, -6, depth, -6, f"{depth}", row=1, col=1, offset=0, color=YELLOW)
    _dim_line_2d(fig, depth + 6, 0, depth + 6, height, f"{height}", row=1, col=1,
                 offset=0, color=YELLOW)
    # 底板厚
    b = profile[4][1]  # (42,8) 的 y
    _dim_line_2d(fig, -8, 0, -8, b, f"{b}", row=1, col=1, offset=0, color=DIM_COLOR)
    fig.update_xaxes(range=[-15, depth + 20], row=1, col=1)
    fig.update_yaxes(range=[-15, height + 15], row=1, col=1)

    # ── 俯视图：底板，显示沿宽度方向的 3 个孔 ──
    fig.add_trace(go.Scatter(x=[0, L, L, 0, 0], y=[0, 0, depth, depth, 0],
                             mode="lines", line=dict(color=CYAN, width=3),
                             fill="toself", fillcolor="rgba(0,229,255,0.07)",
                             name="底板", showlegend=False,
                             hovertemplate="底板<extra></extra>"),
                  row=1, col=2)
    # base_centers 是上视草图坐标 (x=深度方向, u=沿长度)；俯视图横轴=长度，纵轴=深度
    for i, (xd, xu) in enumerate(base_centers):
        _circle_2d(fig, xu, xd, hole_d / 2, color=YELLOW, row=1, col=2)
        if i == 0:
            fig.add_annotation(x=xu, y=xd + hole_d / 2 + 5,
                               text=f"Ø{hole_d}", showarrow=False,
                               font=dict(color=YELLOW, size=11), row=1, col=2)
    if len(base_centers) >= 2:
        u0, u1 = base_centers[0][1], base_centers[1][1]
        _dim_line_2d(fig, u0, -8, u1, -8, f"{u1-u0:.0f}", row=1, col=2,
                     offset=0, color=DIM_COLOR)
    _dim_line_2d(fig, 0, depth + 6, L, depth + 6, f"{L:.0f}", row=1, col=2, offset=0, color=YELLOW)
    _dim_line_2d(fig, -8, 0, -8, depth, f"{depth:.0f}", row=1, col=2, offset=0, color=YELLOW)
    # 立板在俯视图中的投影（深度 depth-t ~ depth）
    t_wall = depth - profile[3][0]
    fig.add_shape(type="rect", x0=0, y0=depth - t_wall, x1=L, y1=depth,
                  line=dict(color=CYAN, width=1, dash="dash"), row=1, col=2)
    fig.update_xaxes(range=[-15, L + 15], row=1, col=2)
    fig.update_yaxes(range=[-15, depth + 15], row=1, col=2)

    # ── 侧视图：立板，显示沿宽度方向的 3 个孔 ──
    # 从 +X 看立板外表面，外表面从底面一直到顶面，高度 = 总高
    wall_h = height
    fig.add_shape(type="line", x0=0, y0=b, x1=L, y1=b,
                  line=dict(color=CYAN, width=1, dash="dash"), row=1, col=3)
    fig.add_trace(go.Scatter(x=[0, L, L, 0, 0], y=[0, 0, wall_h, wall_h, 0],
                             mode="lines", line=dict(color=CYAN, width=3),
                             fill="toself", fillcolor="rgba(0,229,255,0.07)",
                             name="立板", showlegend=False,
                             hovertemplate="立板<extra></extra>"),
                  row=1, col=3)
    for i, (xu, xy) in enumerate(wall_centers):
        ylocal = xy  # 右视草图 y = 模型 Y，即离底面高度
        _circle_2d(fig, xu, ylocal, hole_d / 2, color=YELLOW, row=1, col=3)
        if i == 0:
            fig.add_annotation(x=xu, y=ylocal + hole_d / 2 + 5,
                               text=f"Ø{hole_d}", showarrow=False,
                               font=dict(color=YELLOW, size=11), row=1, col=3)
    if len(wall_centers) >= 2:
        u0, u1 = wall_centers[0][0], wall_centers[1][0]
        _dim_line_2d(fig, u0, -8, u1, -8, f"{u1-u0:.0f}", row=1, col=3,
                     offset=0, color=DIM_COLOR)
    # 孔到顶边距离
    if wall_centers:
        top_dist = wall_h - wall_centers[0][1]
        _dim_line_2d(fig, L + 6, wall_h - top_dist, L + 6, wall_h,
                     f"{top_dist:.0f}", row=1, col=3, offset=0, color=DIM_COLOR)
    _dim_line_2d(fig, -8, 0, -8, wall_h, f"{wall_h:.0f}", row=1, col=3,
                 offset=0, color=YELLOW)
    fig.update_xaxes(range=[-15, L + 20], row=1, col=3)
    fig.update_yaxes(range=[-15, wall_h + 15], row=1, col=3)

    # ── 全局样式 ──
    pending = intent.pending_items()
    confirm_note = ("⚠ 以下尺寸为估算，需确认：" +
                    "、".join(p.id for p in pending)) if pending else "✓ 所有标注尺寸来自原图"
    fig.update_layout(
        title=dict(
            text=f"<b>{intent.name}</b>　设计示意图<br>"
                 f"<span style='font-size:13px;color:{YELLOW}'>{confirm_note}</span>",
            font=dict(color=WHITE, size=18),
        ),
        paper_bgcolor=DARK_BG,
        plot_bgcolor=DARK_BG,
        font=dict(color=WHITE, family="monospace"),
        height=560,
        margin=dict(t=90, b=40, l=20, r=20),
        showlegend=False,
    )
    fig.update_xaxes(showgrid=True, gridcolor=GRID_COLOR, zeroline=False,
                     tickfont=dict(color=DIM_COLOR, size=10))
    fig.update_yaxes(showgrid=True, gridcolor=GRID_COLOR, zeroline=False,
                     tickfont=dict(color=DIM_COLOR, size=10))
    # 每个子图 1:1 比例，避免把方孔画成椭圆
    for i, anchor in ((1, "y"), (2, "y2"), (3, "y3")):
        fig.update_xaxes(scaleanchor=anchor, scaleratio=1, row=1, col=i)
    for ann in fig.layout.annotations:
        if ann.text in ["正视图（前视）",
                        f"俯视图（底板，宽度 {L} mm）",
                        f"侧视图（立板，宽度 {L} mm）"]:
            ann.font.color = GREEN
            ann.font.size = 13

    out = Path(output_path) if output_path else Path("outputs") / f"{intent.name}_schematic.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(out), include_plotlyjs="cdn")
    if open_browser:
        webbrowser.open(out.as_uri())
    return str(out)


def _triangulate(poly):
    """简单多边形耳切三角化（支持 L 形等凹多边形），返回顶点索引三元组。"""
    pts = list(poly)
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts)))
    idx = list(range(len(pts))) if area > 0 else list(range(len(pts)))[::-1]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0

    tris = []
    guard = 0
    while len(idx) > 3 and guard < 1000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 0:
                continue
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
    tris.append(tuple(idx))
    return tris


def _extruded_mesh(profile, length, color=CYAN, opacity=0.35):
    """把截面沿 -Z 拉伸成半透明实体网格。"""
    n = len(profile)
    xs = [p[0] for p in profile] * 2
    ys = [p[1] for p in profile] * 2
    zs = [0.0] * n + [-float(length)] * n
    i, j, k = [], [], []
    for a, b, c in _triangulate(profile):
        i += [a, a + n]; j += [b, c + n]; k += [c, b + n]
    for s in range(n):
        t = (s + 1) % n
        i += [s, s]; j += [t, t + n]; k += [t + n, s + n]
    return go.Mesh3d(x=xs, y=ys, z=zs, i=i, j=j, k=k, color=color, opacity=opacity,
                     flatshading=True, hoverinfo="skip", showscale=False)


def generate_angle_bracket_3d(plan: dict, output_path: str | None = None,
                               open_browser: bool = True) -> str:
    """生成 Plotly 3D 线框图（等轴测），和 2D 多视图互补。"""
    if not HAS_PLOTLY:
        raise ImportError("需要 plotly：python -m pip install plotly")

    profile = plan["profile_mm"]
    L = plan["extrude_mm"]
    intent = plan["intent"]

    def extrude_profile(profile, length):
        """把二维截面沿 -Z 方向拉伸，返回前后两个轮廓的线段集合。"""
        px = [p[0] for p in profile] + [profile[0][0]]
        py = [p[1] for p in profile] + [profile[0][1]]
        traces = []
        # 前面（Z=0）
        traces.append(go.Scatter3d(x=px, y=py, z=[0] * len(px), mode="lines",
                                   line=dict(color=CYAN, width=4), showlegend=False,
                                   hoverinfo="skip"))
        # 后面（Z=-L）
        traces.append(go.Scatter3d(x=px, y=py, z=[-L] * len(px), mode="lines",
                                   line=dict(color=CYAN, width=4), showlegend=False,
                                   hoverinfo="skip"))
        # 连接前后轮廓的棱线（只画顶点）
        for i in range(len(profile)):
            traces.append(go.Scatter3d(
                x=[profile[i][0], profile[i][0]],
                y=[profile[i][1], profile[i][1]],
                z=[0, -L], mode="lines",
                line=dict(color=CYAN, width=2, dash="dot"),
                showlegend=False, hoverinfo="skip"))
        return traces

    fig = go.Figure()
    fig.add_trace(_extruded_mesh(profile, L))
    for t in extrude_profile(profile, L):
        fig.add_trace(t)

    # 孔位（上视面孔：底板，轴向Y）
    base_item = next((it for it in intent.items if it.id == "base"), None)
    if base_item:
        d = base_item.data["diameter_mm"]
        for xu, xz in base_item.data["centers_mm"]:
            # 底板孔：X=xu，Z=-xz，Y 穿底板
            b_thick = [p[1] for p in profile if p[0] == 0]
            y_top = min(b_thick) if b_thick else 8
            theta = [i * math.pi / 18 for i in range(37)]
            fig.add_trace(go.Scatter3d(
                x=[xu + d / 2 * math.cos(t) for t in theta],
                y=[0] * 37,
                z=[-xz + d / 2 * math.sin(t) for t in theta],
                mode="lines", line=dict(color=YELLOW, width=2),
                showlegend=False,
                hovertemplate=f"底板孔 ({xu:.0f}, {xz:.0f})<br>Ø{d}<extra></extra>"))

    # 立板孔（右视面孔：轴向X）
    wall_item = next((it for it in intent.items if it.id == "wall"), None)
    if wall_item:
        d = wall_item.data["diameter_mm"]
        x_offset = wall_item.data.get("offset_mm", max(p[0] for p in profile))
        for xu, xy in wall_item.data["centers_mm"]:
            theta = [i * math.pi / 18 for i in range(37)]
            fig.add_trace(go.Scatter3d(
                x=[x_offset] * 37,
                y=[xy + d / 2 * math.sin(t) for t in theta],
                z=[-xu + d / 2 * math.cos(t) for t in theta],
                mode="lines", line=dict(color=YELLOW, width=2),
                showlegend=False,
                hovertemplate=f"立板孔 ({xu:.0f}, {xy:.0f})<br>Ø{d}<extra></extra>"))

    pending = intent.pending_items()
    confirm_note = ("⚠ 估算项待确认：" + "、".join(p.id for p in pending)) if pending else "✓ 尺寸来自标注"
    fig.update_layout(
        title=dict(text=f"<b>{intent.name}</b> 3D 预览　<span style='font-size:13px'>{confirm_note}</span>",
                   font=dict(color=WHITE, size=16)),
        paper_bgcolor=DARK_BG,
        scene=dict(
            xaxis=dict(title=dict(text="深度 X (mm)", font=dict(color=WHITE)),
                       backgroundcolor=DARK_BG, gridcolor=GRID_COLOR, showbackground=True),
            yaxis=dict(title=dict(text="高度 Y (mm)", font=dict(color=WHITE)),
                       backgroundcolor=DARK_BG, gridcolor=GRID_COLOR, showbackground=True),
            zaxis=dict(title=dict(text="长度 Z (mm)", font=dict(color=WHITE)),
                       backgroundcolor=DARK_BG, gridcolor=GRID_COLOR, showbackground=True),
            aspectmode="data",
            camera=dict(eye=dict(x=1.6, y=1.0, z=0.9), up=dict(x=0, y=1, z=0)),
        ),
        font=dict(color=WHITE),
        height=600,
        margin=dict(t=70, b=10, l=10, r=10),
    )

    out = Path(output_path) if output_path else Path("outputs") / f"{intent.name}_3d.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(out), include_plotlyjs="cdn")
    if open_browser:
        webbrowser.open(out.as_uri())
    return str(out)


def preview_from_requirements(name, length_mm, depth_mm, base_thickness_mm,
                               wall_thickness_mm, height_mm, hole_diameter_mm,
                               wall_hole_pitch_mm, wall_hole_count,
                               base_hole_pitch_mm, base_hole_count,
                               wall_hole_from_top_mm, output_dir="outputs",
                               open_browser=True):
    """一步生成 2D+3D 两个预览文件，不用手动组装 plan。"""
    try:
        from .sw_templates import centered_row, plan_angle_bracket
    except ImportError:
        from sw_templates import centered_row, plan_angle_bracket

    plan = plan_angle_bracket(
        length_mm=length_mm, depth_mm=depth_mm,
        base_thickness_mm=base_thickness_mm, wall_thickness_mm=wall_thickness_mm,
        height_mm=height_mm, hole_diameter_mm=hole_diameter_mm,
        wall_hole_us=centered_row(length_mm, wall_hole_pitch_mm, wall_hole_count),
        wall_hole_from_top_mm=wall_hole_from_top_mm,
        base_hole_us=centered_row(length_mm, base_hole_pitch_mm, base_hole_count),
        reference_note=f"由需求自动生成，估算项需确认",
    )
    plan["intent"].name = name
    p2d = generate_angle_bracket_schematic(
        plan, f"{output_dir}/{name}_schematic.html", open_browser=open_browser)
    p3d = generate_angle_bracket_3d(
        plan, f"{output_dir}/{name}_3d.html", open_browser=open_browser)
    checklist = plan["intent"].render_checklist()
    return {"schematic_html": p2d, "3d_html": p3d, "checklist": checklist, "plan": plan}
