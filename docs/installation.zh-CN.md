# SolidWorks 自动建模优化版：开始使用

从 [GitHub Releases](https://github.com/tsy7-7/solidworks-automation-personal/releases) 下载带版本号的安装 ZIP 和对应的 `.sha256` 文件。解压后保留 LICENSE。仓库版本见根目录 `release.json` 的 `release_version`，历史分发标识 `skill_distribution_id` 单独保留。

**从旧版升级**　把已有技能及自定义设置备份到客户端扫描目录以外，核对本地改动后再安装。安装器会拒绝覆盖已有目录。每个客户端只启用一份同名技能。使用旧向量阵列接口的脚本请先阅读[迁移说明](../solidworks-automation/references/complex-hole-features.md)。

## 1. 准备环境

准备 Windows、可正常打开且有有效许可的 SolidWorks、Python 3.10+；使用 Codex MCP 时还要先安装并能运行 Codex CLI。手动启动一次 SolidWorks，确认默认零件模板可用。本包不包含 SolidWorks、Python、AI客户端或Python离线依赖。

## 2. 解压和检查

先在下载目录打开 PowerShell，校验安装包。下载其他版本时同步修改文件名。

```powershell
$zip = '.\solidworks-automation-personal-2026.12.24.1.zip'
$expected = ((Get-Content -LiteralPath "$zip.sha256" -Raw) -split '\s+')[0]
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) {
    throw 'ZIP checksum mismatch'
}
```

校验通过后，完整解压 ZIP。在包含 Verify-Package.ps1 的目录中执行以下命令。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Verify-Package.ps1
```

这会逐文件校验SHA-256。包内源代码使用UTF-8；遇到旧Windows PowerShell显示中文异常，可以用支持UTF-8的编辑器阅读Markdown。

## 3. 安装到一个维护目录

最简单的文件安装，不修改客户端配置、不安装依赖：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1
```

Codex 默认安装到当前用户的 `.agents\skills\solidworks-automation`。目标已存在时停止，不覆盖、不删除；先备份和检查已有版本，或用 `-Destination 'C:\CAD\solidworks-automation'` 选择其他路径。如果已在 `.codex\skills` 中安装了旧版，请先备份并移出旧版，避免 Codex 同时发现两份同名技能。

若使用 Claude Code，可在首次安装时指定它的用户技能目录。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1 -Destination "$env:USERPROFILE\.claude\skills\solidworks-automation"
```

如果 Codex 和 Claude Code 都要使用，请从同一份发布包分别安装。修改已有版本前先检查各自的本机配置。需要交互式设计预览时，在技能使用的 Python 环境中另装 `plotly`。

若希望一次完成文件安装、依赖安装、自检和 Codex MCP 注册，可在首次安装时直接使用下面的命令。先前已经完成文件安装的用户请跳到后面的配置步骤。

```powershell
python -m venv "$env:USERPROFILE\.venvs\solidworks-skill"
$swPython = "$env:USERPROFILE\.venvs\solidworks-skill\Scripts\python.exe"
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1 -Python $swPython -InstallDependencies -RunPreflight -RegisterCodexMcp
```

`-InstallDependencies` 会用该Python安装 requirements.txt；`-RunPreflight` 检查SolidWorks和COM依赖；`-RegisterCodexMcp` 会注册本机stdio工具。已有名为solidworks的MCP配置时会停止，保留原配置。按客户端要求重新加载工具或重启客户端。

如果已完成文件安装，请直接用实际安装目录继续配置。下面以 Codex 的默认安装路径为例。若尚未创建虚拟环境，先执行上方的第一条命令。使用 Claude Code 时请替换技能路径并跳过最后一行的 Codex MCP 注册。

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
