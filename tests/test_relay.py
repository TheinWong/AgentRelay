"""Isolated offline test suite for AgentRelay CLI (scripts/relay.py)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RELAY = ROOT / 'scripts' / 'relay.py'


def run(args, cwd, env=None, expect=0):
    merged = os.environ.copy()
    if env:
        merged.update(env)
    res = subprocess.run(args, cwd=cwd, env=merged, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert res.returncode == expect, (
        f'cmd={args} cwd={cwd} expect={expect} got={res.returncode}\n'
        f'STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}'
    )
    return res


def relay(args, cwd, env=None, expect=0):
    return run([sys.executable, '-B', str(RELAY), *args], cwd=cwd, env=env, expect=expect)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        state_env = {'AGENT_RELAY_STATE_DIR': str(tmp_path / 'shared-state')}

        # 1. Initialize a clean disposable target repo
        demo = tmp_path / 'DemoApp'
        demo.mkdir()
        run(['git', 'init', '-b', 'main'], demo)
        run(['git', 'config', 'user.email', 'test@example.com'], demo)
        run(['git', 'config', 'user.name', 'Test User'], demo)
        (demo / 'app.py').write_text('print("v1")\n', encoding='utf-8')
        (demo / 'AGENTS.md').write_text('# Existing Custom Agents Doc\n', encoding='utf-8')
        run(['git', 'add', '.'], demo)
        run(['git', 'commit', '-m', 'Initial commit'], demo)

        # 2. Test `init --dry-run` and `init --all-shims` preserving existing files
        dry = relay(['init', str(demo), '--dry-run', '--all-shims'], ROOT)
        assert 'SKIP (exists) AGENTS.md' in dry.stdout
        assert 'PLAN (create) tools/relay.py' in dry.stdout
        assert 'PLAN (create) .cursor/rules/agent-relay.mdc' in dry.stdout
        assert not (demo / 'tools' / 'relay.py').exists()

        res_init = relay(['init', str(demo), '--all-shims'], ROOT)
        assert 'CREATE        tools/relay.py' in res_init.stdout
        assert 'CREATE        GEMINI.md' in res_init.stdout
        assert 'CREATE        CLAUDE.md' in res_init.stdout
        assert 'CREATE        .cursor/rules/agent-relay.mdc' in res_init.stdout
        assert (demo / 'AGENTS.md').read_text(encoding='utf-8') == '# Existing Custom Agents Doc\n'
        assert '.agent-state/' in (demo / '.gitignore').read_text(encoding='utf-8')
        run(['git', 'add', '.'], demo)
        run(['git', 'commit', '-m', 'Bootstrap AgentRelay'], demo)

        # 3. Test `start --offline` creates sibling worktree & prevents duplicates
        start1 = relay(['start', 'antigravity', 'feature-a', '--offline'], demo)
        wt_a = tmp_path / 'DemoApp-antigravity-feature-a'
        assert wt_a.is_dir() and 'CREATED antigravity/feature-a' in start1.stdout
        relay(['start', 'antigravity', 'feature-a', '--offline'], demo, expect=1)

        start2 = relay(['start', 'codex', 'feature-b', '--offline'], demo)
        wt_b = tmp_path / 'DemoApp-codex-feature-b'
        assert wt_b.is_dir() and 'CREATED codex/feature-b' in start2.stdout

        # 4. Test file claims, conflict detection, digest check & release
        relay(['claim', 'task-1', 'app.py'], wt_a, env=state_env)
        conflict = relay(['claim', 'task-2', 'app.py'], wt_a, env=state_env, expect=2)
        assert '冲突 app.py' in conflict.stderr
        assert '未变化 app.py' in relay(['check', 'task-1'], wt_a, env=state_env).stdout
        (wt_a / 'app.py').write_text('print("v2")\n', encoding='utf-8')
        assert '有变化 app.py' in relay(['check', 'task-1'], wt_a, env=state_env).stdout
        relay(['release', 'task-1'], wt_a, env=state_env)
        assert '暂无登记' in relay(['list'], wt_a, env=state_env).stdout

        # 5. Test cross-worktree global @release lock
        relay(['claim', 'rel-a', '@release'], wt_a, env=state_env)
        blocked = relay(['claim', 'rel-b', '@release'], wt_b, env=state_env, expect=2)
        assert '冲突 @release <- rel-a' in blocked.stderr
        assert '@release (全局)' in relay(['list'], wt_b, env=state_env).stdout
        relay(['release', 'rel-a'], wt_a, env=state_env)
        relay(['claim', 'rel-b', '@release'], wt_b, env=state_env)
        relay(['release', 'rel-b'], wt_b, env=state_env)

        # 6. Test `handoff` report generation
        ho = relay(['handoff', 'feature-a'], wt_a)
        assert '# AgentRelay 接力单 · feature-a' in ho.stdout
        assert '`antigravity/feature-a`' in ho.stdout
        assert 'app.py' in ho.stdout

        # 7. Test `port`, `status`, `doctor` & `prune` (prunes clean merged wt_b, preserves dirty wt_a)
        p1 = relay(['port', 'feature-a'], demo).stdout.strip()
        p2 = relay(['port', 'feature-a'], demo).stdout.strip()
        p3 = relay(['port', 'feature-b'], demo).stdout.strip()
        assert p1 == p2 and p1.isdigit() and 3100 <= int(p1) < 4000
        assert p3.isdigit() and 3100 <= int(p3) < 4000

        dash = relay(['status'], demo, env=state_env).stdout
        assert 'AgentRelay Dashboard' in dash
        assert 'antigravity/feature-a' in dash and 'dirty' in dash
        assert 'codex/feature-b' in dash and 'Global @release lock: FREE' in dash

        doc = relay(['doctor'], demo, env=state_env)
        assert 'Worktrees (3):' in doc.stdout
        assert '.agent-state/ ignored: True' in doc.stdout

        prune_preview = relay(['prune'], demo)
        assert 'PRUNABLE' in prune_preview.stdout and str(wt_b) in prune_preview.stdout
        assert str(wt_a) not in prune_preview.stdout
        prune_apply = relay(['prune', '--apply'], demo)
        assert 'REMOVED' in prune_apply.stdout and not wt_b.exists()
        assert wt_a.exists()

        # 8. Test `report-branch`
        rep = relay(['report-branch'], ROOT, env={'GITHUB_HEAD_REF': 'codex/albums-video'})
        assert '开发者类型为 codex' in rep.stdout

    print('PASS: init, start, port, status, claim/check/release, cross-worktree @release lock, handoff, doctor, prune, report-branch')


if __name__ == '__main__':
    main()
