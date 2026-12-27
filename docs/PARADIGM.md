# AgentRelay 协作范式深度设计

本文档说明 **AgentRelay（智体接力）** 在多 AI Coding Agent（如 Codex、Antigravity、Claude Code、Cursor）混搭开发与额度接力场景下的核心设计原则、系统不变量与常见反模式。

---

## 1. 核心不变量（Invariants）

这套范式能稳定运转，依赖 5 条不可破坏的硬约束：

1. **远端 `origin/main` 是唯一真相（Single Source of Truth）**
   - 任何本地主目录都可能落后于最新合入或残留未提交草稿。
   - 新任务必须从最新核对过的 `origin/main` 分叉，只读查阅规范优先使用 `git show origin/main:...`，而不是盲信主目录磁盘上的旧文件。
2. **一任务一 Worktree + 一分支（Workspace Isolation）**
   - 禁止多个 Agent 同时在主目录写文件。
   - 分支统一按执行者声明前缀：`<agent>/<task>`（如 `codex/video-upload`、`antigravity/avatar-studio`、`claude/auth-fix`、`human/hotfix`）。前缀用于 PR 可追溯与审计，不锁死交接——A 额度耗尽时，B 可以直接接手同一分支继续提交。
3. **写操作分段授权（Gated Authority）**
   - 把软件交付拆为 4 个清晰闸门：
     1. **本地开发与验证**（默认权限，放手让 Agent 跑）
     2. **提交、推送与建 PR**（需明确授权）
     3. **CI 绿灯后合入 `main`**（需明确授权）
     4. **生产部署与发公告**（需明确授权，且走单发布者锁）
4. **CI 与 CD 职责分离（Clean CI, Trusted CD）**
   - **CI 放云端**：每次 PR 与 `main` 推送在全新干净环境里自动跑语法、单测和离线契约测试，专治“在我本机明明是好的”。
   - **CD 留可信端**：生产密钥不轻易上云；由单发布者在干净的 `main` 副本上核对线上基线、先备份再切换、切换后健康探活并保留上一版本引用用于秒级回滚。
5. **交接轻量化、结构化（Stateless Handoff）**
   - 跨对话、跨工具不共享聊天记忆。接力时绝不靠复制几千行聊天记录，而是用固定 6 段式接力单（分支/目录、目标、改动文件、已测项、未测项、下一步）在 30 秒内完成上下文重建。

---

## 2. 推荐的角色分工模型

在单人 + 多 Agent 场景中，可以按并发程度自然切换两种模式：

### 模式 A：轻并发（1~2 个互不重叠的任务）
- 每个开发 Agent 独立占一个 worktree，做到本地验证；
- 你验收满意后，直接授权该开发 Agent 走完 `PR → CI → 合并 → 单发布者部署`。

### 模式 B：重并发（3+ Agent 并行，或触及公共入口 / 认证 / 数据库底座）
- **开发 Agent（Codex / Antigravity / Claude）**：只负责各自 worktree 的编码、本地验证、提 PR 与填写交接单；
- **总控合并者（Hub / 人类自己）**：集中审阅多个 PR，排定合并顺序，解决公共文件接口对齐；
- **单一发布者（Ops）**：同一时刻只允许一个发布者持有全局发布锁，将合并并跑绿 `main` CI 的版本统一推上生产。

---

## 3. 常见反模式与避坑清单

| 反模式 | 后果 | AgentRelay 对应解法 |
| :--- | :--- | :--- |
| 两个 Agent 在同一目录直接改代码 | `git add .` 误把别人的半成品提上去，或直接覆盖彼此工作 | 强制 `relay.py start <agent> <task>` 独立 worktree；确需共用目录时用 `relay.py claim` 登记文件锁 |
| 主目录长期未同步，新 Agent 直接读主目录 `AGENTS.md` | 读到过期规则、缺少新接口约束 | 新对话先用 `git show origin/main:AGENTS.md` 只读核对最新规范 |
| 所有 Agent 都用默认端口跑本地预览 | 端口冲突，或测试脚本打到别人的预览进程上 | 使用 `relay.py port <task>` 分配确定性独立预览端口（避开默认 `3000`/`8000`），验收完只停自己启动的进程 |
| 本地测试依赖隐式配置或私人数据 | 本地通过但 GitHub Actions CI 失败 | 离线单测必须自给自足（自建临时目录、装载模拟夹具），通过 PR CI 提前拦截环境差异 |
| 额度耗尽直接另起新分支重做 | 重复劳动、改动割裂 | 运行 `relay.py handoff` 导出当前进度，让另一个 Agent 直接复用原 worktree 与分支接力 |
| 在脏工作区或未过 CI 时直接发生产 | 把未提交测试文件或故障代码带上生产 | 发布前强制 `git status --porcelain` 干净 + 核对 `main` CI 绿灯 + 全局发布锁 |
