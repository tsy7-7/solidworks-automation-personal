# 贡献方式

这是个人绘图习惯适配分支。提交前说明实际需求、修改范围及其相对上游的关系，保留已有版权。修复通用问题时可同时关注原上游的更新，避免把本分支偏好当成所有人的要求。

针对性回归（不连接SolidWorks）：

```powershell
python -m pip install pytest "pywin32>=305" "comtypes>=1.2.0"
cd solidworks-automation
python -m pytest tests/test_smart_dimension_policy.py tests/test_parametric_resume.py tests/test_sw_part_sketch_selection.py -q
python scripts/validate_skill.py
```

新SolidWorks功能需要另附实际参数修改、重建、几何测量和保存重开证据；无CAD测试通过不能代替真机验证。不要提交账号token、个人路径、客户图纸、运行缓存或generated输出。

有意修改文件后，在仓库根目录运行 `python scripts/generate_manifest.py` 更新清单，再运行 `python scripts/validate_repository.py`。提交干净后用 `python scripts/build_release.py` 构建带源commit记录的ZIP；该脚本只在本地构建，不自动发布。
