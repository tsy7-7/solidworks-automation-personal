---
name: solidworks-automation
description: "SolidWorks CAD 自动化技能，优先覆盖经验证的零件、孔槽、装配、工程图、导出和交付复核；所有能力等级以 capabilities.yaml 为准，未验证能力必须走人工复核。"
metadata: { "openclaw": { "homepage": "https://github.com/wzyn20051216/solidworks-automation-skill", "os": ["win32"], "requires": { "anyBins": ["python", "py"] } } }
---


# SolidWorks 自动化技能

🛑 **改已有模型先保护现场。** 先读[工作副本和目标面](references/edit-target.md)。已有零件在已保存的隔离副本上用 `PartTarget.check` 核对实例、路径、配置和未保存状态。改孔前按几何签名重新找面；用户接管、重建后找不到唯一面或保存结果不明时停写，保留现场。新零件仍用 PartJob。

**需要设计连接、支架或减重时**，按需读[装拆与工艺复核](references/mount-review.md)对应小节。可调支架用 `review_adjustable_mount` 复核每个档位和工具空间；单姿态零干涉不能证明全行程。局部改动只跟踪受影响接口和依赖，保留原有建模、参数与交付验证。

## 动手建模前的硬性步骤：设计意图清单（读图/截图/照片类任务必做）

参考图的比例通常不可信，只有**标注值**和**能数出来的特征**可靠。2060 角码因底板孔数读错（3 个读成 2 个）、两端三角筋漏建而返工，后面所有检查都是拿模型和自己的错误设计表比。因此：

1. 先用 `scripts/sw_design_intent.py` 的 `DesignIntent` 列清单：孔数与排布、筋/肋的有无与位置、各尺寸来源 `annotated/counted/derived/estimated/unknown`。
   - 🛑 已有接口上的垂直直孔，先从用户指定的安装面或配合件独立取得模型坐标法向，写入 `add_holes(..., mount_normal=法向)`。禁止从拟用草图反推。面不明确时传 `None` 停写，核实后再确认。改面后作废旧清单与目视记录。建模前 `assert_ready()` 检查草图方向，建模后 `verify()` 检查实体孔轴。仅适用标准面及其平行偏置，斜孔另核。平行不能证明开口在哪一侧，仍要对照安装面和剖视图。
2. 用 `render_checklist()` 的结果请用户确认；`estimated`/`unknown` 项（如立板高、厚、底孔位置、筋大小）必须向用户要数值或获得“按此估算”的明确同意，用户确认后才 `confirm()` 并 `assert_ready()`。**未确认不得开始建模。**
   - **只有文字需求、没有参考图时，必须先出示意图再确认。** 用 `scripts/sw_schematic.py`（需 `plotly`）：`preview_from_requirements(...)` 或 `generate_angle_bracket_schematic(plan)` + `generate_angle_bracket_3d(plan)`，输出三视图带尺寸的 HTML 和可旋转的 3D 预览，把路径和清单一起交给用户看。有参考图时也可以用它与原图并排比对。
3. 常见角码直接用 `scripts/sw_templates.py::plan_angle_bracket()` 取轮廓、孔草图所在基准面和坐标，不要现场推导。
   - **单向等距安装孔**先验一个种子孔，再按[原生线性阵列流程](references/complex-hole-features.md)调用 `sw_part.linear_pattern_one_direction` 与 `verify_linear_row`。原生定义和实体孔表分别通过才继续。禁止以逐孔循环替代原生阵列。
4. 建模后调用 `intent.verify(collect_geometry_measurements(model))`：孔位逐项比对且孔总数必须相等。**要点：`run_review` 不检查孔位；`pass`/100 分只说明文件存在、单实体、草图完全定义。** 筋等非孔特征另需包围盒/体积前后对比。
5. 交付前把模型等轴测图与用户给的原图并排，逐项核对孔数、筋、位置，再 `record_visual_comparison(...)`。未记录前对外只能说“B-Rep 与设计清单一致，未对照来源图”，不能说“符合来源图”。

## 受力零件结构规则（打印件、连杆、支架、销轴必做）

灵巧手手指驱动段复盘：同一功能，skill 生成的版本整段断裂，用户手改的版本可用。差别全在结构——连杆 1.2 mm 对 2.0 mm、孔边肉 0.56~0.88 对 1.2~1.35、空心细销、长厚比 32 的细长杆、无内圆角的小基座。**分数和“能打开”不代表结构能受力。** 数值见 [结构规则表](references/structural-design-rules.json)，以可用版为下限。

1. **受力板件厚度 ≥ 2.0 mm**；孔边肉（孔壁到最近外缘）**≥ 0.5 × 孔径**。
2. **销轴实心、Φ ≥ 2.8 mm**，交付说明写明横卧打印（轴线平行热床）。
3. **长细比**（最长尺寸 / 最小截面尺寸）> 15 警告，> 25 不通过。
4. **所有内角圆角 r ≥ max(0.5t, 1.0 mm)**，t 为拐角两侧较薄壁厚；耳片/立板根部、台阶、开窗槽口都算。配合面、销孔安装面可豁免，但须逐条写明理由；空间放不下 r1.0 的窄槽标为需人工复核，不直接判不通过。
5. **最小可成形特征 ≥ 0.8 mm**（2 × 0.4 mm 喷嘴），低于此值无法成形。
6. 两条人工项必须逐项确认后才算完成：**销轴装在主体块上或两侧支撑，不挑在细耳片上**；**传力链零件尽量合并**，并与参考设计的零件数对比。

判定与实测：

```python
from sw_structural_rules import measure_assembly, check_assembly, confirm_manual, render_report

measurements = measure_assembly(asm, include=["连杆", "支架", "销"])   # 只读，不保存不重建
report = check_assembly(measurements, reference_part_count=8)
confirm_manual(report, "pin_support", "销轴均装在主体块上")
print(render_report(report))   # status: pass / pass_with_warnings / manual_pending / fail
```

单零件用 `measure_document(model)` + `check_part(...)`。豁免尖内角传 `exempt_corners={序号: 理由}`。测量失败或测不到的量判 `warning`，不能当通过。判定逻辑有无 CAD 回归测试；B-Rep 测量本身只在 SolidWorks 里跑过两个实测装配体。

## 标准基准面坐标（禁止现场推矩阵）

草图局部坐标与模型坐标用 `scripts/sw_plane_map.py` 换算（已在 SW2026 本机读取三基准面 `Transform.ArrayData` 验证）：

| 基准面 | 草图 x → 模型 | 草图 y → 模型 | 法向 |
|---|---|---|---|
| 前视 | +X | +Y | +Z |
| 上视 | +X | **−Z** | +Y |
| 右视 | **−Z** | +Y | +X |

`sketch_to_model(plane, x, y, offset)` / `model_to_sketch(plane, point)` 有往返测试。非标准基准面或自定义平面不在此表内，必须先回读该平面的 `Transform.ArrayData`（16 元素中 [0:3]=x 轴、[3:6]=y 轴、[6:9]=法向、[9:12]=原点）再换算。

本技能所在目录是唯一维护源。将 `SKILL_DIR` / `baseDir` 解析为当前 `SKILL.md` 所在的实际安装目录，不能硬编码分享者的路径，也不能混用其他旧副本的脚本。安装、版本和实测范围见 [分享版说明](SHARE-EDITION.md)。

## 所有原生参数化建模任务的默认要求

适用于板件、轴、支架、孔槽、螺纹等所有零件，以及装配中的新建零件；不能只对某个样例启用。开始建模或修复参数化模型前读取 [参数化与续建规则](references/parametric-and-resumable-modeling.md)。

1. **尺寸必须真正驱动几何。** 创建设计约束和命名驱动尺寸，二维草图优先用 `sw_part.sketch()`（默认完全定义验收）；直接使用 COM 绘图或其他模板也必须执行同等验收。坐标参数表、自定义属性、参考尺寸、全部 Fix 都不能代替可编辑尺寸。不要仅因草图变黑就声称可编辑。
2. **每张建模草图都要回读约束状态。** 包括已被旋转/拉伸/切除/扫描吸收的草图。欠定义、过定义、无解、读取失败均不能当作完成。参考/导入/派生草图的例外要逐张说明用途及约束来源；未知状态不能豁免。退出草图只验收，禁止用 `FullyDefineSketch`、`AutoDimension2` 自动补尺寸。
3. **尺寸之间要有设计关联。** 孔径、孔距、厚度、轴长、螺距等关键参数应有稳定命名；联动尺寸用几何关系、方程或特征引用。交付前实际改关键参数、重建、检查关联特征和实体，再恢复目标值、保存重开。完全定义不等于任意改值都能成功。
4. **一个零件任务只创建一次文档。** 新建任务通过 `session.part_job(output, job_id=..., parameters=...)` 管理；主体、孔槽、螺纹、圆角等阶段在 `job.model` 中继续。阶段脚本、异常处理、调参重试禁止再次 `NewPart/NewDocument`。用户要求不同零件/独立变体时才创建新的任务和输出路径。
5. **失败保留现场并原位恢复。** 保存阶段检查点和 `.job.json`；先按完整路径查已打开文档，再打开已保存文档。已完成阶段验收后跳过；部分完成阶段必须检查现有特征并显式修复，最多两次尝试，不能盲目重放或从头重画。新建/重试后记录文档数量；不能用关闭用户文档来掩盖重复创建。
6. **只关闭本任务文档。** 不关闭原先打开的模型、装配组件，不调用 CloseAllDocuments/ExitApp 清理内存。旧模板若不满足上述规则，应先适配公共 helper，不能照搬执行。

### 草图尺寸与几何关系（建模必经）

**自选尺寸的取值习惯（毫米）**

- 外形、厚度、孔距、偏移、圆角等尺寸由 AI 自行确定时，先满足装配、间隙、强度和工艺要求，再优先选整数毫米（如 12、13）或半毫米（如 12.5）。两者都合适时优先选整数。
- 只有整数和半毫米都不合适时，才按 0.1 mm 步长选值，并说明原因。例如允许范围为 12.55～12.65 mm 时，可选 12.6 mm。若确需更细的自选尺寸，先说明依据并请用户确认。
- 用户指定值、图纸标注、标准件规格、配合尺寸和公差按原要求保留。公式或几何关系推导的尺寸保留关联和精度。图纸注明 12.53 mm 就用 12.53 mm，照片估出的 12.53 mm 则应另提合适的建议值，确认后再建模。
- 建模后回读实际驱动尺寸，逐项核对例外的来源和理由。禁止只减少显示小数位来掩盖实际取值。

1. **直接使用智能尺寸。** 不使用用户所说的“求和”命令；不把它擅自解释成禁用 Python 求和或全部设计方程。禁止以批量自动标注/完全定义命令替代智能尺寸。先规划主参数、约束关系、重复结构和文字位置，再创建尺寸。
2. **相等、同心等关系优先。** 同尺寸圆用“相等”并只保留一个种子直径；等长直线用“相等”并只保留一个主长度。同轴圆用“同心”约束圆心，不把不同孔位置的等径圆设为同心；同心不代表等径。已有阵列/镜向依赖不再叠加相等或逐实例尺寸，避免过定义。数值或坐标恰好相同不算关系。
3. **孔组按设计复用。** 对称结构用镜向/对称；等距行列用线性阵列；绕轴等分用圆周阵列。选择能表达设计的一套关系，不能每个圆单独标半径和 X/Y，也不能把坐标循环复制冒充原生阵列。非规则位置可以逐孔定位，但同规格孔径仍共用相等关系。
4. **局部定位，少量关联原点。** 原点用于主体整体定位或中心线定位；孔组优先相对相关边、中心线、种子孔定位。只让必要的整体自由度联系基准，禁止所有孔心、线端点各自到原点拉尺寸。局部基准本身必须有可靠约束。
5. **尺寸文字分层放置。** 水平尺寸在上/下，竖直尺寸在左/右；局部尺寸靠内，总体尺寸靠外，直径引线贴近种子圆的空白处。`add_driving_dimension` 必须显式传 `text_position_mm`，不允许共享默认 `(10,10)` 或原点。API 坐标与草图局部坐标不可混用，非 XY 草图先按已查证的变换换算。
6. 🛑 **完全定义、关联正确、显示清楚分别验收。** 回读草图约束与驱动参数，核对相等/同心/镜向/阵列及引用对象；实际改一个主孔径、主长度或间距验证传播，再恢复。进入每张关键草图，正视、显示尺寸、缩放到可读范围截图；发现重叠、压线或远引线先修改布局再验收。实体等轴测图不能代替草图尺寸检查。失败保留当前阶段，按剩余自由度补关系或智能尺寸，不重新启用自动标注。

## 三维到二维工程图入口

从 SLDPRT/SLDASM/STEP 生成或修复 SolidWorks 工程图时，必须先读 [工程图生成与验收流程](references/drawing-workflow.md)，再读 [API 参考](references/drawing.md)。此任务优先走 SolidWorks 原生工程图路线；仅在明确需要 AutoCAD DWG/DXF 后处理时转对应子技能。

1. 先区分模型驱动尺寸、关联从动尺寸、静态文字。真实尺寸实体不等于数值可驱动；禁止用覆盖文字、拆散线段或图片冒充可编辑尺寸。
2. 先规划 X/Y/Z 测量基准和特征组。制造检验用的基准尺寸按功能基准组织，避免无意累积公差的串标；这不要求草图的每个孔/端点都关联全局原点，也不禁止表达设计意图的孔距尺寸。按需使用关联从动尺寸，不盲目全导入。
3. 导入后逐项查源参数、配置、几何端点、重复/闭环和可见性；自动排列只改善布局。标题栏关联三维属性，项目公差不能当成通用国标。
4. 🛑 在引用已重定向的隔离副本上验证改值、模型/图面联动、恢复原值及保存重开，再逐页目视复核。缺少证据不宣称完成；保留原生模型、SLDDRW、PDF、STEP 及验收记录。

## 快速开始

### 环境要求

- Windows 系统；原生 SolidWorks 格式需要 SolidWorks，开放格式无头写入不要求安装 CAD 软件
- Python 3.10+；原生 Windows CAD 自动化另需 `pywin32` / `comtypes`
- MCP/工具化调用需要 `mcp` / `pydantic`
- 处理 GLB/GLTF/OBJ/STL 网格参考模型时，可能还需要 `trimesh` / `pygltflib` / `numpy` / `Pillow`
- 如果通过 OpenClaw 使用，确保技能目录位于 `~/.openclaw/skills/solidworks-automation/` 或 `~/.agents/skills/solidworks-automation/`

### 入口自检

所有代理在执行 SolidWorks 自动化前，先运行技能自检：

```bash
python SKILL_DIR/scripts/sw_preflight.py
```

桌面端或 CLI 执行前建议先运行环境诊断：

```powershell
python SKILL_DIR/scripts/cad_studio.py doctor
```

`capabilities.yaml` 是 Skill、MCP、队列和 UI 共用的能力唯一真源。能力等级为 `verified`、`pilot`、`reference_only` 或 `not_implemented`；后两者不得作为无人值守交付。

### 双入口与双后端

- CAD Studio 与 Skill/CLI/MCP 是平级入口，共用 Automation Job、NeutralCadDocument、Preview Manifest、Evidence Graph 和能力清单。
- 检测不到 SolidWorks/AutoCAD 时，只阻断 `SLDPRT/SLDASM/SLDDRW/DWG` 等原生格式；开放格式任务优先路由到 `headless_open_format_writing`。
- 无头写入使用 `scripts/headless_cad_writer.py`；OCCT/OCP 隔离进程真实写入 STEP、IGES、BREP、STL、OBJ、GLB，二维后端写入 DXF、SVG、PDF、PNG，并生成几何与 SHA-256 证据。
- DXF 交付会额外生成 `preview_scene`；已有 DXF 可通过 `python scripts/cad_studio.py preview-dxf --input drawing.dxf --output drawing.scene.json` 或 MCP `cadstudio_build_dxf_preview_scene` 转成受限 PreviewScene。该命令只读白名单实体并拒绝覆盖旧文件。
- OCCT 当前覆盖盒体、圆柱、布尔合并、圆柱孔切除、直纹/受限平滑 Loft、直线/单圆弧 Sweep、闭壳 Knit 和开放面 Thicken；复杂路径、自交偏置或缺少 OCP 运行时时保持 `blocked`。禁止通过改扩展名或空文件伪造支持。
- `delivery-preview` 只允许显示当前任务真实产物；固定样例必须标记 `demo-showcase` 与 `isDemo: true`，不得进入交付判断。

规则：

1. 检测到缺少 `comtypes` / `win32com` / `pythoncom` 时，向用户弹出友好确认：
   `检测到当前 Python 环境缺少 comtypes / win32com 库，是否授权 AI 自动为您配置本地环境？[Y/N]`
2. 用户输入 `Y` / `yes` 后，代理可在本地 shell 中自动执行 `python -m pip install "pywin32>=305" "comtypes>=1.2.0"` 补齐依赖；用户拒绝时停止并给出手动安装命令。
3. 检测不到 SolidWorks 安装或 COM 注册时，停止原生 SolidWorks 操作；若原生格式并非必需且 `fallbackPolicy=allow_open_formats`，继续执行无头开放格式后端，不要把整个任务误标为失败。

### Python 依赖提醒

按任务最小化安装依赖，不要在普通零件建模时强制安装网格转换库：

```powershell
# 核心 SolidWorks COM 自动化依赖
python -m pip install -r SKILL_DIR\requirements.txt

# 仅在需要 GLB/GLTF/OBJ/STL 网格检查、缩放或转换时安装
python -m pip install -r SKILL_DIR\requirements-mesh.txt
```

执行涉及 GLB/GLTF/FBX/BLEND 转 OBJ/STL 的任务前，先用 `importlib.util.find_spec()` 检查
`trimesh`、`pygltflib`、`PIL` 是否可用；缺失时先提示用户需要安装哪些库和用途，再安装或给出手动命令。

### 连接 SolidWorks

```python
import sys; sys.path.insert(0, r"SKILL_DIR/scripts")
from sw_connect import mm
from sw_part import sketch, sketch_circle, extrude_boss
from sw_parametric import add_driving_dimension, inspect_parametric_sketches
from sw_session import SolidWorksSession

session = SolidWorksSession()
job = session.part_job(r"C:\temp\cylinder.sldprt", job_id="cylinder",
                       parameters={"diameter_mm": 50, "height_mm": 50})
model = job.model

def build_body(model):
    with sketch(model, "Front Plane") as sketch_name:
        circle = sketch_circle(model, 0, 0, mm(25))
        # Explicitly constrain the center to the origin; coordinates alone
        # do not prove coincidence. See the parametric modeling reference.
        center = circle.GetCenterPoint2()
        model.ClearSelection2(True)
        if not center.Select4(False, None):
            raise RuntimeError("Cannot select circle center")
        from sw_connect import create_empty_dispatch_variant
        if not any(model.Extension.SelectByID2(n, "EXTSKETCHPOINT", 0, 0, 0,
                   True, 0, create_empty_dispatch_variant(), 0)
                   for n in ("Point1@Origin", "点1@原点")):
            raise RuntimeError("Cannot select origin")
        model.SketchAddConstraints("sgCOINCIDENT")
        model.ClearSelection2(True)
        add_driving_dimension(model, [circle], "Diameter", 50,
                              kind="diameter", text_position_mm=(35, 30, 0))
    feature = extrude_boss(model, sketch_name, mm(50))
    if feature is None:
        raise RuntimeError("Cylinder extrusion failed")
    feature.Name = "CylinderBody"

def valid_body(model):
    return (model.FeatureByName("CylinderBody") is not None
            and inspect_parametric_sketches(model)["status"] == "pass")

job.stage("body", build_body, validate=valid_body)
# Before delivery: edit/rebuild/restore key parameters, inspect geometry, save/reopen.
session.export(model, r"C:\temp\cylinder.step")
```

> 将 `SKILL_DIR` 替换为此技能的实际安装路径。

## 核心工作流

根据用户需求选择对应模块：

| 需求 | 脚本 | 参考文档 |
|---|---|---|
| 入口自检与依赖补齐 | `scripts/sw_preflight.py` | `references/troubleshooting.md` |
| 无 CAD 开放格式写入 | `scripts/headless_cad_writer.py`、`scripts/cad_studio.py write-open-format` | `capabilities.yaml`、公共 CAD Core Schema |
| 高级能力/类型库探测 | `scripts/sw_capability_probe.py` | `references/complex-mechanical-routing.md` |
| 多模型宏生成防护 | `scripts/sw_macro_guard.py` | `references/openclaw.md` |
| 友好会话 API | `scripts/sw_session.py` | - |
| 连接与文档管理 | `scripts/sw_connect.py` | - |
| 外观与材质 | `scripts/sw_appearance.py` | `references/appearance.md` |
| 零件建模（草图+特征） | `scripts/sw_part.py` | `references/part-modeling.md` |
| 驱动尺寸、完全定义、同一文档续建 | `scripts/sw_parametric.py`、`scripts/sw_part_job.py` | `references/parametric-and-resumable-modeling.md` |
| 盲孔/沉孔/沉头孔/半圆端槽与孔位验收 | `scripts/sw_hole_features.py`、`scripts/sw_review.py` | `references/complex-hole-features.md`、`references/review.md` |
| 自然语言到参数化设计计划 / VibeCAD | `subskills/solidworks-vibecad/scripts/plan_from_brief.py` | `subskills/solidworks-vibecad/SKILL.md`、`subskills/solidworks-vibecad/README.md` |
| 多圆角/倒角 CNC 机加工件 | `subskills/solidworks-fillet-chamfer-cnc/scripts/create_cnc_mount_template.py` | `subskills/solidworks-fillet-chamfer-cnc/SKILL.md`、`subskills/solidworks-fillet-chamfer-cnc/references/cnc-fillet-chamfer-lessons.md` |
| 螺丝孔/螺纹孔、攻丝底孔 | `subskills/solidworks-threaded-holes/scripts/create_threaded_hole_template.py` | `subskills/solidworks-threaded-holes/SKILL.md`、`subskills/solidworks-threaded-holes/references/threaded-hole-lessons.md` |
| AutoCAD DWG/DXF 二维绘图、线稿转 CAD、批量改图 | `subskills/autocad-automation/scripts/acad_draw.py`、`subskills/autocad-automation/scripts/acad_review.py` | `subskills/autocad-automation/SKILL.md`、`subskills/autocad-automation/references/troubleshooting.md` |
| 装配体操作、齿轮/铰链/可拖动运动配合 | `scripts/sw_assembly.py` | `references/assembly.md` |
| Motion Study 运动算例、旋转马达与结果审计 | `scripts/sw_motion.py` | `references/motion-study.md`、`references/complex-mechanical-routing.md` |
| 工程图出图 | `scripts/sw_drawing.py` | `references/drawing.md` |
| 文件导出 | `scripts/sw_export.py` | `references/export.md` |
| 参数修改与自定义属性 | `scripts/sw_document_data.py` | `references/advanced.md` |
| 装配 BOM CSV 与 Pack and Go | `scripts/sw_delivery.py` | `references/export.md` |
| OBJ/STL 高还原网格参考导入 | `scripts/sw_import_mesh_reference.py` | `references/mesh-reference-import.md` |
| 结果自审查 | `scripts/sw_review.py` | `references/review.md` |
| 语义实体引用 | `scripts/sw_entity_reference.py` | 逐步替代 Face1/Edge1 和屏幕坐标 |
| DFM 制造风险复核 | `scripts/dfm_review.py`、`scripts/dfm_profiles.py`、`scripts/cad_studio.py check-dfm` | 供应商 profile、B-Rep 证据、机加工、钣金、激光切割和 3D 打印的结构化规则检查 |
| Routing 中性复核与前置 | `scripts/routing_review.py`、`scripts/cad_studio.py check-routing`、`scripts/cad_studio.py routing-preflight` | 端点、分段、长度、弯曲半径、碰撞/间隙、支撑、Routing BOM；原生写入必须等加载项/许可证证据 |
| FEA 前置、输入与受限求解 | `scripts/fea_analysis.py`、`scripts/fea_convergence.py`、`scripts/cad_studio.py fea-preflight/prepare-fea/run-fea/run-fea-convergence` | CalculiX 2.23 已验证线性/非线性静力、塑性、面接触、最终步 COPEN/CPRESS/CSLIP 与线性/非线性网格收敛；全部仍需工程复核 |
| 复杂曲面与模具 | `scripts/advanced_geometry.py`、`scripts/advanced_geometry_ocp.py`、`scripts/advanced_surface_ocp.py`、`scripts/cad_studio.py review-advanced-geometry/create-ocp-loft/create-ocp-surface` | 直纹/平滑 Loft、受限 Sweep/Knit/Thicken 可写并重开 B-Rep；G1/G2 和曲率半径只返回离散采样证据 |
| 本地 MCP Server | `mcp-server/server.py` | `mcp-server/README.md`、`references/mcp-server.md` |
| MCP 协议验证 | `scripts/validate_mcp.py` | `mcp-server/README.md` |
| 未封装 API 查证 | - | `references/api-lookup.md` |
| OpenClaw 控制 SolidWorks | - | `references/openclaw.md` |
| 钣金/焊件/仿真/属性 | - | `references/advanced.md` |
| 企业 Agent / 本地优先与云 RAG | `apps/desktop/cad_workbench/knowledge_retrieval.py` | `references/enterprise-agent-rag.md` |
| Codex/Claude/Gemini/OpenCode Provider Adapter | `apps/desktop/cad_workbench/agent_providers.py` | `references/agent-provider-architecture.md` |
| 综合机械工程 DAG 自动编排 | `apps/desktop/cad_workbench/engineering_orchestrator.py` | `references/complex-mechanical-routing.md` |
| 常见错误排查 | - | `references/troubleshooting.md` |

Pack and Go 在 SW2026 SP01.1 的基础两零件装配上已连续三次通过原生回归：`SavePackAndGo()` 实际输出装配体和两个零件，状态码均为 0，未使用暂存回退。部分版本的 `GetDocumentNames()` 仍可能在保存前只枚举顶层文件；不要用 `AddExternalDocuments` 补装配体原生零件，应先执行原生保存，再审计实际落盘依赖。若落盘仍缺依赖，`scripts/sw_delivery.py::pack_and_go()` 默认按 `GetDependencies2` 生成带 manifest 和 SHA-256 的 `pilot` 暂存包；需要严格原生语义时使用 `fallback_policy="blocked"`。外部引用、Toolbox、配置和工程图仍必须人工复核，因此总能力保持 `pilot`。

## OpenClaw 协作方式

1. 先确认 SolidWorks 版本、界面语言、输入文件路径、输出路径，以及目标操作（建模 / 装配 / 出图 / 导出）。
2. 优先复用 `{baseDir}/scripts` 下已有模块，不要重复手写 COM 连接逻辑。
3. 在 OpenClaw 的 `exec` / `shell` 能力中执行短小、一次性的 Python 脚本，最小导入集如下：

```python
import sys
sys.path.insert(0, r"{baseDir}/scripts")
from sw_connect import connect_solidworks, mm, deg, new_document
```

4. 执行后检查返回对象是否为 `None`、保存/导出是否成功、输出文件是否落盘。
5. 生成或修改模型后必须做结果自审查：导出至少一个等轴测预览图，必要时导出前/俯/右视图，并通过截图或 BMP 目视检查几何是否符合用户意图。
6. 如果需要更完整的 OpenClaw 工作流、提示词示例和排障建议，再读取 `references/openclaw.md`。

## 使用流程

1. 先根据 `preferredBackend`、`requiredOutputs`、`nativeFormatRequired` 和 `fallbackPolicy` 判定后端；不要先假定必须有 SolidWorks。
2. 需要原生 SolidWorks 格式时运行 `sw_preflight.py`；缺依赖则请求用户授权自动安装，缺 SolidWorks 则只阻断原生阶段。
3. 不需要原生格式或允许开放格式回退时，运行 `python scripts/cad_studio.py write-open-format --input model.cadstudio.json --out-dir output`。
4. 需要制造性快速复核时，运行 `python scripts/cad_studio.py check-dfm --input model.cadstudio.json --output output/dfm_report.json --process machining`；支持 `--profile supplier.json` 和 `--brep-evidence brep.json`。报告缺少材料、壁厚、K 因子、割缝、成型空间或要求的 B-Rep 证据时返回 `blocked`，规则通过也必须人工复核。
5. 原生 SolidWorks 路线优先用 `SolidWorksSession()` 管理连接、打开、新建、保存、导出；需要底层控制时再组合 `sw_connect.py`、`sw_part.py` 等函数。
6. 当用户需求偏自然语言、参数不完整或需要“行业知识库 + 提示词模板 + 参数化设计计划”时，先读取 `subskills/solidworks-vibecad/SKILL.md`，生成 `design_plan.json` 和执行摘要。
7. 圆角/倒角很多的 CNC 件、安装座、连接块、支架，先读取 `subskills/solidworks-fillet-chamfer-cnc/SKILL.md`，按“基础体 -> 外轮廓圆角/倒角 -> 孔槽切除 -> 孔口倒角 -> 审查”的稳定顺序执行。
8. 螺丝孔、螺纹孔、攻牙孔、M3/M4/M5/M6/M8 盲孔或通孔任务，先读取 `subskills/solidworks-threaded-holes/SKILL.md`；默认按“攻丝底孔 -> 尝试 Thread/CosmeticThread -> 可见 3D 螺旋线兜底 -> 孔口倒角 -> 属性和审查”的稳定路线执行。
9. 普通盲孔、通孔、圆柱沉孔、锥形沉头孔、半圆端槽或孔阵列任务，读取 `references/complex-hole-features.md` 并优先调用 `scripts/sw_hole_features.py`；创建参数证据必须再与 `collect_geometry_measurements()`、`validate_hole_positions()` 和剖视图交叉复核。
10. SolidWorks 三维模型生成原生工程图按上方“工程图入口”执行。其他 CAD、机械图纸、工程图、3D 打印外壳、开孔图、DWG、DXF、二维图纸、线稿转 CAD、批量改 DWG 或 AutoCAD 原生预览任务，先读取 `subskills/autocad-automation/SKILL.md`。机械/3D 打印开孔交付必须按可制造图纸处理：所有孔、槽、接口、水口、螺丝孔和螺丝柱同时给出规格、数量和定位尺寸；图面拥挤时用孔表/槽表，不得用长引线替代关键尺寸。普通“照图画 CAD”只保留原图矢量化线条，最终审查必须确认没有手工猜测的外围轮廓、五官辅助线、Logo 几何、水波线、替代文字或图内审查说明。
11. 当用户要求真实产品“原版外观”“1:1 复刻”“不像概念版”，先读取 `references/mesh-reference-import.md`：公开网格/蓝图参考优先，不要在低保真手搓底稿上反复精修；需要导入 OBJ/STL 时优先用 `scripts/sw_import_mesh_reference.py`。
12. 如果必须由大模型生成 VBA 宏，先使用 `sw_macro_guard.py` 做模型分流、代码校验、重试和本地模板兜底。
13. 使用 `session.export()` 或 `sw_export.py` 保存/导出文件。
14. 使用 `sw_review.py` 导出预览图并自审查；如果有 GUI/桌面截图能力，打开 SolidWorks 视图截图复核。
15. 遇到钣金、焊件、复杂曲面、模具、Routing、Simulation/FEA、复杂 Motion 或配置族任务，先运行 `sw_capability_probe.py` 并读取 `references/complex-mechanical-routing.md`；Routing 使用 `routing-preflight/check-routing`，FEA 使用 `fea-preflight/prepare-fea/run-fea/run-fea-convergence`，复杂曲面使用 `review-advanced-geometry/create-ocp-loft/create-ocp-surface`。FEA 和高级曲面求解通过仍为 `review_required`。
16. 需要企业/项目机械知识时读取 `references/enterprise-agent-rag.md`；默认只用本地知识，云 RAG 必须显式启用、声明 `external_network` 并完成人工审批。
17. 当一个需求同时跨越零件、孔槽/圆角、装配 Mate、Motion、工程图/BOM 和多格式交付中的两个以上工程域时，调用 `apps/desktop/cad_workbench/engineering_orchestrator.py` 生成阶段 DAG。必须按依赖串行执行关键 CAD 写操作，每阶段独立保存产物和验收证据；局部修改只重规划受影响阶段及其后继，禁止把整项工程塞进一条超长 Prompt 后一次性宣称完成。

### 机械图纸默认底线

以后凡是本技能参与 CAD/机械结构/3D 打印项目，都默认执行这些底线：

1. 不把“看得懂的示意图”当成“能制造的工程图”。只要涉及开孔、开槽、接口、装配孔或打印外壳，必须补齐外形尺寸、壁厚/底厚、孔槽规格和定位尺寸。
2. 用户要求“中国常用格式”“国标风格”“严格规范”时，必须采用国内机械制图习惯：规范图幅/图框/标题栏、仿宋中文、分层线型、中心线/虚线、真实标注实体和技术要求。
3. 长引线只能做局部说明，不能替代孔槽规格及基于统一基准的定位尺寸；不得跨视图、压孔、压中心线、压尺寸文字或侵入标题栏。
4. 密集孔槽必须优先用孔表、槽表或孔槽明细表，表内写清部位、规格、数量和定位；表格不能成为逃避定位尺寸的借口。
5. 交付前必须目视复核预览图，发现漏标、重叠、压线或标题栏侵入时先返工再汇报。

### 高还原外观/公开网格参考模型

当用户要求汽车、消费电子、雕塑等真实对象外观高还原时，先区分“视觉参考模型”和“工程可制造参数模型”：

1. 若用户要“像原版”，优先索取或查找公开 3D 模型/多视图蓝图，并记录来源、作者、许可证和下载日期；不要声称生成的是官方 Class-A 或扫描级模型。
2. `.glb/.gltf/.fbx/.blend` 先转换为 `.obj/.stl`；OBJ 优先保留材质，STL 作为无材质兜底。
3. 导入前用包围盒确认坐标轴和尺度，再按真实公称尺寸缩放。
4. 如果需要 Python 转换/缩放，先确认 `requirements-mesh.txt` 中的可选依赖可用；缺失时说明用途并提示安装。
5. OBJ/STL 导入 SolidWorks 时用 `sw_import_mesh_reference.py`；关键写法是 `LoadFile4(path, "r", create_empty_dispatch_variant(), errors)`，不要用 `OpenDoc6()` 或把 `None` 传给 `LoadFile4()`。
6. 结果审查必须看四视图和关键识别特征；“预览非空白”不能替代“像用户指定对象”。
7. 若用户后续要工程可编辑结构，应基于网格参考分件逆向重建，并明确说明网格导入件不是参数化实体。

### 多色外观要求

当模型包含车身、玻璃、灯组、轮胎、轮毂或其他多种颜色时：

1. 读取 `references/appearance.md`，统一使用 `sw_appearance.py`，禁止把普通 Python `list` 直接传给 COM 材质属性。
2. 源零件先设置文档级颜色；装配体中需要覆盖时再用组件级颜色。
3. 每次设置后调用 `verify_appearance()` 或 `apply_component_palette()` 回读 RGB；只检查 setter 返回值不算通过。
4. 保存与截图前调用 `model.ClearSelection2(True)`；`sw_review.save_preview()` 已内置该清理。
5. 目视确认至少三种预期颜色真实可见；“预览非空白”不能替代颜色检查。
6. 外观异常时先运行 `tests/solidworks_appearance_regression.py`，再重建用户模型。

### MCP Server 使用

当用户要求“让 SolidWorks 支持 MCP”“接入 Codex/Claude Desktop 工具调用”“不要每次生成一大段 Python 脚本”时：

1. 读取 `mcp-server/README.md`。
2. 若用户要求自动配置 MCP，优先运行多客户端注册器：`powershell -ExecutionPolicy Bypass -File mcp-server/register_all_ai_mcp.ps1 -InstallDependencies`；它会尝试注册 Codex、Claude Code、Claude Desktop、Cursor、Windsurf。
3. 使用本地 `stdio` MCP server：`python mcp-server/server.py`。
4. 无 CAD 开放格式写入优先调用 `cadstudio_write_open_format`；DFM、Routing、FEA 和复杂几何分别调用 `cadstudio_check_dfm`、`cadstudio_check_routing`、`cadstudio_routing_preflight`、`cadstudio_fea_preflight`、`cadstudio_prepare_fea`、`cadstudio_run_fea`、`cadstudio_run_fea_convergence`、`cadstudio_review_advanced_geometry`、`cadstudio_create_ocp_loft`、`cadstudio_create_ocp_surface`；SolidWorks 原生操作再调用白名单 `solidworks_*` 工具。
5. 不要暴露任意 Python/VBA 执行工具；新增 MCP 工具时应复用 `scripts/sw_*.py` 中已验证封装。
6. SolidWorks COM 操作必须串行执行；MCP server 内部已使用全局锁降低桌面会话冲突。
7. 基准 demo 使用 `examples/08_mini_fan_motion_assembly.py`；它验证自动建模、装配、Mate 和 Motion Study，不承诺圆角/倒角外观完美。

### 运动装配体要求

当用户要求“能动起来”“在 SolidWorks 里拖动”“铰链”“齿轮联动”“真实机械配合”时：

1. 先读取 `references/assembly.md` 的运动型装配工作流；如果用户明确要求 Motion Study / 运动算例 / 马达，再读取 `references/motion-study.md`。
2. 优先复用 `sw_assembly.py` 中的 `resolve_component()`、`get_assembly_entity()`、`find_largest_cylinder_face()`、`add_mate5_checked()`、`add_concentric_mate_by_cylinders()`、`add_gear_mate_by_cylinders()`。
3. 旋转件用同心 Mate 且 `lock_rotation=False`，不要用三基准面把轴、齿轮、上盖完全锁死。
4. 齿轮传动用真实 Gear Mate，不用脚本假动画冒充机械配合。
5. 创建后用 `collect_mate_feature_summary()` 或特征树遍历验证 MateGroup 下存在 `MateConcentric`、`MateGearDim` 等真实 Mate 特征。
6. 需要真实运动算例时，优先复用 `sw_motion.create_motion_study()`、`add_constant_speed_rotary_motor_by_cylinders()`、`calculate_and_play()` 创建 Motion Study 和马达。
7. 计算后调用 `sw_motion.validate_motion_studies()` 或 MCP `solidworks_validate_motion_study`，检查类型、时长、马达数量、结果存在性和 `results_out_of_date=False`；只看到时间轴、动画或 `Calculate=True` 不算验收通过。
8. 需要演示动画时可以额外脚本驱动组件位姿或 Mate Controller，但必须说明动画演示不等同于交互自由度；最终以 SolidWorks 中可拖动为准。

## GPT / Kimi / Claude 多模型策略

当代理需要让大模型生成 VBA 宏时，必须通过 `scripts/sw_macro_guard.py`：

1. **模型分流**：GPT 系列使用原有简洁提示词；Kimi / Claude / 未知模型自动加载强格式约束 Prompt，强制只输出 VBA 源码。
2. **本地模板兜底**：模型输出失败或解析失败时，不直接报错；按用户关键词（如“立方体”“圆柱”“拉伸”“草图”）选择内置 VBA 模板继续执行。
3. **输出校验**：执行前检查 `SldWorks`、`ModelDoc2`、`Sub`、`End Sub`，通过后才允许交给 SolidWorks；不通过则重试。
4. **超时/重试**：单次模型请求建议 `30s` 超时；解析失败自动重试 `1~2` 次，重试 Prompt 追加更强格式指令。

示例：

```python
from sw_macro_guard import build_prompt, fallback_macro_for_request, validate_vba_macro

prompt = build_prompt("画一个 50mm 圆柱", model_name="claude")
macro = fallback_macro_for_request("画一个 50mm 圆柱")
result = validate_vba_macro(macro)
assert result.ok, result.issues
```

## 未封装 API 规则

当任务需要调用 `scripts/` 中尚未封装的 SolidWorks API 时：

1. 先读取 `references/api-lookup.md`，再查询 SolidWorks 官方 API 文档，或本地 SolidWorks SDK / 参考资料，确认方法签名、参数含义、枚举值、返回值和版本差异。
2. 禁止凭记忆猜接口；尤其是长参数 COM 方法、`VARIANT` / by-ref 参数、枚举值、选择标记和 `SaveAs` 类接口。
3. 写代码时保留最小可运行脚本，并对每一步返回值做 `None` / `False` 检查。
4. 实现后必须真实运行，保存或导出目标文件，并使用 `sw_review.py` 生成预览图与审查报告。
5. 新发现的坑、错误码、兼容写法或稳定封装，要补充到 `references/troubleshooting.md` 或对应模块参考文档；常用逻辑再沉淀进 `scripts/`。

## 结果自审查

每次生成、修改、导入或导出 CAD 后都要做自审查，除非用户明确说不需要：

1. 检查 COM 返回值、特征对象、保存/导出返回值和输出文件大小。
2. 调用 `model.ForceRebuild3(False)`、`model.ViewZoomtofit2()` 刷新模型。
3. 用 `scripts/sw_review.py` 的 `run_review()` 导出 `isometric/front/top/right` 预览图并写入 `*_review_report.json`。
4. 读取报告里的 `evaluation.status`、`evaluation.issues`、`checks` 和预览图；通过截图或导出的 BMP 检查：主体是否存在、比例/方位是否合理、关键部件是否缺失、是否明显重叠或悬空、文件名和输出路径是否正确。
5. 若发现问题，先修脚本并重新生成，再汇报；不要只报告“保存成功”。

示例：

```python
from sw_review import run_review

model.ForceRebuild3(False)
report, report_path = run_review(
    model,
    r"C:\temp\review",
    basename="car",
    expected_outputs=[r"C:\temp\car.sldprt", r"C:\temp\car.step"],
)
print(report_path)
print(report["evaluation"])
```

## 关键注意事项

- **单位**：API 统一使用**米**。用 `mm(50)` 转换 50mm 为 0.05m，用 `deg(90)` 转换角度
- **版本**：使用 `SldWorks.Application` 自动连接，兼容所有版本
- **选择**：能拿到 COM 对象时优先用对象级 `Select2()`；基准面可用 `SelectByID2("PLANE")`，草图不要只依赖 `SelectByID2("SKETCH")`
- **草图**：推荐用 `with sketch(model, "Front Plane") as sketch_name:` 自动进入/退出草图；`sw_part.py` 会缓存草图对象引用，避免 SW2024 中文版按名称选择草图失败
- **添加组件**：装配体优先用 `sw_assembly.add_component()`；SW2024 中文版下 `AddComponent4` 可能返回 `None`，封装会用 `AddComponent5`、静默打开零件、重新激活装配体后重试
- **外观**：对颜色要求高的模型优先拆成多零件装配体；材质数组必须用 `SAFEARRAY(double)` 编组，并回读 RGB 验证
- **VARIANT**：by-ref 参数必须用 `VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)` 包装
- **基准面名称**：`start_sketch()` 会自动兼容英文版 "Front/Top/Right Plane" 与中文版 "前视/上视/右视基准面"
- **草图坐标**：基于草图平面的局部坐标系，单位为米
- **运动装配**：先解析组件再选 Mate 实体；`GetCorresponding()` 用于把零件内面/特征映射到装配体上下文；同心 Mate 默认不锁旋转
- **Motion Study**：`swmotionstudy.tlb` 需加载；pywin32 下 `CreateMotionStudy` / `Activate` / `Calculate` 可能表现为属性，优先用 `sw_motion.motion_member()` 兼容
