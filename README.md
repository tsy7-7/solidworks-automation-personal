# SolidWorks 自动建模个人优化版

**这是基于 [wzyn20051216/solidworks-automation-skill](https://github.com/wzyn20051216/solidworks-automation-skill) 的个人习惯优化与中文使用教程，由 [tsy7-7](https://github.com/tsy7-7) 整理维护。上游作者与贡献者保留原有版权；本仓库不是从零开发的 CAD 引擎，也不是上游官方发布。**

主要调整的是草图尺寸和建模习惯：智能尺寸、相等/同心关系、局部基准、镜向/阵列复用，以及同一零件失败后继续建模。目标是让生成的模型更符合个人编辑与读图习惯。

![SW2026综合测试零件](docs/images/all_features_isometric.png)

## 从这里开始

- **先学原理和用法：** [中文教程](docs/guide.zh-CN.md)。
- **安装到自己的电脑：** [安装与配置](docs/installation.zh-CN.md)。
- **让AI读取：** [solidworks-automation/SKILL.md](solidworks-automation/SKILL.md)。
- **查看模型和测试：** [综合案例](solidworks-automation/examples/validated-smart-dimensions/README.md)。
- **了解来源和改动：** [UPSTREAM.md](UPSTREAM.md)、[NOTICE.md](NOTICE.md)、[CHANGELOG.md](CHANGELOG.md)。
- **版本与更新：** [Releases](https://github.com/tsy7-7/solidworks-automation-personal/releases) 看每个版本改了什么、该用哪个，[CHANGELOG.md](CHANGELOG.md) 看完整改动记录。

## 我在上游基础上优化了什么

| 优化 | 当前行为 |
|---|---|
| 智能尺寸 | 显式创建驱动尺寸并安排文字位置，关闭批量自动补尺寸路径 |
| 同径圆、等长线 | 使用相等关系，共享必要的主尺寸 |
| 同轴圆 | 使用同心关系；不把同心与等径混为一谈 |
| 定位与标注布局 | 原点负责必要整体定位；孔组优先引用相关边、中心线或种子 |
| 重复结构 | 规划原生镜向、线性阵列与圆周阵列，避免逐实例重复尺寸 |
| 失败续建 | PartJob记录阶段和输出路径，复用同一个零件，保留失败现场 |
| 验收 | 完全定义、参数传播与尺寸显示分别检查；保存后重新打开复核 |

这些是个人偏好下的调整，并不表示上游其他工作流不适合其他用户。完整工具箱与持续更新仍应关注上游。

![同径种子孔的尺寸布局](docs/images/03_EqualCircles_Seed.png)

## 快速安装

准备 Windows、Python 3.10+、正常安装且可使用的 SolidWorks。下载本仓库源码ZIP并完整解压，在仓库根目录执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Verify-Package.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1
```

第二条命令仅复制随仓库提供的技能到当前用户 `.agents\skills\solidworks-automation`，不下载上游代码、不自动安装Python依赖；目标已存在时拒绝覆盖。依赖、独立Python环境及可选Codex MCP设置见[安装教程](docs/installation.zh-CN.md)。文件安装不会安装SolidWorks本体，也不包含软件许可。

## 已验证到什么程度

- 2026-10-21 的SW2026综合试件：5张草图完全定义，7项实际参数修改传播试验及保存重开通过。
- 现有针对性回归：30项智能尺寸、续建与草图选择测试通过。
- 安装器已验证预演、独立目录安装和拒绝覆盖已有目录。
- 具体证据与当前仓库检查见 [docs/VALIDATION.md](docs/VALIDATION.md)。

本分支来源是上游1.2.0基础的本地优化快照，**尚未合并上游2.0.0**。部分通用圆角、切除和镜向/阵列封装仍有旧实现差异；样例采用已实测的原生调用，不能证明所有通用helper都已修好。高级能力和限制以 `capabilities.yaml` 及 [SHARE-EDITION.md](solidworks-automation/SHARE-EDITION.md) 为准。

## 版权与分发

代码和本项目原创文档以 [MIT](LICENSE) 分发。保留上游 `Copyright (c) 2026 SolidWorks Automation Skill Contributors` 及完整许可文字；个人修改与原创教程另行署名 `tsy7-7`。上游原始许可证原文另存于 [licenses/UPSTREAM-MIT.txt](licenses/UPSTREAM-MIT.txt)。

仅分发技能源代码、原创测试几何与教程截图；不包含SolidWorks软件、许可文件或Python依赖的二进制包。本次整理排除了与技能运行无关的壁纸、宣传图和桌面UI素材。请查看 [NOTICE.md](NOTICE.md) 的素材范围和来源说明。
