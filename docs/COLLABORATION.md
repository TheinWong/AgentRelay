# 多 Agent 独立分支与接力协作规范

只读讨论直接回答。任何需要修改代码的任务，遵循**「一任务一分支一 Worktree」**原则；已有同主题独立目录或接力分支时直接沿用。

## 1. 启动新任务

先只读查看仓库现状：

```sh
git status -sb
git worktree list
```

使用协调脚本基于最新 `origin/main` 创建独立分支和同级目录（执行者支持 `codex`、`antigravity`、`claude`、`cursor`、`human`、`agent`）：

```sh
python3 tools/relay.py start antigravity feature-name
# 若本地离线，可追加 --offline 基于已核对的本地 origin/main 创建
```

- 任务名使用 2 至 60 位小写字母、数字、连字符或下划线，首位为字母或数字。
- **严禁直接修改主目录工作区**，保护其他 Agent 的未提交改动与本地预览。
- 新 Worktree 共享主仓库 `.git` 对象库，不复制虚拟环境、运行数据或未跟踪的配置。
- 同主题连续迭代（例如前一个 PR 已合入 `main`）时，可直接在旧目录 `git fetch origin main && git checkout -B <agent>/<new-task> origin/main` 复用目录。

## 2. 共用目录或发布预约（可选软锁）

若两个任务因特殊原因必须在同一目录操作，务必先登记所涉文件，避免互相覆盖：

```sh
python3 tools/relay.py list
python3 tools/relay.py claim my-task path/to/file_a.py path/to/file_b.js
# 修改并验证后核对文件指纹，结束时释放
python3 tools/relay.py check my-task
python3 tools/relay.py release my-task
```

- 预约发布槽位可使用特殊标记 `@release`（跨 Worktree 全局生效）：
  ```sh
  python3 tools/relay.py claim release-v1 @release
  python3 tools/relay.py release release-v1
  ```

## 3. 本地开发与验证

- **端口错峰**：使用独立端口启动本地预览/测试服务，避免占用他人默认端口；验证完毕后只停止自己启动的进程。
- **离线自洽测试**：新增自动化测试须使用临时目录与模拟数据，绝不依赖生产数据库、真实密钥或私人文件，确保在 GitHub Actions 干净环境一次通过。
- **默认边界**：未经明确授权，只做到**本地验证**，不提交、不推送、不建 PR、不合并、不部署。

## 4. 提交、PR 与合入

仅在获得明确授权后，按顺序执行（始终精确指定本次改动文件，严禁盲目 `git add .`）：

```sh
git diff -- path/to/file_a.py path/to/file_b.js
git add -- path/to/file_a.py path/to/file_b.js
git diff --cached --check
git diff --cached --stat
git commit -m "简明描述本次改动"
git push -u origin HEAD
gh pr create --base main --title "简明标题" --body "改动说明、已测项与未测项"
```

- 等待 PR 上的 GitHub Actions CI 全绿；若主干更新导致基线冲突，在自己的干净分支合并最新 `origin/main` 并复测，禁止整份覆盖或强推。
- 多人/多 Agent 同时改公共核心文件（如鉴权、路由入口、公共存储）时，由总控或人类排定合入顺序。

## 5. 跨 Agent 额度耗尽 / 换人接力

当当前 Agent 额度不足或需要切换另一款 Agent 续跑时，一键生成结构化接力单：

```sh
python3 tools/relay.py handoff my-task
```

将生成的交接单（补充已测项、未测项和下一步建议）直接发给下一个 Agent。接手者直接进入同一目录与分支，先核对 `git status -sb` 与最近提交即可无缝续写，**无需重新开分支**。

## 6. 清理已合并的旧 Worktree

当某任务 PR 已合并入 `main` 且不再需要时，随时清理对应目录：

```sh
python3 tools/relay.py prune
```
