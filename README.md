# SolidWorks 自动建模个人优化版

在 Codex 或 Claude Code 中用自然语言描述零件，技能会通过 Python 调用 SolidWorks，创建带驱动尺寸和几何约束的参数化模型。建模中断后可从检查点续建，交付前可检查草图定义、改参结果和实体几何。

本项目由 [tsy7-7](https://github.com/tsy7-7) 基于 [wzyn20051216/solidworks-automation-skill](https://github.com/wzyn20051216/solidworks-automation-skill) 整理维护，提供适配个人建模习惯的脚本和中文教程。

[下载完整安装包](https://github.com/tsy7-7/solidworks-automation-personal/releases/download/v2026.12.24.1/solidworks-automation-personal-2026.12.24.1.zip) · [安装与升级](docs/installation.zh-CN.md) · [中文教程](docs/guide.zh-CN.md) · [版本更新](#版本更新)

![SW2026综合测试零件](docs/images/all_features_isometric.png)

## 从这里开始

- **了解建模流程**　[中文教程](docs/guide.zh-CN.md) 介绍如何确认尺寸、创建特征和检查改参结果。
- **运行示例**　[综合测试零件](solidworks-automation/examples/validated-smart-dimensions/README.md) 提供建模脚本、原生模型和验证记录。
- **让 AI 使用技能**　从 [SKILL.md](solidworks-automation/SKILL.md) 查看建模步骤和验收要求。

## 我在上游基础上优化了什么

| 优化 | 当前行为 |
|---|---|
| 智能尺寸 | 显式创建驱动尺寸并安排文字位置，关闭批量自动补尺寸路径 |
| 同径圆、等长线 | 使用相等关系，共享必要的主尺寸 |
| 同轴圆 | 用同心关系约束圆心，按设计要求分别设置直径 |
| 定位与标注布局 | 用原点定位整体，孔组优先引用相关边、中心线或种子 |
| 重复结构 | 规划原生镜向、线性阵列与圆周阵列，避免逐实例重复尺寸 |
| 失败续建 | `PartJob` 记录阶段和输出路径，保留失败现场并在同一零件上续建 |
| 验收 | 分别检查草图是否完全定义、参数修改能否传递和尺寸显示是否正确，保存后重新打开复核 |

这些是个人偏好下的调整，并不表示上游其他工作流不适合其他用户。完整工具箱与持续更新仍应关注上游。

![同径种子孔的尺寸布局](docs/images/03_EqualCircles_Seed.png)

## 快速安装

准备 Windows、Python 3.10+ 和可正常使用的 SolidWorks。完整解压安装包后，在包含 `Verify-Package.ps1` 的目录中打开 PowerShell，执行以下命令。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Verify-Package.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1
```

第一条命令校验文件。第二条命令将技能复制到当前用户的 `.agents\skills\solidworks-automation`，目标目录已存在时会停止。安装器默认不下载上游代码或安装 Python 依赖。Claude Code 的安装路径、旧版升级步骤和可选的 Codex MCP 配置见[安装与升级指南](docs/installation.zh-CN.md)。

## 已验证到什么程度

- **实机样件**　2026 年 10 月 21 日的 SolidWorks 2026 综合试件包含 5 张完全定义的草图，通过了 7 项参数修改传播试验和保存重开检查。
- **离线测试**　23 个模块共 205 项测试通过。工作副本检查和原生单向阵列等新增流程仍需在 SolidWorks 中实测。详见[验证范围与复现步骤](docs/VALIDATION.md)。
- **安装器**　已验证安装预演、独立目录安装和拒绝覆盖已有目录。

本项目基于上游 1.2.0 的本地优化快照，尚未合并上游 2.0.0。部分通用圆角、切除、镜向和阵列接口仍有版本差异。样件的实测结论仅适用于当时使用的调用方式。各项功能的验证状态见 [capabilities.yaml](solidworks-automation/capabilities.yaml) 和 [SHARE-EDITION.md](solidworks-automation/SHARE-EDITION.md)。

## 版权与分发

代码和原创教程按 [MIT 许可证](LICENSE) 分发，保留上游 `Copyright (c) 2026 SolidWorks Automation Skill Contributors` 及[完整许可原文](licenses/UPSTREAM-MIT.txt)。个人修改与原创教程另行署名 `tsy7-7`。

发布包包含技能源代码、原创测试几何与教程截图，不含 SolidWorks 软件、许可文件或 Python 依赖的二进制包。详见[上游来源与改动范围](UPSTREAM.md)和[素材说明](NOTICE.md)。

## 版本更新

| 版本 | 主要变化 |
|---|---|
| [v2026.12.24.1](https://github.com/tsy7-7/solidworks-automation-personal/releases/tag/v2026.12.24.1) | 核对工作副本、安装面与单向孔阵列，逐档检查支架干涉和装拆空间。[旧脚本迁移](CHANGELOG.md#旧脚本迁移) |
| [v2026.12.15.2](https://github.com/tsy7-7/solidworks-automation-personal/releases/tag/v2026.12.15.2) | 在中文教程中补充结构检查方法、模块索引和版本回退步骤。 |
| [v2026.12.15.1](https://github.com/tsy7-7/solidworks-automation-personal/releases/tag/v2026.12.15.1) | 增加受力零件检查，覆盖板厚、孔边余量、销轴尺寸和长细比等。 |
| [v2026.12.12.1](https://github.com/tsy7-7/solidworks-automation-personal/releases/tag/v2026.12.12.1) | 建模前确认设计意图和基准面坐标，支持三视图与 3D 预览。 |
| [v2026.10.22.1](https://github.com/tsy7-7/solidworks-automation-personal/releases/tag/v2026.10.22.1) | 补齐 Windows 自动化测试依赖，修复新环境下测试无法启动的问题。 |
| [v2026.10.22](https://github.com/tsy7-7/solidworks-automation-personal/releases/tag/v2026.10.22) | 首次公开发布智能尺寸、几何约束和断点续建功能，附安装脚本、中文教程与样件。 |

[完整更新日志](CHANGELOG.md) · [所有发布版本与下载](https://github.com/tsy7-7/solidworks-automation-personal/releases)
