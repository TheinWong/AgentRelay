# 项目开发与多 Agent 协作入口

在本仓库工作前，先查看本次需求、`git status -sb`、`git worktree list` 与最新 `origin/main` 规范（优先 `git show origin/main:AGENTS.md`）。

## 协作铁律
- **保护主目录**：严禁在主目录直接修改业务代码或干扰其他 Agent 的未提交改动与预览服务。
- **独立 Worktree**：新任务使用 `python3 tools/relay.py start <agent> <task>`（`codex` / `antigravity` / `claude` / `cursor` / `human`）基于最新 `origin/main` 创建独立目录与分支；同主题迭代或接力任务可直接沿用指定分支与目录。
- **环境与测试**：使用独立端口启动本地预览，验收后只停止自己的进程；离线单测必须使用临时目录与模拟数据，绝不把密钥、生产数据或临时素材提交入库。
- **四段授权边界**：默认只做到**本地验证**，交付时说明改动文件、已测项与未测项。提交、提 PR、合并 `main`、部署上线和发公告分别按用户当次明确授权执行。

按需查阅：[协作规范](docs/COLLABORATION.md) · [发布与回退](docs/RELEASE.md) · [接力单模板](docs/HANDOFF_TEMPLATE.md)
