# AgentRelay Bootstrap Guide (给 AI Agent 的一键装配剧本)

> **如果你是一名 AI Coding Agent（Codex / Antigravity / Claude Code / Cursor），且用户把本仓库交给并要求为某个目标项目启用多 Agent 协作范式，请严格按以下步骤执行。**

## 第 0 步：先只读探查，绝不破坏现场

1. 确认目标项目仓库路径 `TARGET_REPO`（必须是包含 `.git` 的 Git 仓库）。
2. 在 `TARGET_REPO` 运行只读检查：
   ```sh
   git -C "$TARGET_REPO" status -sb
   git -C "$TARGET_REPO" worktree list
   ```
3. **保护原则**：如果 `TARGET_REPO` 主目录存在未提交改动，**绝对不要**覆盖、重置或清空这些文件。你可以把装配改动放到基于最新 `origin/main` 新建的独立 worktree 中完成。

## 第 1 步：一键安装或手工拷贝范式骨架

本仓库自带安装命令，支持 `--dry-run` 预检，且**默认绝不覆盖目标仓库已存在的同名文件**：

```sh
# 1. 先预览将写入哪些文件（只读）
python3 scripts/relay.py init "$TARGET_REPO" --dry-run

# 2. 写入缺失的协作脚本、文档、模板和 CI（跳过已存在文件；可用 --all-shims 同时写入各工具垫片）
python3 scripts/relay.py init "$TARGET_REPO" --all-shims
```

默认会装配以下文件（已有文件会被安全保留并提示你手工合并）：
- `tools/relay.py`（从本仓库 `scripts/relay.py` 复制的零依赖协调 CLI）
- `AGENTS.md`（统一开发与协作入口）
- `docs/COLLABORATION.md`（独立分支、文件锁、预览端口与接力规范）
- `docs/RELEASE.md`（单发布者与干净副本发布规范）
- `docs/HANDOFF_TEMPLATE.md`（跨 Agent 交接单模板）
- `.github/workflows/ci.yml`（干净环境 CI 骨架，请替换为目标项目真实测试命令）

## 第 2 步：按用户使用的工具配置零冲突入口垫片

| 用户使用的工具 | 推荐配置方式 | 冲突风险 |
| :--- | :--- | :--- |
| **Codex / 通用 Agent** | 直接读取项目内 `AGENTS.md` | 零冲突（标准入口） |
| **Antigravity** | 复制 `templates/GEMINI.md` 到工作区根目录（若工作区在仓库外层父目录则放父目录，不进 Git） | 零冲突（Codex 不读 `GEMINI.md`） |
| **Claude Code** | 复制 `templates/CLAUDE.md` 到项目根或工作区根 | 零冲突（指向同一份 `AGENTS.md`） |
| **Cursor** | 复制 `templates/cursor-agent-relay.mdc` 到 `.cursor/rules/agent-relay.mdc` | 零冲突（Cursor 原生规则文件） |
| **全局 Skill 复用（可选）** | 将 `skills/agent-relay/` 安装到对应工具的 skills 目录 | 跨多个仓库自动生效 |

## 第 3 步：适配目标项目细节（只改必要占位符）

1. 检查 `.gitignore`，确保忽略本地运行态与协调锁目录：
   ```gitignore
   .agent-state/
   ```
2. 根据目标项目的真实技术栈（Python / Node / Go / Rust 等），替换 `AGENTS.md` 与 `.github/workflows/ci.yml` 中的：
   - 本地虚拟环境 / 解释器路径；
   - 默认预览端口与错峰端口段；
   - 离线自动化测试命令（确保 CI 不依赖生产密钥或私人数据）。

## 第 4 步：自检与交付边界

1. 在目标仓库运行环境体检与看板预览：
   ```sh
   python3 tools/relay.py doctor
   python3 tools/relay.py status
   ```
2. 向用户简明汇报：
   - 新增或更新了哪些文件、跳过了哪些已有文件；
   - `doctor` 体检结果与测试结果；
   - **默认停止在本地验证阶段，未经用户明确授权不提交、不推送、不建 PR、不部署。**
