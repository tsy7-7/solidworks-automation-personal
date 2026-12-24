# SolidWorks 自动建模个人优化版

**这是基于 [wzyn20051216/solidworks-automation-skill](https://github.com/wzyn20051216/solidworks-automation-skill) 的个人习惯优化与中文使用教程，由 [tsy7-7](https://github.com/tsy7-7) 整理维护。上游作者与贡献者保留原有版权；本仓库不是从零开发的 CAD 引擎，也不是上游官方发布。**

通过 Python 操作 SolidWorks，创建带驱动尺寸、几何关系和原生特征的零件。任务中断后可以从检查点续建，交付时分别核对草图定义、改参传播和实体几何。

[下载 v2026.12.24.1 安装包](https://github.com/tsy7-7/solidworks-automation-personal/releases/download/v2026.12.24.1/solidworks-automation-personal-2026.12.24.1.zip) · [安装与升级](docs/installation.zh-CN.md) · [更新日志](CHANGELOG.md) · [验证范围](docs/VALIDATION.md)

## v2026.12.24.1 改进了什么

以可调相机支架为例。它的安装孔沿底面法向切入，孔列沿调节方向展开。这两个方向要分开核对。即使孔径、孔距和孔数都正确，孔也可能打在立面上。

| 任务 | 新版怎么处理 |
|---|---|
| [改已有零件](solidworks-automation/references/edit-target.md) | 写入前核对工作进程、完整路径、配置和未保存状态。重建后按几何特征重新找面，遇到歧义就停写 |
| [核对安装孔](solidworks-automation/scripts/sw_design_intent.py) | 先从指定安装面或配合件取得独立法向。建模前核对草图方向，切除后逐孔检查实际孔轴、孔径和位置 |
| [创建原生单向阵列](solidworks-automation/references/complex-hole-features.md) | 从一个种子孔和一条方向线创建阵列，回读实例数、节距与翻转状态，再对照实体孔表 |
| [检查调节和装拆](solidworks-automation/references/mount-review.md) | 逐档记录干涉结果。缺少读数、漏测档位、重复提交同一报告都会阻止通过。另查螺纹啮合、工具空间、拆卸路线和线束余量 |
| 选择工艺与减重 | 先比较标准件、毛坯与装夹次数，再按同一材料、支承和载荷比较减重前后的质量与变形 |

**升级提示**　自编脚本如果使用 `sw_part.linear_pattern`，请按[迁移示例](solidworks-automation/references/complex-hole-features.md)改用 `linear_pattern_one_direction`，传入真实方向线、种子特征和以毫米为单位的节距。旧向量入口会在写入前停止。已有接口直孔需显式提供 `mount_normal`。

**验证范围**　205 项本地离线回归通过，新增调用已对照 SW2026 类型库。新封装仍需在实际 SolidWorks 中复核。孔轴平行不能单独证明开口侧正确，档位抽检也不能证明连续运动无干涉。

本版的工作副本保护、装拆和减重方法参考了 [RoboMaster Mechanical Skill](https://github.com/dongnewman/RoboMaster-Mechanical-Skill/tree/7e67f2eb338d354132566a04452cb314732ca573/rm-mechanical-design)。本项目独立实现了对应检查，不依赖该技能或赛事资料。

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

准备 Windows、Python 3.10+、正常安装且可使用的 SolidWorks。下载上方的发布包并完整解压，在仓库根目录执行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Verify-Package.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install-Skill.ps1
```

第二条命令仅复制随仓库提供的技能到当前用户 `.agents\skills\solidworks-automation`，不下载上游代码、不自动安装Python依赖；目标已存在时拒绝覆盖。依赖、独立Python环境及可选Codex MCP设置见[安装教程](docs/installation.zh-CN.md)。文件安装不会安装SolidWorks本体，也不包含软件许可。

## 已验证到什么程度

- 2026-10-21 的SW2026综合试件：5张草图完全定义，7项实际参数修改传播试验及保存重开通过。
- v2026.12.24.1 的 23 个测试模块共 205 项离线回归通过。复现命令与限制见 [验证记录](docs/VALIDATION.md)。
- 安装器已验证预演、独立目录安装和拒绝覆盖已有目录。
- 具体证据与当前仓库检查见 [docs/VALIDATION.md](docs/VALIDATION.md)。

本分支来源是上游1.2.0基础的本地优化快照，**尚未合并上游2.0.0**。部分通用圆角、切除和镜向/阵列封装仍有旧实现差异；样例采用已实测的原生调用，不能证明所有通用helper都已修好。高级能力和限制以 `capabilities.yaml` 及 [SHARE-EDITION.md](solidworks-automation/SHARE-EDITION.md) 为准。

## 版权与分发

代码和本项目原创文档以 [MIT](LICENSE) 分发。保留上游 `Copyright (c) 2026 SolidWorks Automation Skill Contributors` 及完整许可文字；个人修改与原创教程另行署名 `tsy7-7`。上游原始许可证原文另存于 [licenses/UPSTREAM-MIT.txt](licenses/UPSTREAM-MIT.txt)。

仅分发技能源代码、原创测试几何与教程截图；不包含SolidWorks软件、许可文件或Python依赖的二进制包。本次整理排除了与技能运行无关的壁纸、宣传图和桌面UI素材。请查看 [NOTICE.md](NOTICE.md) 的素材范围和来源说明。
