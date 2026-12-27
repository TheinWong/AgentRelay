---
name: agent-relay
description: >-
  Multi-agent Git worktree isolation, coordination, gated PR/CI delivery, and
  cross-agent quota handoff workflow (AgentRelay) for mixing Codex, Antigravity,
  Claude Code, and Cursor on the same repository without workspace collisions.
---

# AgentRelay · 多 Agent 并行与接力协作技能

当用户在同一个仓库中混用多个 AI Coding Agent（例如 Codex、Antigravity、Claude Code）并行开发，或在一个 Agent 额度耗尽后交由另一个 Agent 接力续跑时，严格遵循本流程。

## 1. 启动前只读核对（永不污染主目录）

1. 先只读检查仓库现场与最新主干规范：
   ```sh
   git status -sb
   git worktree list
   git show origin/main:AGENTS.md
   ```
2. **严禁直接修改主目录的工作区文件**，保护其他并行 Agent 的未提交改动与预览进程。

## 2. 一任务一 Worktree（或无缝接力已有分支）

- **新任务**：使用项目内的 `tools/relay.py`（或 AgentRelay 的 `scripts/relay.py`）基于最新 `origin/main` 创建独立同级 worktree：
  ```sh
  python3 tools/relay.py start <agent> <task>
  ```
- **同主题迭代 / 跨 Agent 接力**：如果用户提供了交接单（Handoff Card）或指定了已有 worktree / 分支，直接进入该目录，先核对 `git status -sb` 与最近提交再继续开发，不要重复开新分支。
- **共用目录软锁**：确需与他人共用目录时，先 `relay.py claim <task> <files...>`，结束后 `relay.py release <task>`。

## 3. 隔离验证规范

- 本地预览与端到端测试必须使用独立端口，避开他人默认端口；验收完成后**只停止自己启动的预览进程**。
- 新增自动化测试必须完全离线自洽（使用临时目录和模拟夹具），禁止依赖生产凭据、私人数据或外部网络，保证云端 CI 一次跑绿。

## 4. 四段式授权交付边界

默认**只做到本地验证为止**，交付时简明列出改动文件、已测项与未测项。以下动作须分别获得用户明确授权后再执行：
1. 提交并推送（精确 `git add -- <files>`，严禁盲目 `git add .`）→ 创建 PR；
2. 等待 GitHub Actions CI 全绿 → 合入 `main` 并等待 `main` CI 绿灯；
3. 生产发布（在独立干净的 `main` 副本执行，先预检与备份、再切换与探活，必要时使用 `@release` 全局互斥锁）。

## 5. 额度将尽时的无痛交接

当需要切换另一款 Agent 续跑时，运行：
```sh
python3 tools/relay.py handoff <task>
```
补齐已测项、未测项和下一步建议，交由用户转发给下一棒 Agent。
