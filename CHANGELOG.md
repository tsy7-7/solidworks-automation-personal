# 改动记录

## 2026.12.24.1 — 安装接口、工作副本和可调支架

以可调相机支架为例，安装孔沿底面法向切入，孔列沿调节方向展开。即使孔径、孔距和孔数都正确，孔也可能打在立面上。本版将安装面的法向、孔列的展开方向和实际孔轴分开核对。

| 任务 | 改动 |
|---|---|
| [修改已有零件](solidworks-automation/references/edit-target.md) | 写入前用 `PartTarget` 核对进程及启动时间、工作副本完整路径、配置、只读和未保存状态。激活后同时核对返回对象与活动文档。重建后按几何特征重新找面，匹配不完整或不唯一时停写。 |
| [核对安装孔](solidworks-automation/scripts/sw_design_intent.py) | 从指定安装面或配合件独立取得法向。建模前核对草图方向，切除后逐孔检查实际孔轴、孔径和位置。孔轴平行仍需另查开口侧。 |
| [创建原生单向阵列](solidworks-automation/references/complex-hole-features.md#单向原生线性阵列) | 从一个种子孔和一条方向线创建阵列，回读实例数、节距与翻转状态，再对照实体孔表。 |
| [检查调节和装拆](solidworks-automation/references/mount-review.md#固定与调节) | 逐档记录干涉结果和独立测量编号。缺少读数、漏测档位或重复提交同一报告时停止验收。另查螺纹啮合、工具空间、拆卸路线和线束余量。 |
| [选择工艺与减重](solidworks-automation/references/mount-review.md#受力工艺与减重) | 比较标准件、毛坯与装夹次数，在相同材料、支承和载荷条件下比较减重前后的质量与变形。 |

### 旧脚本迁移

旧 `sw_part.linear_pattern` 向 SW2026 的 10 参数接口传入了 14 个参数，新版会在写入前停止。单向等距孔列请改用 `linear_pattern_one_direction`，传入种子特征、真实方向线和以毫米为单位的 `pitch_mm`，再调用 `verify_linear_row`。[查看迁移示例](solidworks-automation/references/complex-hole-features.md#单向原生线性阵列)

在已有安装接口上创建垂直直孔时，显式传入 `mount_normal`。普通孔保留原调用方式。双向阵列和斜孔需单独核验。旧文档中批量关闭窗口的建议已移除。

### 验证与参考

205 项离线测试通过，已核对 SW2026 类型库。新封装的实际写入、连续运动和制造可行性仍待验证，能力等级保持不变。抽检若干档位无法证明全程无干涉。[查看复现步骤](docs/VALIDATION.md)

工作副本保护、装拆和减重方法参考了 [RoboMaster Mechanical Skill](https://github.com/dongnewman/RoboMaster-Mechanical-Skill/tree/7e67f2eb338d354132566a04452cb314732ca573/rm-mechanical-design)。本项目使用现有 Python 接口独立实现了相关检查，无需安装该技能。未引入赛规、队内偏好、第三方模型或外部安装脚本。

## 2026.12.15.2 — 文档补齐版本与结构规则说明

- 根 `README.md` 增加“版本与更新”入口，指向 Releases 与 CHANGELOG；此前仓库的 Releases 页面只到 2026.10.22.1，最新两个标签没有对应 Release。
- `docs/guide.zh-CN.md`：开头补各版本解决什么问题、新版包含旧版全部内容；第 7 节增加受力件的结构检查（板厚、孔边肉、销轴、长细比、内角圆角、最小特征，含两条人工项）；第 9 节模块表补 `sw_design_intent.py`、`sw_plane_map.py`、`sw_structural_rules.py`；第 10 节补版本查询与回退方式。
- 代码与规则数值未变。

## 2026.12.15.1 — 受力零件结构规则

- 新增 `scripts/sw_structural_rules.py` 与 `references/structural-design-rules.json`：板厚 ≥2.0、孔边肉 ≥0.5d、销轴实心 Φ≥2.8、长细比 >15 警告 >25 不通过、内角圆角 r≥max(0.5t,1.0)、最小特征 ≥0.8，外加两条人工项（销轴支撑方式、传力链零件数）。判定与 B-Rep 实测同模块，`measure_assembly` 只读，不保存不重建。
- 数值以灵巧手手指驱动段可用版 V3.1 为下限、整段断裂的 Finger_Restored 为对照实测；同一功能两版差别全在结构（连杆 1.2 对 2.0、孔边肉 0.56~0.88 对 1.2~1.35、空心细销、长厚比 32、无圆角小基座）。
- `SKILL.md` 写入六条硬性规则与调用方式，`references/review.md` 写明 `run_review` 不判断结构受力。
- 新增 `tests/test_sw_structural_rules.py`（22 项，无需 CAD）。B-Rep 测量已在两个实测装配体上跑通，但尚未覆盖更多模型。

## 2026.12.12.1 — 设计意图清单、基准面坐标与设计示意图

- 新增 `sw_design_intent.py`：建模前列出孔数、筋、尺寸来源（标注/数出/推导/估算/无依据），估算项未经用户确认不得建模；建模后按 B-Rep 孔轴线逐孔比对，孔总数必须相等，未与来源图并排比对前结论只能是 `unverified`。
- 新增 `sw_plane_map.py`：前视/上视/右视基准面草图坐标与模型坐标的映射表，已用 SW2026 三基准面 `Transform.ArrayData` 回读核对，附往返测试。
- 修正 `sw_hole_features.py` 中 `_entry_point_3d` 对上视、右视基准面的坐标映射错误（会导致沉头孔入口圆边找错位置）。
- 新增 `sw_templates.py::plan_angle_bracket()`：直角角码规划层（轮廓、孔所在基准面与坐标、设计意图清单）；暂不含加强筋，也不含 COM 建模调用。
- 新增 `sw_schematic.py`：无参考图时先生成带尺寸的三视图 HTML 和可旋转 3D 预览供确认（需 `plotly`）。
- 新增 `references/materials.json`（6061-T6、7075-T6、碳纤维单向/准各向同性、FR-4）、`tolerances.json`（ISO 2768 / GB/T 1804、ISO 286 常用配合）、`load-cases.json`（角码、安装板、碳纤维板典型工况模板）。数值为公开资料典型值，工程使用前须按供应商材质证明和实际工况复核。
- `review.md` 写明 `run_review()` 不检查孔位，其 pass/分数不代表符合来源图。
- 以上新增模块为纯 Python 逻辑，已有无 CAD 回归测试；尚未在 SolidWorks 中做完整建模端到端验证。

## 2026.10.22.1 — 干净环境检查配置修正

- GitHub Windows CI和贡献指南补齐测试导入所需的pywin32、comtypes依赖；测试仍使用假COM，不连接SolidWorks。
- 修正首次公开检查中仅安装pytest导致的收集失败；建模规则和运行时代码未改变。

## 2026-10-22 — 公开整理版

- 建立有明确上游归属的个人优化仓库，保留MIT许可并记录个人修改范围。
- 将飞书教程整理为GitHub可读的中文文档，使用仓库内相对图片和模型链接。
- 发布已整理的技能源码、安装脚本和原生测试案例。
- 排除壁纸、宣传素材、桌面前端及原上游发布流水线。
- 提供来源说明、针对性测试入口和从已提交源码构建分发包的脚本。

## 2026-10-21 — 个人习惯与分享版

- 显式智能尺寸、相等/同心、局部基准和标注布局验收。
- 禁止批量自动补尺寸；PartJob同一零件分阶段续建。
- SW2026综合试件完成5张草图及7项参数传播验证。
- 整理本地安装器和分享包，30项针对性无CAD回归通过。

既有工具箱和其他历史功能来源于上游，不归入本项目个人原创改动。
