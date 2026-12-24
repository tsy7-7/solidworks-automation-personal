"""建模前的“设计意图清单”：先让用户确认读图结果，建模后逐项对 B-Rep 验收。

解决的问题（2060 角码复盘）：
  * 读图就错了（底板孔 3 个读成 2 个、两端三角筋漏建），而孔位检查只拿模型和 AI
    自己的设计表比，发现不了“设计表本身错了”。
  * run_review 的 pass 被当成“符合来源图”。

流程：
  1. 建模前创建 DesignIntent，每个特征标注来源 source：
       annotated 图上有标注 / counted 图上能数出来 / derived 由标注推导
       estimated 估算 / unknown 无依据
  2. `render_checklist()` 给用户确认；`assert_ready()` 在 estimated/unknown
     或用户未确认时抛错，禁止开始建模。
  3. 建模后 `verify(measurements)` 用 B-Rep 孔轴线逐项比对，并要求孔总数相等
     （多孔、少孔都失败）；与来源图并排目视比对未记录前状态恒为 unverified。
"""
from __future__ import annotations

from dataclasses import dataclass, field

try:
    from .sw_plane_map import parallel_axes, plane_axes, sketch_to_model
except ImportError:
    from sw_plane_map import parallel_axes, plane_axes, sketch_to_model

SOURCES = ("annotated", "counted", "derived", "estimated", "unknown")
NEEDS_CONFIRMATION = ("estimated", "unknown")
_NOT_APPLICABLE = object()


class IntentNotReady(RuntimeError):
    pass


@dataclass
class IntentItem:
    id: str
    kind: str                 # envelope / thickness / hole / rib / other
    text: str                 # 给用户看的一句话
    source: str               # SOURCES 之一
    data: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.source not in SOURCES:
            raise ValueError(f"source 必须是 {SOURCES}，收到 {self.source!r}")


class DesignIntent:
    def __init__(self, name: str, reference_note: str = ""):
        self.name = name
        self.reference_note = reference_note
        self.items: list[IntentItem] = []
        self.user_confirmed = False
        self.visual_comparison: dict | None = None

    def add(self, item_id, kind, text, source, **data):
        self.items.append(IntentItem(item_id, kind, text, source, dict(data)))
        return self

    def add_holes(self, item_id, text, source, *, plane, diameter_mm, centers_mm, offset_mm=0.0,
                  mount_normal=_NOT_APPLICABLE):
        """接口直孔传独立取得的模型坐标法向，未知传 None。非接口孔省略，兼容原有调用。"""
        extra = {} if mount_normal is _NOT_APPLICABLE else {"mount_normal": mount_normal}
        return self.add(item_id, "hole", text, source, plane=plane, diameter_mm=float(diameter_mm),
                        centers_mm=[tuple(map(float, c)) for c in centers_mm], offset_mm=float(offset_mm), **extra)

    # ---- 建模前 ----
    def render_checklist(self) -> str:
        labels = {"annotated": "标注", "counted": "图上数出", "derived": "推导",
                  "estimated": "【估算，需确认】", "unknown": "【无依据，需你给值】"}
        lines = [f"# {self.name} 设计意图清单（建模前请确认）", ""]
        if self.reference_note:
            lines += [f"参考图说明：{self.reference_note}", ""]
        for it in self.items:
            lines.append(f"- [{labels[it.source]}] {it.id}: {it.text}")
            if it.kind == "hole" and "mount_normal" in it.data:
                lines.append(f"  安装面法向（模型坐标）{it.data['mount_normal']}，拟用草图 {it.data['plane']}")
        total = self.expected_hole_count()
        lines += ["", f"孔总数应为 {total} 个。", "请逐项确认；估算/无依据项请直接给出数值。"]
        return "\n".join(lines)

    def pending_items(self):
        return [it for it in self.items if it.source in NEEDS_CONFIRMATION]

    def confirm(self):
        """仅在用户明确回复确认后调用。"""
        self.user_confirmed = True

    def assert_ready(self):
        if not self.user_confirmed:
            raise IntentNotReady("设计意图清单尚未经用户确认，禁止开始建模")
        # 用户确认后，estimated 项视为已接受；unknown 必须先被替换为具体来源
        unknown = [it.id for it in self.items if it.source == "unknown"]
        if unknown:
            raise IntentNotReady(f"这些项目没有依据，需先向用户要数值: {unknown}")
        self._check_mount_normals()

    def _check_mount_normals(self):
        for it in self.items:
            if it.kind == "hole" and "mount_normal" in it.data:
                normal = it.data["mount_normal"]
                if not parallel_axes(normal, plane_axes(it.data["plane"])[2]):
                    raise IntentNotReady(f"{it.id} 安装面法向缺失、无效或与直孔草图方向不符，先复核目标面")

    # ---- 建模后 ----
    def expected_hole_count(self) -> int:
        return sum(len(it.data["centers_mm"]) for it in self.items if it.kind == "hole")

    def expected_holes(self):
        """转成 sw_review.validate_hole_positions 需要的模型坐标孔表。"""
        self._check_mount_normals()
        holes = []
        for it in self.items:
            if it.kind != "hole":
                continue
            for index, (x, y) in enumerate(it.data["centers_mm"], start=1):
                holes.append({
                    "id": f"{it.id}-{index}",
                    "diameter_mm": it.data["diameter_mm"],
                    "position_mm": list(sketch_to_model(it.data["plane"], x, y, it.data["offset_mm"])),
                    **({"mount_normal": it.data["mount_normal"]} if "mount_normal" in it.data else {}),
                })
        return holes

    def record_visual_comparison(self, reference_image, model_preview, notes: str):
        """记录已把模型渲染图与来源图并排逐项比对（孔数、筋、位置）。notes 不能为空。"""
        if not str(notes).strip():
            raise ValueError("并排比对必须写明逐项结论")
        self.visual_comparison = {"reference": str(reference_image), "preview": str(model_preview),
                                  "notes": str(notes)}

    def verify(self, measurements, position_tolerance_mm=0.1, diameter_tolerance_mm=0.05):
        """孔位逐项比对 + 孔总数相等。status 只会是 fail 或 unverified/pass_brep。

        pass_brep 只说明“B-Rep 与设计意图一致”；没有 record_visual_comparison 时
        overall 恒为 unverified，不得对外说“符合来源图”。
        """
        try:
            from .sw_review import validate_hole_positions
        except ImportError:
            from sw_review import validate_hole_positions
        expected = self.expected_holes()
        positions = validate_hole_positions(measurements, expected, position_tolerance_mm, diameter_tolerance_mm)
        actual_count = len(measurements.get("holes") or [])
        count_ok = actual_count == len(expected)
        brep_ok = positions["status"] == "pass" and count_ok
        # 筋等非孔特征本函数无法从孔表验证，必须单独做包围盒/体积检查并在并排比对中确认
        non_hole_open = [it.id for it in self.items if it.kind == "rib"]
        if not brep_ok:
            overall = "fail"
        elif self.visual_comparison is None:
            overall = "unverified"
        else:
            overall = "pass"
        return {"overall": overall, "hole_count_expected": len(expected), "hole_count_actual": actual_count,
                "hole_positions": positions,
                "ribs_need_geometry_check": non_hole_open,
                "visual_comparison_recorded": self.visual_comparison is not None}
