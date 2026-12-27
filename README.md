<div align="center">

<img src="assets/banner.jpg" alt="AgentRelay — Pass the Baton Between AI Coding Agents" width="100%" />

# AgentRelay

**Pass the baton between Codex, Antigravity, Claude Code & Cursor — zero file collisions, zero port fights, zero lost context.**

[![CI](https://github.com/TheinWong/AgentRelay/actions/workflows/ci.yml/badge.svg)](https://github.com/TheinWong/AgentRelay/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3 Stdlib](https://img.shields.io/badge/Dependencies-Zero%20(Python%203%20Stdlib)-brightgreen.svg)](scripts/relay.py)
[![Agents](https://img.shields.io/badge/Works%20With-Codex%20%7C%20Antigravity%20%7C%20Claude%20Code%20%7C%20Cursor-7c5cff.svg)](#supported-agents)

**English** · [简体中文](README.zh-CN.md)

</div>

---

## The Problem

Most solo builders and small teams no longer rely on a single AI coding agent:
- You hit your **Codex** rate limit mid-feature and want **Antigravity** or **Claude Code** to finish the exact same branch.
- You run **two or three agents in parallel** because different models excel at different work (architecture, UI verification, refactoring, backend tests).

Drop multiple agents into the same local repo without guardrails and five failures happen immediately:

| Without AgentRelay | With AgentRelay |
| :--- | :--- |
| Agent B overwrites or stages Agent A's uncommitted edits | **1 task = 1 Git worktree + 1 prefixed branch** (`codex/`, `antigravity/`, `claude/`, `cursor/`) |
| Multiple local previews fight over port `3000` / `8000` | Deterministic port allocator (`relay.py port <task>`) + own-process cleanup |
| `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`, `.cursor/rules` drift apart | **Single source of truth** on `origin/main` + conflict-free per-tool shims |
| An agent pushes directly to `main`, skips CI, or deploys half-baked code | **4-stage gated delivery**: local verify → PR + clean CI → merge → single-operator release lock |
| Quota runs out mid-task and the next agent starts blind | **10-second structured Handoff Card** (`relay.py handoff <task>`) on the exact same branch |

---

## Architecture

```mermaid
flowchart TB
    Main["GitHub origin/main (Single Source of Truth + Clean CI)"]
    Base["Main Checkout (Read-Only Base / Shared .git & venv)"]
    W1["Worktree A: codex/billing-v2\nIsolated Dir · Port 3412"]
    W2["Worktree B: antigravity/avatar-ui\nIsolated Dir · Port 3789"]
    W3["Worktree C: claude/auth-fix\nIsolated Dir · Port 3251"]
    Handoff["Structured Handoff Card\n(Quota exhausted? Relay same branch)"]

    Main --> Base
    Base -. "relay.py start" .-> W1
    Base -. "relay.py start" .-> W2
    Base -. "relay.py start" .-> W3
    W1 -- "PR + Clean CI" --> Main
    W2 -- "PR + Clean CI" --> Main
    W3 -- "PR + Clean CI" --> Main
    W1 -. "relay.py handoff" .-> Handoff
    Handoff -. "Resume in place" .-> W2
```

---

## 30-Second Quick Start (Just Hand This Repo to Your Agent)

You don't need to configure anything manually. Give your coding agent (`Codex`, `Antigravity`, `Claude Code`, or `Cursor`) the URL or local path of **AgentRelay** and send one prompt:

### 1. Bootstrap any existing project
```text
Read BOOTSTRAP.md in https://github.com/TheinWong/AgentRelay and install the AgentRelay multi-agent workflow into my repo at <YOUR_REPO_PATH> (add shims for the tools I use, run `relay.py doctor`, and stop at local verification without committing).
```

### 2. Start a parallel task safely
```text
Follow AGENTS.md and docs/COLLABORATION.md on origin/main. Create a new isolated worktree via `python3 tools/relay.py start <agent> <task>` for <FEATURE>, use `relay.py port <task>` for local preview, and stop at local verification.
```

### 3. Relay across quota limits
```text
Pick up this AgentRelay handoff directly in the existing worktree and branch. Check `git status -sb` first and continue from the remaining steps:
<paste output of `python3 tools/relay.py handoff <task>`>
```

See a full real-world relay walkthrough in [examples/handoff-example.md](examples/handoff-example.md).

---

## Zero-Dependency CLI (`scripts/relay.py`)

Pure Python 3 standard library + Git. No `pip install`, no daemon, no vendor lock-in.

```sh
# 1. Install workflow + all tool shims into a target repository (never overwrites existing files)
python3 scripts/relay.py init /path/to/your-repo --all-shims

# 2. Spin up an isolated sibling worktree & branch from latest origin/main
python3 tools/relay.py start codex billing-v2
python3 tools/relay.py start antigravity avatar-ui

# 3. Assign a deterministic, collision-free preview port per task
python3 tools/relay.py port avatar-ui
# -> 3789

# 4. Inspect every active agent, branch, dirty file count, port & global release lock
python3 tools/relay.py status
```

Example `relay.py status` dashboard output:

```text
AgentRelay Dashboard  (base: refs/remotes/origin/main @ 3ed391a)
ROLE       AGENT        BRANCH                 STATE  FILES  BEHIND  PORT  PATH
---------  -----------  ---------------------  -----  -----  ------  ----  ---------------------------------------
main-base  -            main                   clean  0      0       -     /workspace/MyApp
worktree   codex        codex/billing-v2       dirty  4      0       3412  /workspace/MyApp-codex-billing-v2
worktree   antigravity  antigravity/avatar-ui  clean  0      2       3789  /workspace/MyApp-antigravity-avatar-ui
Global @release lock: FREE
```

Additional commands built in:
- `claim <task> <files...>` / `check` / `release` / `list`: advisory SHA-256 file claims + cross-worktree global `@release` mutex (`fcntl.flock`).
- `handoff <task>`: generates a ready-to-paste Markdown Handoff Card with branch, base diff, uncommitted files, and checklist.
- `doctor`: audits worktrees, `.gitignore` hygiene, and stale release locks.
- `prune [--apply]`: safely cleans up merged, clean worktrees without touching dirty work or main.
- `report-branch`: prints the declared agent prefix in GitHub Actions PR summaries.

---

## Supported Agents

| Agent | Entrypoint File | Zero-Conflict Strategy |
| :--- | :--- | :--- |
| **Codex** | `AGENTS.md` | Canonical repository entrypoint |
| **Antigravity** | `GEMINI.md` + `skills/agent-relay/SKILL.md` | Ignored by Codex; points to `origin/main:AGENTS.md` |
| **Claude Code** | `CLAUDE.md` + `skills/agent-relay/SKILL.md` | Lightweight shim pointing to canonical rules |
| **Cursor** | `.cursor/rules/agent-relay.mdc` | Scoped rule file auto-loaded by Cursor |

---

## Why Repo + Skill Instead of an MCP Server?

- **Why not MCP?** MCP shines when connecting models to dynamic external APIs, databases, or remote services. Multi-agent repo coordination is fundamentally **Git worktrees + plain-text contracts + OS file locks**. Wrapping local Git commands in a long-running MCP server adds setup friction and client fragmentation without solving any new problem.
- **Why Repo + Built-in `SKILL.md`?**
  - **Repository-native**: travels with your Git history, works offline, and runs with zero external packages.
  - **Portable Skill included**: [skills/agent-relay/SKILL.md](skills/agent-relay/SKILL.md) follows the open `SKILL.md` convention supported across Antigravity, Codex, and Claude Code — use it per-repo or install it once globally.

---

## Repository Layout

```text
AgentRelay/
├── README.md                          # English overview (this file)
├── README.zh-CN.md                    # 简体中文完整说明
├── BOOTSTRAP.md                       # Step-by-step installation playbook for AI agents
├── scripts/relay.py                   # Zero-dependency multi-agent coordination CLI
├── skills/agent-relay/SKILL.md        # Portable cross-tool Agent Skill
├── docs/
│   ├── PARADIGM.md                    # Deep design invariants, roles & anti-patterns
│   ├── COLLABORATION.md               # Reusable daily multi-agent workflow spec
│   ├── RELEASE.md                     # Single-operator clean release & rollback protocol
│   └── HANDOFF_TEMPLATE.md            # Standard quota-relay handoff template
├── templates/
│   ├── AGENTS.md                      # Canonical entrypoint (Codex / universal)
│   ├── GEMINI.md                      # Antigravity zero-conflict shim
│   ├── CLAUDE.md                      # Claude Code zero-conflict shim
│   ├── cursor-agent-relay.mdc         # Cursor rule shim
│   └── ci.yml                         # Starter clean-runner GitHub Actions CI
├── examples/
│   └── handoff-example.md             # Real-world Codex -> Antigravity relay walkthrough
└── tests/
    └── test_relay.py                  # Full offline isolated test suite
```

## Verify Locally

```sh
python3 -B tests/test_relay.py
```

## License

[MIT](LICENSE)
