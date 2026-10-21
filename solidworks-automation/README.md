# SolidWorks 自动建模：当前优化版分享包

这是保留智能尺寸、相等/同心、局部定位和同一零件续建规则的完整技能快照。

- 安装与配置：仓库根目录 `docs/installation.zh-CN.md`、`Install-Skill.ps1`。
- AI 入口：本目录 `SKILL.md`。
- 原理与使用教程：仓库根目录 `docs/guide.zh-CN.md`。
- 实测模型与重跑脚本：`examples/validated-smart-dimensions/`。
- 版本、分发调整及限制：`SHARE-EDITION.md`。
- 配套能力声明：`capabilities.yaml`；按任务阅读 references 和 subskills。

本包使用本地文件安装，不需要 Git 或 Node.js。Python依赖需要网络或预先准备的离线wheel；原生建模还需要本机SolidWorks。旧 npm 下载式安装器已改为说明入口，原项目及版权信息见仓库根目录 UPSTREAM.md 和 NOTICE.md；公开仓库的一键安装不代表本优化版。
