# 验证范围

## v2026.12.24.1

Windows、Python 3.12，23 个模块共 **205 项离线测试通过**。下列命令在仓库根目录的 PowerShell 中执行，建议使用独立 Python 环境。

```powershell
python -m pip install "pytest>=8,<9" plotly -r .\solidworks-automation\requirements.txt -r .\solidworks-automation\requirements-pdf.txt
python scripts/validate_repository.py
python solidworks-automation/scripts/validate_skill.py
Push-Location .\solidworks-automation
try {
    $files = @(Get-ChildItem -Path 'tests/test_sw_*.py' -File | ForEach-Object { $_.FullName })
    $files += @('tests/test_smart_dimension_policy.py', 'tests/test_parametric_resume.py',
                'tests/test_mount_normal.py', 'tests/test_write_guard.py', 'tests/test_linear_row.py')
    python -B -m pytest -q -rs -p no:cacheprovider @files
} finally {
    Pop-Location
}
```

| 新增或扩展的测试 | 覆盖的失败情形 |
|---|---|
| [工作副本与面选择](../solidworks-automation/tests/test_write_guard.py) | 同名异路径、实例重启、错配置、活动文档变化、只读或未保存状态不明 |
| [安装面法向](../solidworks-automation/tests/test_mount_normal.py) | 孔心重合但方向错误、无效法向、反向等价轴、交叉候选孔 |
| [单向原生阵列](../solidworks-automation/tests/test_linear_row.py) | 选择失效、标记错误、节距单位错误、回读不一致和实体缺孔 |
| [干涉与装拆](../solidworks-automation/tests/test_sw_assembly_interference.py) | 计数缺失、明细冲突、漏测姿态、复制同一报告、工具或拆卸证据不全 |

本轮核对了 SW2026 Interop 34.0.0.5070 的接口签名。测试使用模拟 CAD 对象与几何数据，不启动 SolidWorks。未安装 Plotly 或 PyMuPDF 时部分用例会跳过，复现时请查看 pytest 末尾的跳过数。

正式交付前，在隔离副本上复核切除入口、孔深、种子引用、改参重建及保存重开。调节机构还要对照实际档位、工具进退和连续运动范围。不同采样编号只代表不同检测调用，不能证明机构已经移动。历史综合试件的实测结论仅适用于当时的试件。

## 历史样件与早期回归

2026-10-21的原分享包验证见 [原记录](SHARE-PACKAGE-VALIDATION-20261021.md)。原记录中的文件数指当时完整分享包；当前仓库排除了桌面前端和无关素材，文件数不同。

本仓库在2026-10-22发布前实际运行的检查：

- skill自带静态检查通过：142个受检Python文件、8个JSON Schema及关键文件完整性。
- 智能尺寸、同一零件续建和草图选择回归：30 passed。
- 当前仓库Python语法检查通过；关键Markdown相对资源链接检查通过。
- 个人绝对路径及常见真实凭证标记扫描未发现匹配。
- 根许可证保留上游版权，原MIT许可文字单独保留，README和NOTICE明确标明衍生关系。
- 清单已生成并核对；发布ZIP由干净提交构建，commit和ZIP SHA-256写入发布记录。SHA-256用于完整性检查，不是数字签名。

已保存的SW2026样件记录是2026-10-21完成的5张草图、7项参数传播及保存重开证据，不是本次整理后重跑所有CAD场景。当前没有新宣称圆角、钣金、配置族或全部通用helper已真机通过。
