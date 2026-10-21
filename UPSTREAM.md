# 与上游的关系及可追溯范围

- 上游仓库：https://github.com/wzyn20051216/solidworks-automation-skill
- 上游许可：MIT，原版权行为 `Copyright (c) 2026 SolidWorks Automation Skill Contributors`。
- 本地基础版本：原安装目录 package.json 为1.2.0；本地优化后分享标识为 `1.2.0-local-smartdims.20261021`。
- 本GitHub整理日期：2026-10-22；维护账号：tsy7-7。

原维护目录没有Git元数据，所以无法证明这一安装快照精确对应哪个上游提交。本仓库不伪造base commit、不把代码全部标为个人原创，也不宣称是基于上游最新版本的无冲突升级。

此前对比时读取的上游main提交为 `5dd71909985ba10e3265aac64dbb9185d8276813`（package.json为2.0.0）；这个提交是比较对象，不是本仓库已合并的基线。

## 主要本地新增

原安装目录中的本地独有文件包括：

```text
references/drawing-workflow.md
references/parametric-and-resumable-modeling.md
scripts/sw_parametric.py
scripts/sw_part_job.py
tests/test_parametric_resume.py
tests/test_smart_dimension_policy.py
```

对 SKILL.md、sw_part.py、sw_session.py、sw_review.py 等文件的修改包括智能尺寸策略、完全定义验收、同文档阶段续建和审查接入。分发整理另调整了安装器、相对路径、帮助文字与文档；没有在本次开源中悄悄合并上游新功能。

## 本次发布选择

保留本地优化版技能运行所需的脚本、参考、子技能、测试、MCP与桌面后端Python模块；不包含桌面前端、壁纸、宣传图或原发布流水线。原始版权保留，代码和原创教程统一按MIT分发。

根目录MANIFEST.json提供当前运行时文件SHA-256；发布ZIP由 scripts/build_release.py 从已经提交的源代码构建，并生成源commit及ZIP哈希记录。首次提交是对已存在本地快照的公开导入，不表示该提交中的所有代码由本项目独立创作。
