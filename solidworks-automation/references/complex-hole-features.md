# 复杂孔槽自动化

## 支持范围

`scripts/sw_hole_features.py` 使用草图和切除特征创建以下结构：

- 定深盲孔。
- 完全贯穿孔。
- 通孔 + 圆柱沉孔的两级复合孔。
- 通孔 + 指定包含角的锥形沉头孔。
- 两端为半圆的直槽，支持贯穿或定深。
- 按显式坐标创建的孔阵列。

该模块不调用 `HoleWizard5`。Hole Wizard 的长参数和版本差异没有完成官方签名与真实版本验证前，禁止凭记忆拼接参数。

## 单位与基准

- 所有输入长度使用米，建议由 `sw_connect.mm()` 转换。
- `center`、`start`、`end` 是目标草图平面的局部二维坐标。
- 默认基准面是 `Front Plane`，中文版由 `sw_part.start_sketch()` 自动兼容。
- 创建参数证据同时输出米和毫米字段，但毫米字段只用于报告，不回传 COM。

## 示例

```python
from sw_connect import mm
from sw_hole_features import (
    create_blind_hole,
    create_counterbore_hole,
    create_countersink_hole,
    create_semicircular_slot,
)

blind = create_blind_hole(model, (mm(20), mm(20)), mm(8), mm(10), name="H1_盲孔")
counterbore = create_counterbore_hole(
    model,
    (mm(50), mm(20)),
    hole_diameter=mm(6),
    counterbore_diameter=mm(12),
    counterbore_depth=mm(4),
    name="H2_沉孔",
)
countersink = create_countersink_hole(
    model,
    (mm(80), mm(20)),
    hole_diameter=mm(5),
    countersink_diameter=mm(10),
    included_angle_deg=90,
    name="H3_沉头",
)
slot = create_semicircular_slot(
    model,
    (mm(30), mm(50)),
    (mm(60), mm(50)),
    width=mm(10),
    depth=0,
    name="S1_半圆端槽",
)
```

## 验收证据

创建函数返回的是参数证据，不是几何验收结论。交付前必须继续执行：

1. `sw_review.collect_geometry_measurements()` 读取 B-Rep 圆柱面。
2. `sw_review.validate_hole_positions()` 验证孔径和孔轴线位置。
3. 对盲孔深度、沉孔深度和沉头角度回读特征参数，或用剖视图人工复核。
4. 半圆槽端部圆柱面必须进入 `slot_arc_candidates`，不能被计入圆孔数量。
5. 复合孔应在 `compound_holes` 中出现同轴多直径孔段。

推荐每个孔至少记录：孔型、规格、数量、基准边定位、中心距、深度/贯穿状态、尺寸公差和证据来源。

## 已知限制

- 锥形沉头使用通孔入口圆边的角度/距离倒角。入口边按圆心、半径和基准面位置筛选，不依赖临时边线名称；倒角后仍必须查看剖视图确认入口方向。
- B-Rep 单独不能可靠区分盲孔和通孔；必须与创建参数或特征定义回读交叉验证。
- `create_hole_pattern` 只适合独立孔，不会产生原生阵列。旧 `linear_pattern` 的向量接口无法提供真实方向引用，已在选择前阻断。

## 单向原生线性阵列

适用于**一个直孔种子**的等距安装孔行。先确认接口面、数量（含种子）、节距和行进方向，别把阵列展开方向当成孔轴。用 `intent.add_holes(..., mount_normal=normal)` 按种子到末孔顺序列全，法向取自配合件或已确认安装面；另列出零件的其余孔组。对已确认意图执行 `intent.assert_ready()`。先只切种子，查实体圆柱面、入口侧和草图定义，保存阶段检查点。

下例在独占的、已保存的工作副本上运行。先按[工作副本要求](edit-target.md)建立 target。direction 是本件当前方向线对象，seed 是该种子切除特征。根据线的实际起终点在模型中的方向和预期位移决定 reverse。输入节距单位 mm。切换面或重建后重新取得对象。

```python
from sw_part import linear_pattern_one_direction, verify_linear_row
from sw_review import collect_geometry_measurements

opts = dict(count=confirmed_count, pitch_mm=confirmed_pitch_mm, reverse=flip)
model = session.checked_part(target)
def current_part():
    return session.checked_part(target, own_changes=True)

feature = linear_pattern_one_direction(seed, direction, check_target=current_part, **opts)
evidence = verify_linear_row(feature, intent, collect_geometry_measurements(current_part()),
                             group=group_id, **opts)
```

回读原生 LPattern、实例数、节距和翻转状态；核对特征错误、种子归属、孔径和整件孔位。任何一步失败，检查已生成的特征并原位修复，不重复切除。方向线选择标记 1，种子特征标记 4。保存重开后重取特征再验。仍需看剖视图确认孔入口、深度和保留槽，未作来源图对照时 `unverified` 不能改成已交付。

SW2026 Interop 34.0.0.5070 的 FeatureLinearPattern3 只有 10 个参数。旧接口错误地传入 14 个。新路径沿用[综合试件](../examples/validated-smart-dimensions/build_test.py)的 22 参数 FeatureLinearPattern5，第二方向仅一例、占位间距 0.01 m。新封装只通过离线接口模拟，原生真机及版本差异仍需复核。多种子、双方向、不等距与斜孔不套用此流程。
