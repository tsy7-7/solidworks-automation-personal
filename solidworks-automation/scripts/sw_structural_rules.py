"""受力零件结构设计规则：从 B-Rep 实测，逐条判定。

起因（灵巧手手指驱动段复盘）：skill 生成的 Finger_Restored 打印后全部断裂，
用户手改的 V3.1 可以使用。两版实测差别全在结构：连杆 1.2 mm 对 2.0 mm、
孔边肉 0.56~0.88 对 1.2~1.35、空心细销、长厚比 32 的细长杆、无内圆角的
小基座。规则数值见 references/structural-design-rules.json，以 V3.1 为下限。

用法：
    from sw_structural_rules import measure_document, measure_assembly, check_part, check_assembly
    report = check_part(measure_document(part_model))        # 单零件
    report = check_assembly(measure_assembly(asm_model, include=["连杆", "支架"]))
    report = confirm_manual(report, "pin_support", "销轴均装在主体块上")

判定：任何自动项 fail -> "fail"；自动项无 fail 但人工项未确认 ->
"manual_pending"；全部确认且无 fail -> "pass"（有 warning 则 "pass_with_warnings"）。
测量函数只读几何，不保存、不重建、不打开新文档。
"""
from __future__ import annotations

import json
import math
import types
from pathlib import Path
from typing import Any

RULES_PATH = Path(__file__).resolve().parent.parent / "references" / "structural-design-rules.json"


def load_rules(path: str | Path | None = None) -> dict[str, Any]:
    return json.loads(Path(path or RULES_PATH).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 判定（纯 Python）

def _check(rule, status, message, **data):
    return {"rule": rule, "status": status, "message": message, **data}


def required_fillet_radius(thickness_mm: float | None, rules: dict | None = None) -> float:
    r = (rules or load_rules())["rules"]["internal_fillet"]
    t = thickness_mm or 0.0
    return max(r["min_radius_ratio_of_thickness"] * t, r["min_radius_mm"])


def check_part(m: dict[str, Any], rules: dict | None = None,
               exempt_corners: dict[int, str] | None = None) -> dict[str, Any]:
    """按测量字典判定一个零件。

    m 字段（毫米）：name, role(plate/pin/block), bbox_mm(升序三边), min_wall_mm,
    holes[{d_mm, ligament_mm}], pin{d_mm, hollow}, sharp_corners[{length_mm, mid_mm}],
    fillets[{r_mm}]。缺失的量判为 warning（无法自动确认），不当作通过。
    exempt_corners：{尖内角序号: 理由}，仅限配合面/销孔安装面/空间放不下。
    """
    R = (rules or load_rules())["rules"]
    exempt_corners = exempt_corners or {}
    role = m.get("role", "block")
    bbox = sorted(m.get("bbox_mm") or [0, 0, 0])
    checks = []

    t_plate = bbox[0]
    if role == "plate":
        need = R["plate_thickness"]["min_mm"]
        ok = t_plate >= need - 1e-6
        checks.append(_check("plate_thickness", "pass" if ok else "fail",
                             f"板厚 {t_plate:g} mm {'≥' if ok else '<'} {need:g} mm", value=t_plate, limit=need))

    wall = m.get("min_wall_mm")
    need = R["min_feature"]["min_mm"]
    if wall is None:
        checks.append(_check("min_feature", "warning", "未测到最薄壁，需人工确认"))
    else:
        ok = wall >= need - 1e-6
        checks.append(_check("min_feature", "pass" if ok else "fail",
                             f"最薄壁 {wall:g} mm {'≥' if ok else '<'} {need:g} mm" + ("" if ok else "，无法成形"),
                             value=wall, limit=need))

    ratio = R["hole_ligament"]["min_ratio_of_diameter"]
    for i, h in enumerate(m.get("holes") or []):
        d, lig = h.get("d_mm"), h.get("ligament_mm")
        need = ratio * d
        if lig is None:
            checks.append(_check("hole_ligament", "warning", f"孔{i} Φ{d:g} 未测到孔边肉，需人工确认", hole=i, d=d))
            continue
        ok = lig >= need - 1e-6
        checks.append(_check("hole_ligament", "pass" if ok else "fail",
                             f"孔{i} Φ{d:g} 孔边肉 {lig:g} mm {'≥' if ok else '<'} {need:g} mm",
                             hole=i, d=d, value=lig, limit=need))

    if role == "pin":
        pin = m.get("pin") or {}
        d, need = pin.get("d_mm"), R["pin"]["min_diameter_mm"]
        if pin.get("hollow"):
            checks.append(_check("pin", "fail", "销轴为空心，须改为实心"))
        if d is None:
            checks.append(_check("pin", "warning", "未测到销径"))
        else:
            ok = d >= need - 1e-6
            checks.append(_check("pin", "pass" if ok else "fail",
                                 f"销径 Φ{d:g} {'≥' if ok else '<'} Φ{need:g}", value=d, limit=need))
        checks.append(_check("pin_orientation", "info", f"交付说明须写明：{R['pin']['print_orientation']}"))
    elif bbox[0] > 0:
        s = R["slenderness"]
        lam = bbox[2] / bbox[0]
        st = "fail" if lam > s["fail_above"] else "warning" if lam > s["warn_above"] else "pass"
        checks.append(_check("slenderness", st, f"长细比 {lam:.1f}（警告 >{s['warn_above']}，不通过 >{s['fail_above']}）",
                             value=round(lam, 2)))

    t_local = wall if wall is not None else t_plate
    r_need = required_fillet_radius(t_local, rules)
    for i, c in enumerate(m.get("sharp_corners") or []):
        if i in exempt_corners:
            checks.append(_check("internal_fillet", "exempt", f"尖内角{i} 豁免：{exempt_corners[i]}", corner=i, **c))
        else:
            checks.append(_check("internal_fillet", "fail", f"尖内角{i}（长 {c.get('length_mm', 0):g} mm）无圆角，需 r ≥ {r_need:g}",
                                 corner=i, limit=r_need, **c))
    if m.get("unresolved_edges"):
        checks.append(_check("internal_fillet", "warning", f"{len(m['unresolved_edges'])} 条边无法自动判断凹凸，需人工看圆角"))
    for f in m.get("fillets") or []:
        r = f.get("r_mm")
        if r is not None and r < r_need - 1e-6:
            checks.append(_check("internal_fillet", "fail", f"内圆角 r{r:g} < {r_need:g}", value=r, limit=r_need))

    return {"name": m.get("name"), "role": role, "checks": checks, "status": _part_status(checks)}


def _part_status(checks):
    states = {c["status"] for c in checks}
    return "fail" if "fail" in states else "warning" if "warning" in states else "pass"


def check_assembly(measurements: list[dict[str, Any]], rules: dict | None = None,
                   exemptions: dict[str, dict[int, str]] | None = None,
                   reference_part_count: int | None = None) -> dict[str, Any]:
    """逐零件判定并附人工项。reference_part_count：参考（已验证）设计在同一区域的零件数。"""
    rules = rules or load_rules()
    exemptions = exemptions or {}
    parts = [check_part(m, rules, exemptions.get(m.get("name"))) for m in measurements]
    count = sum(m.get("count", 1) for m in measurements)
    manual = {k: {"text": v, "confirmed": False, "note": ""} for k, v in rules["manual_rules"].items()}
    manual["load_path"]["text"] += f" 当前零件数 {count}" + (
        f"，参考设计 {reference_part_count}" if reference_part_count else "")
    report = {"parts": parts, "part_count": count, "manual": manual}
    report["status"] = _overall(report)
    return report


def confirm_manual(report: dict[str, Any], rule: str, note: str) -> dict[str, Any]:
    report["manual"][rule].update(confirmed=True, note=note)
    report["status"] = _overall(report)
    return report


def _overall(report):
    states = {p["status"] for p in report["parts"]}
    if "fail" in states:
        return "fail"
    if not all(v["confirmed"] for v in report["manual"].values()):
        return "manual_pending"
    return "pass_with_warnings" if "warning" in states else "pass"


def render_report(report: dict[str, Any]) -> str:
    lines = [f"结构规则检查：{report['status']}（零件 {report['part_count']} 件）"]
    for p in report["parts"]:
        bad = [c for c in p["checks"] if c["status"] in ("fail", "warning")]
        lines.append(f"- {p['name']} [{p['role']}] {p['status']}")
        lines += [f"    {c['status']}: {c['message']}" for c in bad]
    for k, v in report["manual"].items():
        lines.append(f"- 人工项 {k}: {'已确认 ' + v['note'] if v['confirmed'] else '待确认 — ' + v['text']}")
    return "\n".join(lines)


# ---------------------------------------------------------------- B-Rep 实测（SolidWorks COM）

def _g(obj, name):
    """pywin32 动态分派下无参方法可能表现为属性，两种都兼容。"""
    v = getattr(obj, name)
    return v() if isinstance(v, types.MethodType) else v


def _sub(a, b): return [a[i] - b[i] for i in range(3)]
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))
def _cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(a):
    n = math.sqrt(_dot(a, a)) or 1.0
    return [x / n for x in a]


class _Face:
    """缓存一个面的曲面类型与三角网格（含朝外法向）。法向一律取网格法向：
    Surface.EvaluateAtPoint 的法向与面朝向的组合在实测中不可靠。"""

    def __init__(self, face):
        self.face = face
        s = _g(face, "GetSurface")
        self.is_plane = bool(_g(s, "IsPlane"))
        self.is_cyl = bool(_g(s, "IsCylinder"))
        tri = face.GetTessTriangles(True)
        nor = _g(face, "GetTessNorms")
        self.verts = [list(tri[i:i + 3]) for i in range(0, len(tri or []), 3)]
        self.norms = [_unit(list(nor[i:i + 3])) for i in range(0, len(nor or []), 3)]
        self.normal = _unit(list(_g(face, "Normal"))) if self.is_plane else None
        if self.is_cyl:
            p = _g(s, "CylinderParams")
            self.origin, self.axis, self.radius = list(p[0:3]), _unit(list(p[3:6])), p[6]
        self.area = _g(face, "GetArea")

    def normal_at(self, p):
        if self.is_plane:
            return self.normal
        i = min(range(len(self.verts)), key=lambda k: math.dist(self.verts[k], p))
        return self.norms[i]

    def contains(self, p, tol=1e-6):
        q = self.face.GetClosestPointOn(p[0], p[1], p[2])
        return q is not None and math.dist(q[0:3], p) < tol

    def axial_span(self):
        s = [_dot(_sub(v, self.origin), self.axis) for v in self.verts]
        return min(s), max(s)

    def concave(self):
        """圆柱面：朝外法向指向轴线 -> 凹（孔、内圆角）。"""
        v, n = self.verts[0], self.norms[0]
        rad = _sub(v, self.origin)
        rad = _sub(rad, [_dot(rad, self.axis) * x for x in self.axis])
        return _dot(n, rad) < 0


def _coaxial(a: _Face, b: _Face, tol=5e-5):
    if abs(abs(_dot(a.axis, b.axis)) - 1) > 1e-4:
        return False
    w = _sub(b.origin, a.origin)
    w = _sub(w, [_dot(w, a.axis) * x for x in a.axis])
    return math.sqrt(_dot(w, w)) < tol


def _ligament(hole: _Face, faces: list[_Face]):
    s0, s1 = hole.axial_span()
    half = (s1 - s0) / 2
    p = [hole.origin[i] + hole.axis[i] * (s0 + s1) / 2 for i in range(3)]
    best = None
    for f in faces:
        if f is hole:
            continue
        if f.is_plane and abs(_dot(f.normal, hole.axis)) > 0.9:
            continue  # 孔两端的端面
        if f.is_cyl and _coaxial(f, hole) and f.concave():
            continue  # 沉孔台阶等同轴凹面
        q = f.face.GetClosestPointOn(p[0], p[1], p[2])
        if q is None:
            continue
        w = _sub(q[0:3], p)
        ax = _dot(w, hole.axis)
        if abs(ax) > half + 1e-6:
            continue
        radial = math.sqrt(max(_dot(w, w) - ax * ax, 0.0))
        lig = radial - hole.radius
        if lig > -1e-7 and (best is None or lig < best):
            best = lig
    return best


def _walls_and_gaps(faces: list[_Face]):
    """相对平行平面对：朝外法向相背 -> 实体壁厚；相向 -> 槽宽。要求两面投影有重叠。"""
    planes = [f for f in faces if f.is_plane and f.verts]
    walls, gaps = [], []
    for i, a in enumerate(planes):
        for b in planes[i + 1:]:
            if _dot(a.normal, b.normal) > -0.999:
                continue
            d = _dot(_sub(b.verts[0], a.verts[0]), a.normal)
            if abs(d) < 1e-7:
                continue
            overlap = False
            for k in range(0, len(a.verts), 3):
                c = [sum(a.verts[k + j][x] for j in range(3)) / 3 for x in range(3)]
                proj = [c[x] + d * a.normal[x] for x in range(3)]
                if b.contains(proj):
                    overlap = True
                    break
            if overlap:
                (walls if d < 0 else gaps).append(abs(d))
    return walls, gaps


def _sharp_concave_edges(body, by_face, unresolved):
    out = []
    for e in _g(body, "GetEdges") or []:
        fs = _g(e, "GetTwoAdjacentFaces2")
        if not fs or len(fs) != 2 or any(x is None for x in fs):
            continue
        f1, f2 = (by_face.get(x) for x in fs)
        if f1 is None or f2 is None:
            continue
        cur = _g(e, "GetCurve")
        prm = _g(e, "GetCurveParams2")
        chord = [(prm[i] + prm[i + 3]) / 2 for i in range(3)]
        q = e.GetClosestPointOn(*chord)  # 弦中点投影到边上；参数中点在部分边上会偏离边线
        if q is None:
            continue
        cq = cur.GetClosestPointOn(q[0], q[1], q[2])  # 边返回的参数与曲线参数不一致，改取曲线自己的参数
        ev = cur.Evaluate2(cq[3], 1)
        m, tan = list(q[0:3]), _unit(list(ev[3:6]))
        if math.dist(ev[0:3], m) > 1e-6:
            continue
        n1, n2 = f1.normal_at(m), f2.normal_at(m)
        if _dot(n1, n2) > 0.98:
            continue  # 相切过渡（已有圆角的边界）
        d2 = _unit(_cross(tan, n2))
        for eps in (2e-5, 1e-4, 4e-6):
            inside = [f2.contains([m[i] + sg * eps * d2[i] for i in range(3)]) for sg in (1, -1)]
            if inside[0] != inside[1]:
                break
        else:
            unresolved.append(round(math.dist(prm[0:3], prm[3:6]) * 1000, 2))
            continue  # 判不出面在边的哪一侧，不猜，计数后报人工
        if inside[1]:
            d2 = [-x for x in d2]
        if _dot(n1, d2) > 0.02:
            a, b = list(prm[0:3]), list(prm[3:6])
            try:
                length = cur.GetLength3(prm[6], prm[7])
            except Exception:
                length = math.dist(a, b)
            out.append({"length_mm": round(length * 1000, 2), "mid_mm": [round(x * 1000, 2) for x in m]})
    return out


def measure_body(body, name: str = "") -> dict[str, Any]:
    raw = _g(body, "GetFaces") or []
    faces = [_Face(f) for f in raw]
    # COM 每次返回新包装对象，边的相邻面要用 IsSame 对回缓存
    by_face = _FaceIndex(raw, faces)
    box = _g(body, "GetBodyBox")
    bbox = sorted(round((box[i + 3] - box[i]) * 1000, 3) for i in range(3))

    holes, fillets, convex_cyl = [], [], []
    for f in faces:
        if not f.is_cyl or not f.verts:
            continue
        s0, s1 = f.axial_span()
        span = f.area / (f.radius * (s1 - s0)) if s1 - s0 > 1e-9 else 0
        if f.concave():
            (holes if span > 5 else fillets).append((f, span))
        else:
            convex_cyl.append((f, s1 - s0))

    walls, gaps = _walls_and_gaps(faces)
    unresolved: list[float] = []
    m: dict[str, Any] = {
        "name": name,
        "bbox_mm": bbox,
        "min_wall_mm": round(min(walls) * 1000, 3) if walls else None,
        "min_gap_mm": round(min(gaps) * 1000, 3) if gaps else None,
        "holes": [],
        "fillets": [{"r_mm": round(f.radius * 1000, 3)} for f, _ in fillets],
        "sharp_corners": _sharp_concave_edges(body, by_face, unresolved),
        "unresolved_edges": unresolved,
    }
    seen = []
    for f, _ in holes:
        if any(_coaxial(f, o) and abs(f.radius - o.radius) < 1e-7 for o in seen):
            continue  # 同一个孔被分割成多个面
        seen.append(f)
        lig = _ligament(f, faces)
        m["holes"].append({"d_mm": round(f.radius * 2000, 3), "ligament_mm": None if lig is None else round(lig * 1000, 3),
                           "axis": [round(x, 3) for x in f.axis]})

    # 角色：沿最长边的凸圆柱占满截面 -> 销；最薄边 < 中间边一半 -> 板；否则块
    role = "block"
    allv = [v for f in faces for v in f.verts]
    for f, _ in sorted(convex_cyl, key=lambda x: -x[1]):
        s = [_dot(v, f.axis) for v in allv]
        L = max(s) - min(s)
        if L * 1000 < bbox[2] - 1e-3 or 2 * f.radius * 1000 < 0.85 * bbox[1]:
            continue  # 轴线不沿最长边，或圆柱没占满截面
        ds = [2 * g.radius for g, ln in convex_cyl if _coaxial(g, f) and ln >= 0.3 * L]
        if ds:
            role = "pin"
            hollow = any(_coaxial(h, f) for h, _ in holes)
            m["pin"] = {"d_mm": round(min(ds) * 1000, 3), "hollow": hollow}
            break
    if role != "pin" and bbox[0] < 0.5 * bbox[1]:
        role = "plate"
    m["role"] = role
    if role == "plate" and m["min_wall_mm"] is None:
        m["min_wall_mm"] = bbox[0]
    return m


class _FaceIndex:
    def __init__(self, raw, faces):
        self.pairs = list(zip(raw, faces))

    def get(self, face):
        for r, f in self.pairs:
            try:
                if r.IsSame(face):
                    return f
            except Exception:
                pass
        return None


def measure_document(model, name: str | None = None) -> dict[str, Any]:
    """零件文档：取第一个可见实体。多实体零件请对每个实体调用 measure_body。"""
    bodies = model.GetBodies2(0, True) or []
    if not bodies:
        raise ValueError("零件没有可见实体")
    return measure_body(bodies[0], name or Path(_g(model, "GetPathName")).stem)


def measure_assembly(asm, include: list[str] | None = None) -> list[dict[str, Any]]:
    """按零件文件去重测量；include 为文件名关键字过滤（None 测全部）��count 为实例数。"""
    out: dict[str, dict] = {}
    for c in asm.GetComponents(False) or []:
        if _g(c, "IsSuppressed"):
            continue
        m = _g(c, "GetModelDoc2")
        if m is None or _g(m, "GetType") != 1:
            continue
        path = _g(m, "GetPathName")
        stem = Path(path).stem
        if include and not any(k in stem for k in include):
            continue
        if path in out:
            out[path]["count"] += 1
            continue
        out[path] = measure_document(m, stem)
        out[path]["count"] = 1
    return list(out.values())
