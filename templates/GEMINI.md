---
description: Antigravity 专属多 Agent 协作垫片（与 Codex 的 AGENTS.md 零冲突）
---

# 多 Agent 协作规则（Antigravity 入口）

> 仅在处理目标项目及其同级 worktree 时生效；本文件仅供 Antigravity 读取，不干扰 Codex 与 Git 仓库。

1. 严禁修改项目主目录工作区文件，保护其他 Agent 的未提交改动与本地预览。
2. 动手前先用 `git show origin/main:AGENTS.md` 和 `git show origin/main:docs/COLLABORATION.md` 只读查阅最新规范。
3. 新任务基于最新 `origin/main` 使用 `python3 tools/relay.py start antigravity <task>` 创建独立 worktree；若用户指定续跑/同主题复用旧目录，则先同步到最新 `origin/main` 后开发。
4. 本地预览使用独立端口，验收结束后及时停止自己的预览进程；离线单测须自给自足，确保云端 CI 一次通过。
5. **默认只做到本地验证，不提交、不推送、不建 PR、不合并、不部署。** 获得明确授权后再依次执行 PR → 等 CI 绿灯 → 合并 → 使用干净临时 `main` 副本发布。
