# 跨 Agent 任务接力单（Handoff Card）

> 当当前 Agent 额度耗尽、切换不同模型/工具，或需要由总控/人类接手审阅合并时，填写本模板（可通过 `python3 tools/relay.py handoff <task>` 自动生成骨架）。

- **任务名 / 角色**：`<task>`（上一棒：`<codex / antigravity / claude / human>`）
- **分支与工作目录**：`<branch>` · `<absolute-worktree-path>`
- **关联 PR / 基线提交**：`<PR URL 或 无>` · 基线 `<origin/main SHA>`
- **当前目标**：一句话写清本次需求与完成定义（DoD）

## 已完成改动
- `path/to/file1`：简述改动要点
- `path/to/file2`：简述改动要点

## 验证状态
- **已测通过**：
  - [ ] 离线单测 / 语法检查：`命令与结果`
  - [ ] 本地预览验证：`端口、覆盖路径与结论`
- **未测项 / 已知限制**：
  - 明确列出尚未验证的平台、依赖或场景

## 阻塞点与下一步（给下一棒 Agent）
1. 先执行 `git status -sb` 与 `git log -n 3 --oneline` 确认现场。
2. 明确下一棒要接着做的 1~3 个具体步骤。
3. **授权边界**：默认仍只做到本地验证，除非用户已明确授权提交/合并/上线。
