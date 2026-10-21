# 工程图 API 参考

生成三维关联工程图前，必须先执行 [工程图生成与验收流程](drawing-workflow.md)。下列 API 示例不构成生产图交付验收。

## 创建视图

### 标准三视图

```python
drawing.Create3rdAngleViews2(partPath)  # 第三角投影法
drawing.CreateFirstAngleViews2(partPath) # 第一角投影法
```

### 自定义视图

```python
view = drawing.CreateDrawViewFromModelView3(
    ModelName,     # str: 零件/装配体路径
    ViewName,      # str: 视图方向（见下表）
    X, Y, Z        # float: 放置位置（米）
)
```

视图方向名称：
| 名称 | 说明 |
|---|---|
| `*Front` | 前视图 |
| `*Back` | 后视图 |
| `*Top` | 俯视图 |
| `*Bottom` | 仰视图 |
| `*Left` | 左视图 |
| `*Right` | 右视图 |
| `*Isometric` | 等轴测 |
| `*Trimetric` | 三等轴测 |
| `*Dimetric` | 二等轴测 |

### 设置视图比例

```python
view.ScaleRatio = (1.0, 2.0)  # 1:2 比例
view.ScaleRatio = (2.0, 1.0)  # 2:1 比例
```

## 尺寸标注

### 自动标注（模型项目）

```python
drawing.InsertModelAnnotations3(
    Option,               # swImportModelItemsSource_e，0=整个模型
    Types,                # 位掩码；32768=标记为工程图的模型尺寸
    AllViews,             # True=所有视图；False=所选视图
    DuplicateDims,        # True=消除重复；False=允许重复（注意名称歧义）
    HiddenFeatureDims,    # True=导入隐藏特征尺寸
    UsePlacementInSketch # True=沿用草图中的放置位置，不是自动排版开关
)
```

> SW2024/2026 的动态 pywin32 代理通常把 `InsertModelAnnotations3` 暴露在工程图
> `IModelDoc2` 上，而不是 `IModelDocExtension`。技能脚本会先尝试文档对象，
> 再兼容旧的 Extension 代理。`32` 是几何公差，`32768` 才是标记为工程图
> 的模型尺寸；返回 `False` 或
> 复核不到尺寸实体时不得把尺寸证据标记为已验证。
>
> 该 API 只导入模型中已经存在的 `DisplayDimension`。对没有草图尺寸的矩形
> 或只有拉伸参数的零件，先按 `parametric-and-resumable-modeling.md` 在草图内
> 建立几何关系和显式布局的智能尺寸；`sw_part.auto_dimension_sketch()` 已停用并返回 blocked。
> 不得期待工程图 API 凭空生成尺寸，也不得以自动补尺寸恢复旧路线。
>
> 能力清单将这一路径单独记录为 `drawing_dimension_insertion=verified`（SW2024/2026）。
> SW2026 SP01.1 已连续三次回读 3 个真实视图和 6 个真实尺寸实体。
> 完整工程图交付仍属于 `drawings_and_bom=pilot`，因为尺寸布局、孔槽基准定位、
> 图框、标题栏和 BOM 需要人工目视复核。还必须按新流程检查尺寸驱动/从动性质、基准关系和保存重开后的关联；旧回归没有证明这些能力。

### SW2026 尺寸文字边界证据

本机 `SolidWorks.Interop.sldworks.dll` 反射确认：

- `IAnnotation.GetPosition()` 返回注解锚点。
- `IAnnotation.GetTextFormat(index)` / `GetTextFormatCount()` 返回文字格式。
- `ITextFormat.CharHeight`、`WidthFactor`、`CharSpacingFactor` 可读取字体尺度。
- `IDisplayDimension.GetText(swDimensionTextParts_e)` 可读取用户文字片段。
- `IAnnotation` 没有尺寸文字原生 bounding-box API；不要调用或宣称存在 `GetBox()`。

`scripts/sw_drawing.py::estimate_dimension_text_box()` 因此只生成保守估算边界：

1. 以 `IAnnotation.GetPosition()` 为中心。
2. 按字符数、`CharHeight`、`WidthFactor` 和 `CharSpacingFactor` 估算未旋转文字宽高。
3. 由于 API 未给出尺寸文字角度，使用该矩形对角线构造任意旋转均可覆盖的方形包络。
4. padding 取 `max(1 mm, 0.4 * CharHeight)`；字段缺失时使用保守默认值并降低置信度。
5. `GetText(0)` 在 SW2026 可能不返回格式化后的主尺寸数值；缺失时按 8 个等宽字符保守占位。

报告必须保留以下字段，禁止把估算值冒充原生证据：

```json
{
  "box_source": "estimated",
  "box_confidence": "low | medium | unavailable",
  "box_evidence": {
    "native_bounding_box_available": false,
    "method": "annotation_position_text_format_arbitrary_rotation_envelope",
    "padding_m": 0.001,
    "orientation_assumption": "unknown_angle_conservative_square_envelope"
  }
}
```

即使全部估算边界未发现碰撞，`review_drawing_layout()` 仍返回
`review_required / DRAWING_LAYOUT_ESTIMATED_EVIDENCE_REQUIRES_VISUAL_REVIEW`。
估算边界发生相交时返回 `DRAWING_LAYOUT_ESTIMATED_COLLISION_RISK`，finding 必须为
`evidence_source=estimated`、`confirmed_collision=false`；只有原生边界证据才可使用
`DRAWING_LAYOUT_COLLISION_DETECTED` 表示确认碰撞。
非空 BMP/PDF 只能证明预览产物可用，不能自动证明尺寸没有重叠；最终必须目视复核。

更强的非 COM 方案是先用 SolidWorks 官方导出 PDF，再调用
`sw_review.inspect_pdf_text_layout()` 读取 PDF 中真实矢量文字 span 的边界。该方法能
发现可提取文字之间的实际重叠，比字符宽度估算更可靠，也不需要 OCR；但它仍不能
证明文字与尺寸线、几何线或被轮廓化字体之间无碰撞。标题栏中“第 张 + 页码”等
设计性叠放也可能产生真实边界相交，因此结果只标记重叠风险，不直接判定视觉缺陷。
缺少 PyMuPDF 时安装：

```powershell
python -m pip install -r requirements-pdf.txt
```

依赖安装在自定义目录时设置 `CADSTUDIO_PYMUPDF_PATH` 指向该目录。

因此工程图边界证据强度依次为：PDF 矢量文字边界 > COM 锚点/字体保守估算 > OCR，
最终交付仍保留一次 PDF/BMP 目视复核。

### 手动添加尺寸

工程图新增测量尺寸通常为从动尺寸，不能反向驱动三维模型。需要改值驱动时应从模型导入可驱动尺寸；按 [编辑验收](drawing-workflow.md) 检查来源和实际联动。

添加前清空选择，解析同一目标视图中的真实边/顶点/孔中心及共同基准，检查每次选择和尺寸创建返回值；不要照抄不稳定的 `Edge1@View1` 名称。实体选取和新 API 按 `api-lookup.md` 查证后执行。

## 注释与标注

```python
# 添加注释
note = drawing.InsertNote(text)

# 添加表面粗糙度符号
drawing.InsertSurfaceFinishSymbol3(...)

# 添加焊接符号
drawing.InsertWeldSymbol(...)

# 添加基准符号
drawing.InsertDatumTag2(...)
```

## BOM 表

```python
bom = drawing.InsertBomTable4(
    TemplateName,  # str: BOM 模板路径(.sldbomtbt)
    X, Y,          # float: 位置
    BomType,       # int: 1=顶层, 2=仅零件, 3=缩进
    Configuration, # str: 配置名
    TableAnchor,   # str: 锚点名
    Hidden         # bool: 是否包含隐藏组件
)
```

## 图纸操作

```python
# 获取当前图纸
sheet = drawing.GetCurrentSheet()

# 获取所有图纸名称
names = drawing.GetSheetNames()

# 激活指定图纸
drawing.ActivateSheet(sheetName)

# 添加新图纸
drawing.NewSheet4(
    Name,        # str: 图纸名称
    PaperSize,   # int: 纸张大小（6=A4, 8=A3, 9=A2, 10=A1, 11=A0）
    TemplateIn,  # int: 12=自定义
    Scale1,      # float: 比例分子
    Scale2,      # float: 比例分母
    FirstAngle,  # bool: 第一角投影法
    Template,    # str: 图纸格式路径
    W, H,        # float: 宽高
    PropertySheet, # str
    Zone_LeftMargin, Zone_RightMargin, Zone_TopMargin, Zone_BottomMargin,
    Zone_Col, Zone_Row  # int: 分区
)

# 设置图纸格式
sheet.SetTemplateName(formatPath)  # .slddrt 文件路径
```

## 导出 PDF

```python
sw = model.GetSldWorksObject()
pdf_data = sw.GetExportFileData(1)  # swExportPDFData
sheet_names = drawing.GetSheetNames()
pdf_data.SetSheets(0, sheet_names)  # 0=指定图纸

errors = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
warnings = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
model.Extension.SaveAs("output.pdf", 0, 1, pdf_data, errors, warnings)
```


## SW2026 法兰原生出图实测注意事项

- 标准视图名称会本地化；先回读模型 `GetModelViewNames()`，中文安装可能返回 `*前视`、`*左视`、`*等轴测`，不能假定 `*Front` 总能创建视图。
- `IView.Name` 只读；视图重命名使用 `SetName2` 并回读。失败后继续使用原工程图，不重新新建。
- `swDwgPaperSizes_e` 的 A3 值为 **8**，6 是 A4；以本机类型库为准。配置后还要检查 PDF 实际为 420×297 mm，模板名称和传入宽高不能代替纸张验收。
- COM SaveAs 接收字符串；`export_sheet_to_pdf` 已统一 pathlib.Path 为绝对字符串。
- 模板实际字段可能是“名称”“代号”“质量”，必须读取 Note.PropertyLinkedText 后映射源模型属性。材料未确认时不要把默认密度计算的质量当作可信结果。
- 法兰实测证明了5个模型尺寸从工程图改值后驱动实体并更新PDF、恢复原值、标注移动保存重开及标题栏联动；不以此替代其他模型的逐项验收。
