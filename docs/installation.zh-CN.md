# SolidWorks 自动建模优化版：开始使用

本项目可按 MIT 许可证分享，保留原许可证与署名。技能分发标识 `1.2.0-local-smartdims.20261021`；GitHub整理版本 `2026.10.22`；包含完整 skill、安装脚本、原理与配置教程、实测模型和验证记录。下载本仓库的源码ZIP并完整解压，保留 LICENSE。此包是当前本地优化版快照，尚未合并GitHub 2.0.0。

## 1. 准备环境

准备 Windows、可正常打开且有有效许可的 SolidWorks、Python 3.10+；使用 Codex MCP 时还要先安装并能运行 Codex CLI。手动启动一次 SolidWorks，确认默认零件模板可用。本包不包含 SolidWorks、Python、AI客户端或Python离线依赖。

## 2. 解压和检查

将ZIP完整解压到长期保留的文件夹。在该文件夹空白处打开 PowerShell：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Verify-Package.ps1
```

这会逐文件校验SHA-256。包内源代码使用UTF-8；遇到旧Windows PowerShell显示中文异常，可以用支持UTF-8的编辑器阅读Markdown。

## 3. 安装到一个维护目录

最简单的文件安装，不修改客户端配置、不安装依赖：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1
```

默认放到当前用户的 `.agents\skills\solidworks-automation`。目标已存在时停止，不覆盖、不删除；先备份和检查已有版本，或用 `-Destination 'C:\CAD\solidworks-automation'` 选择其他路径。只保留一个启用的维护源；其他客户端需要手动指定实际SKILL.md路径时，不要再复制出互相独立的旧目录。

如需一次完成依赖安装、自检和Codex MCP注册，推荐先新建独立Python环境。下例假设已用Python3.10+：

```powershell
python -m venv "$env:USERPROFILE\.venvs\solidworks-skill"
$swPython = "$env:USERPROFILE\.venvs\solidworks-skill\Scripts\python.exe"
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1 -Python $swPython -InstallDependencies -RunPreflight -RegisterCodexMcp
```

`-InstallDependencies` 会用该Python安装 requirements.txt；`-RunPreflight` 检查SolidWorks和COM依赖；`-RegisterCodexMcp` 会注册本机stdio工具。已有名为solidworks的MCP配置时会停止，保留原配置。按客户端要求重新加载工具或重启客户端。

如果前面已完成文件安装，不要再向同一目录重复运行安装器。用实际安装目录继续配置即可：

```powershell
$skillDir = Join-Path $env:USERPROFILE '.agents\skills\solidworks-automation'
$swPython = "$env:USERPROFILE\.venvs\solidworks-skill\Scripts\python.exe"
& $swPython -m pip install -r "$skillDir\requirements.txt"
& $swPython "$skillDir\scripts\sw_preflight.py"
& $swPython "$skillDir\scripts\cad_studio.py" doctor
powershell -NoProfile -ExecutionPolicy Bypass -File "$skillDir\mcp-server\register_codex_mcp.ps1" -Python $swPython
```

## 4. 让AI读取这份skill

```text
读取我实际安装目录中的 solidworks-automation/SKILL.md，
只使用该目录配套的脚本、references和capabilities.yaml。
先做环境诊断，再按智能尺寸、相等/同心、局部定位和同一零件续建规则建模。
```

具体安装路径可从安装器输出复制。若客户端未自动发现skill，明确提供SKILL.md绝对路径。其他AI客户端的MCP设置见 skill目录的 mcp-server/README.md，并使用实际Python和server.py路径。

## 5. 学习和试用

先阅读 [原理与使用教程](guide.zh-CN.md)。已有实测模型在 `solidworks-automation/examples/validated-smart-dimensions/samples`，包括SLDPRT、STEP及关键草图截图。SLDPRT由SW2026保存，较旧版本可先查看STEP。

要在自己的电脑实际建模，先完成依赖和自检，再在解压包顶层执行：

```powershell
.\Run-Example.ps1 -Python $swPython -Validate
```

这会创建独立测试零件并进行参数传播验证，写入案例目录的 generated 文件夹。运行会操作本机SolidWorks，验证阶段会关闭并重新打开本任务模型；不得将其他模型误当作目标。失败保留现场，交给AI检查后续建。

## 6. 版本与检查范围

本包保留现有建模能力及已知限制，没有趁打包自动升级上游API。具体见skill目录 SHARE-EDITION.md。文件校验、语法检查、无CAD回归与既有真机样件记录各有范围；用户环境仍需自检，正式制造模型与工程图需要实际几何和图面复核。

安装脚本只复制随包文件；没有后台更新，不会从GitHub把当前优化版替换掉。运行时清单见 MANIFEST.json；既有分享包验证见 docs/SHARE-PACKAGE-VALIDATION-20261021.md，当前仓库验证见 docs/VALIDATION.md。
