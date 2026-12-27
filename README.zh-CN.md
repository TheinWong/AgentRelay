<div align="center">

<img src="assets/banner.jpg" alt="AgentRelay · 智体接力" width="100%" />

# AgentRelay · 智体接力

**让 Codex、Antigravity、Claude Code、Cursor 无缝并行与跨额度接力 —— 零文件冲突、零端口打架、零上下文丢失。**

[![CI](https://github.com/TheinWong/AgentRelay/actions/workflows/ci.yml/badge.svg)](https://github.com/TheinWong/AgentRelay/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3 Stdlib](https://img.shields.io/badge/Dependencies-Zero%20(Python%203%20Stdlib)-brightgreen.svg)](scripts/relay.py)
[![Agents](https://img.shields.io/badge/Works%20With-Codex%20%7C%20Antigravity%20%7C%20Claude%20Code%20%7C%20Cursor-7c5cff.svg)](#支持的-agent-与零冲突垫片)

[English](README.md) · **简体中文**

</div>

---

## 为什么需要 AgentRelay？（核心痛点）

如今很多个人开发者和小团队都会混用多款 AI 编程 Agent：
- **单一工具额度 / 速率限制不够用**：Codex 写到一半触发限流，希望立刻切给 Antigravity 或 Claude Code 在同一个分支接着干；
- **不同模型各有所长**：同时开 2~3 个 Agent 并行写不同模块（一个做后端单测，一个做前端视觉验收）。

但如果直接把多个 Agent 放进同一个本地目录干活，很快会踩中 **5 类高频事故**：

| 不用 AgentRelay（裸奔混用） | 使用 AgentRelay（智体接力） |
| :--- | :--- |
| Agent B 覆盖或误提交了 Agent A 写到一半的文件 | **一任务一 Worktree + 一规范分支**（`codex/`、`antigravity/`、`claude/`、`cursor/`） |
| 多个本地预览抢占 `3000` / `8000` 端口互相打架 | **确定性端口分配器**（`relay.py port <task>`）+ 只停自己启动的进程 |
| `AGENTS.md` / `GEMINI.md` / `CLAUDE.md` / Cursor 规则互相漂移 | 以最新 `origin/main:AGENTS.md` 为**唯一真源** + 各工具零冲突轻垫片 |
| Agent 擅自直推 `main`、跳过 CI，或多人并发部署弄花线上 | **四段式授权门禁**：本地验证 → PR 过干净 CI → 合并 → 单发布者互斥锁上线 |
| A 额度耗尽，B 接手时看不懂进度只能重来 | **10 秒生成结构化接力单**（`relay.py handoff <task>`），原分支原地续跑 |

---

## 核心架构

```mermaid
flowchart TB
    Main["GitHub origin/main（唯一真相 + 云端干净 CI）"]
    Base["主目录（只读底座 / 共享 .git 与依赖环境）"]
    W1["Worktree A: codex/billing-v2\n独立目录 · 端口 3412"]
    W2["Worktree B: antigravity/avatar-ui\n独立目录 · 端口 3789"]
    W3["Worktree C: claude/auth-fix\n独立目录 · 端口 3251"]
    Handoff["标准化接力单\n（额度耗尽？原分支无缝传棒）"]

    Main --> Base
    Base -. "relay.py start" .-> W1
    Base -. "relay.py start" .-> W2
    Base -. "relay.py start" .-> W3
    W1 -- "PR + 干净 CI" --> Main
    W2 -- "PR + 干净 CI" --> Main
    W3 -- "PR + 干净 CI" --> Main
    W1 -. "relay.py handoff" .-> Handoff
    Handoff -. "原地接力续跑" .-> W2
```

---

## 30 秒极速上手：把本仓库直接扔给你的 Agent

你不需要手工复制配置。直接把本仓库地址（或本地路径）交给 **Codex / Antigravity / Claude Code / Cursor**，发一句即可：

### 场景 1：把 AgentRelay 一键装配进你的项目
```text
请阅读 https://github.com/TheinWong/AgentRelay 中的 BOOTSTRAP.md，为我的项目【目标项目路径】装配多 Agent 协作范式（顺带装好我所用工具的垫片并运行 relay.py doctor 体检，只做到本地验证，不要擅自提交）。
```

### 场景 2：在已装配项目中开启并行新任务
```text
按最新 origin/main 的 AGENTS.md 与 docs/COLLABORATION.md 开展新任务：运行 `python3 tools/relay.py start <agent> <task>` 创建独立 worktree 开发【你的需求】，用 `relay.py port <task>` 获取独立预览端口完成本地验证，默认不提交不部署。
```

### 场景 3：A 额度耗尽，换 B 原地接力
```text
请按以下 AgentRelay 接力单直接在原分支和目录继续完成剩余步骤，先核对 git status -sb，默认做到本地验证：
【粘贴 `python3 tools/relay.py handoff <task>` 的输出】
```

完整真实感接力示范见 [examples/handoff-example.md](examples/handoff-example.md)。

---

## 零依赖协调工具（`scripts/relay.py`）

纯 Python 3 标准库 + Git 实现，无需 `pip install`，不启后台服务：

```sh
# 1. 一键装配到目标仓库（绝不覆盖已有文件，--all-shims 同步写入 Antigravity/Claude/Cursor 垫片）
python3 scripts/relay.py init /path/to/your-repo --all-shims

# 2. 基于最新 origin/main 创建独立同级 worktree 与分支
python3 tools/relay.py start codex billing-v2
python3 tools/relay.py start antigravity avatar-ui

# 3. 为任务分配确定性防冲突预览端口
python3 tools/relay.py port avatar-ui
# -> 3789

# 4. 一眼查看所有并发 Agent、分支、改动数、端口与全局发布锁状态
python3 tools/relay.py status
```

`relay.py status` 看板示例输出：

```text
AgentRelay Dashboard  (base: refs/remotes/origin/main @ 3ed391a)
ROLE       AGENT        BRANCH                 STATE  FILES  BEHIND  PORT  PATH
---------  -----------  ---------------------  -----  -----  ------  ----  ---------------------------------------
main-base  -            main                   clean  0      0       -     /workspace/MyApp
worktree   codex        codex/billing-v2       dirty  4      0       3412  /workspace/MyApp-codex-billing-v2
worktree   antigravity  antigravity/avatar-ui  clean  0      2       3789  /workspace/MyApp-antigravity-avatar-ui
Global @release lock: FREE
```

更多内置命令：
- `claim <task> <files...>` / `check` / `release` / `list`：共用目录文件 SHA-256 占坑软锁 + 跨 Worktree 全局 `@release` 发布互斥锁。
- `handoff <task>`：自动收集分支、基线、改动清单生成标准化 Markdown 接力单。
- `doctor`：一键检查 Worktree 现状、`.gitignore` 配置与残留发布锁。
- `prune [--apply]`：安全清理已合并且干净的旧 Worktree，绝不误删未提交工作。
- `report-branch`：供 GitHub Actions 报告 PR 分支声明的开发者类型。

---

## 支持的 Agent 与零冲突垫片

| 工具 | 入口文件 | 零冲突机制 |
| :--- | :--- | :--- |
| **Codex** | `AGENTS.md` | 仓库唯一规范真源入口 |
| **Antigravity** | `GEMINI.md` + `skills/agent-relay/SKILL.md` | Codex 忽略 `GEMINI.md`，自动指向 `origin/main:AGENTS.md` |
| **Claude Code** | `CLAUDE.md` + `skills/agent-relay/SKILL.md` | 轻量垫片统一指向规范真源 |
| **Cursor** | `.cursor/rules/agent-relay.mdc` | Cursor 原生规则文件，自动加载 |

---

## 为什么选择「仓库 + 内置 Skill」，而不是 MCP？

- **不做 MCP**：MCP 适合连接动态外部服务、数据库或远程 API；而多 Agent 协作本质上是 **Git Worktree + 纯文本契约 + 本机文件锁**，套一层常驻 MCP 服务只会增加安装门槛与跨工具维护成本。
- **采用「仓库 + 内置 `SKILL.md`」**：
  - 随 Git 仓库演进，离线可用、零第三方依赖；
  - 内置标准 [skills/agent-relay/SKILL.md](skills/agent-relay/SKILL.md)，同时兼容 Antigravity、Codex、Claude Code，既可按仓库即用，也可装成全局 Skill 跨项目自动生效。

---

## 本地校验本仓库

```sh
python3 -B tests/test_relay.py
```

## License

[MIT](LICENSE)
