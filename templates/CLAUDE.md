# 多 Agent 协作规则（Claude Code 入口）

本项目的唯一规范真源为最新 `origin/main` 分支中的 `AGENTS.md` 与 `docs/COLLABORATION.md`。

1. 动手前先运行 `git show origin/main:AGENTS.md` 只读核对最新规范，严禁修改主目录未提交改动。
2. 新任务通过 `python3 tools/relay.py start claude <task>` 创建独立 worktree 与分支；额度接力时直接沿用交接单指定的分支与目录。
3. 本地预览请错峰使用独立端口，新增测试确保离线可运行。
4. 默认只做到本地验证；提交、提 PR、合并与上线均须等待用户明确授权。
