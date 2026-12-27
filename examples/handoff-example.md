# Real-World Relay Example: Codex → Antigravity Handoff

**Scenario**: A solo developer asks **Codex** to implement a profile avatar system with backend star unlocks and frontend live preview. Codex finishes the backend API and unit tests, then hits its rate limit before browser E2E verification.

Instead of starting over, Codex runs:

```sh
python3 tools/relay.py handoff avatar-studio
```

And hands this card to **Antigravity**:

---

```markdown
# AgentRelay 接力单 · avatar-studio

- **上一棒执行者**：`codex`
- **分支与当前提交**：`codex/avatar-studio` (`8a4f21c`) · 基线 `refs/remotes/origin/main` (`1b9e04a`)
- **工作目录**：`/workspace/MyApp-codex-avatar-studio`
- **生成时间**：2026-04-12 15:20:10

## 当前工作区状态
## codex/avatar-studio
 M web/profile.js
 M web/profile.css

## 已提交差异（相对基线）
 api/avatar.py          | 168 ++++++++++++++++++++++++++++++++++++
 tests/test_avatar.py   | 112 ++++++++++++++++++++++++
 2 files changed, 280 insertions(+)

## 未提交差异
 web/profile.css | 42 +++++++++
 web/profile.js  | 95 +++++++++++++++++++

## 已测项
- [x] 离线单测：`pytest tests/test_avatar.py`（14 passed，含老存档迁移与防重复扣费）
- [x] 语法检查：`node --check web/profile.js` 通过

## 未测项与下一步（给下一棒 Agent）
1. 进入 `/workspace/MyApp-codex-avatar-studio` 执行 `git status -sb` 确认未提交的 `profile.js/css` 改动。
2. 通过 `python3 tools/relay.py port avatar-studio` 获取独立预览端口（如 `3789`）启动本地服务。
3. 使用浏览器在桌面（1280px）和手机（390px）视口验证试穿、解锁扣费与刷新持久化，确认零横向溢出与零 JS 报错。
4. 默认只做到本地验证；等用户确认后再提交并创建 PR。
```

---

**What happens next**:
1. **Antigravity** opens the exact same worktree `/workspace/MyApp-codex-avatar-studio` — zero re-cloning, zero lost edits.
2. It starts the preview server on port `3789` (leaving port `3000` untouched for any other agent).
3. It fixes one mobile CSS overflow, verifies both desktop and mobile viewports, stops its own preview server, and reports back to the user.
4. Once approved, it opens a single clean PR containing both Codex's backend commit and Antigravity's frontend polish, waits for GitHub Actions CI green, and hands off for release.
