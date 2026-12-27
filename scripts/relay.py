#!/usr/bin/env python3
"""AgentRelay: zero-dependency multi-agent Git worktree, claim, lock & handoff CLI.

Supports Codex, Antigravity, Claude Code, Cursor and human collaborators working
in parallel or relaying tasks across quota limits on the same repository.
"""
import argparse
from contextlib import contextmanager, nullcontext
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

AGENTS = ('codex', 'antigravity', 'claude', 'cursor', 'human', 'agent')
SPECIAL = {'@preview', '@release'}
TASK_RE = re.compile(r'^[a-z0-9][a-z0-9_-]{1,59}$')


def git(cwd, *args, check=True):
    res = subprocess.run(['git', *args], cwd=cwd, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and res.returncode != 0:
        msg = (res.stderr or res.stdout).strip() or f'git {" ".join(args)} failed'
        raise ValueError(msg)
    return res


def repo_root(start=None):
    cwd = Path(start or os.getcwd()).resolve()
    res = git(cwd, 'rev-parse', '--show-toplevel')
    return Path(res.stdout.strip()).resolve()


def common_git_dir(root):
    res = git(root, 'rev-parse', '--git-common-dir')
    raw = Path(res.stdout.strip())
    return raw if raw.is_absolute() else (root / raw).resolve()


def shared_state_dir(root):
    # Share @release lock across all worktrees and clones of the same local repository.
    override = os.environ.get('AGENT_RELAY_STATE_DIR')
    base = Path(override).expanduser() if override else Path.home() / '.local' / 'state' / 'agent-relay'
    key = hashlib.sha256(str(common_git_dir(root)).encode()).hexdigest()[:16]
    return base / key


def save_json(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def normalize_target(root, state_dir, raw):
    if raw in SPECIAL:
        return raw
    path = (root / raw).resolve()
    if root not in path.parents or state_dir in path.parents or path == state_dir or path.is_dir():
        raise ValueError('请输入仓库内的具体文件路径，或使用 @preview / @release')
    return path.relative_to(root).as_posix()


def file_digest(root, name):
    if name in SPECIAL:
        return 'MARKER'
    p = root / name
    if not p.exists():
        return 'MISSING'
    if not p.is_file() or p.resolve() != p:
        raise ValueError('文件类型或符号链接状态异常，请人工核对: ' + name)
    h = hashlib.sha256()
    with p.open('rb') as src:
        for chunk in iter(lambda: src.read(131072), b''):
            h.update(chunk)
    return h.hexdigest()


@contextmanager
def release_lock(shared, root, task):
    shared.mkdir(mode=0o700, parents=True, exist_ok=True)
    if shared.is_symlink():
        raise ValueError('发布锁目录不能是符号链接')
    with (shared / 'release.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('另一发布操作正在进行，请稍后重试。') from None
        res_file = shared / 'reservation.json'
        current = json.loads(res_file.read_text(encoding='utf-8')) if res_file.exists() else None
        if current and (current.get('root') != str(root) or current.get('task') != task):
            raise SystemExit(f"发布槽位已被占用: {current.get('task')} ({current.get('root')})")
        yield res_file


def default_base_ref(root):
    for ref in ('refs/remotes/origin/main', 'refs/heads/main', 'HEAD'):
        if git(root, 'rev-parse', '--verify', ref, check=False).returncode == 0:
            return ref
    return 'HEAD'


def cmd_start(args):
    root = repo_root()
    branch = f'{args.agent}/{args.task}'
    repo_name = common_git_dir(root).parent.name
    parent_dir = common_git_dir(root).parent.parent
    target = parent_dir / f'{repo_name}-{args.agent}-{args.task}'
    if target.exists() or target.is_symlink():
        raise ValueError(f'目标目录已存在，请沿用原任务或更换任务名: {target}')
    if git(root, 'show-ref', '--verify', f'refs/heads/{branch}', check=False).returncode == 0:
        raise ValueError(f'本地分支已存在: {branch}')

    base_ref = args.base
    if not args.offline and not base_ref:
        has_origin = git(root, 'remote', 'get-url', 'origin', check=False).returncode == 0
        if has_origin:
            fetch = git(root, 'fetch', '--no-tags', '--no-write-fetch-head',
                        '--no-recurse-submodules', 'origin',
                        'refs/heads/main:refs/remotes/origin/main', check=False)
            if fetch.returncode != 0:
                raise ValueError('无法同步 origin/main（如处于离线环境请加 --offline）：\n' + fetch.stderr.strip())
            base_ref = 'refs/remotes/origin/main'
    base_ref = base_ref or default_base_ref(root)
    git(root, 'worktree', 'add', '--no-track', '-b', branch, str(target), base_ref)
    print(f'CREATED {branch} {target}')
    return 0


def cmd_coord(args):
    root = repo_root()
    state = root / '.agent-state'
    state.mkdir(mode=0o700, exist_ok=True)
    if state.is_symlink():
        raise ValueError('.agent-state 不能是符号链接')
    shared = shared_state_dir(root)
    with (state / 'coord.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        registry = state / 'claims.json'
        data = json.loads(registry.read_text(encoding='utf-8')) if registry.exists() else {}
        res_file = shared / 'reservation.json'
        shared_res = json.loads(res_file.read_text(encoding='utf-8')) if res_file.exists() else None
        if shared_res and '@release' not in data:
            data['@release'] = shared_res

        if args.op == 'list':
            if not data:
                print('暂无登记')
                return 0
            for name, entry in sorted(data.items()):
                scope = ' (全局)' if 'root' in entry else ''
                print(f"{entry['task']}  {entry['since']}  {name}{scope}")
            return 0

        task = args.task
        if args.op == 'claim':
            names = sorted(set(normalize_target(root, state, f) for f in args.files))
            taken = [n for n in names if n in data and
                     (data[n]['task'] != task or data[n].get('root', str(root)) != str(root))]
            if taken:
                for n in taken:
                    print(f"冲突 {n} <- {data[n]['task']}", file=sys.stderr)
                return 2
            changes_release = '@release' in names
            with release_lock(shared, root, task) if changes_release else nullcontext() as rf:
                for name in names:
                    if name not in data:
                        entry = dict(task=task, since=time.strftime('%Y-%m-%d %H:%M:%S'),
                                     base=file_digest(root, name))
                        if name == '@release':
                            entry['root'] = str(root)
                            save_json(rf, entry)
                        data[name] = entry
                local_only = {k: v for k, v in data.items() if 'root' not in v}
                save_json(registry, local_only)
            for name in names:
                print('已登记', task, name)
            return 0

        owned = sorted(n for n, v in data.items()
                       if v['task'] == task and v.get('root', str(root)) == str(root))
        if not owned:
            print('无登记', task, file=sys.stderr)
            return 1

        if args.op == 'check':
            for name in owned:
                base = data[name]['base']
                cur = file_digest(root, name)
                print('未变化' if base == cur else '有变化', name)
            return 0

        if args.op == 'release':
            changes_release = '@release' in owned
            with release_lock(shared, root, task) if changes_release else nullcontext() as rf:
                if changes_release and rf and rf.exists():
                    rf.unlink()
                local_only = {k: v for k, v in data.items() if 'root' not in v and k not in owned}
                save_json(registry, local_only)
            print('已释放', task, len(owned))
            return 0
    return 0


def cmd_handoff(args):
    root = repo_root()
    branch = git(root, 'branch', '--show-current').stdout.strip() or '(detached)'
    head = git(root, 'rev-parse', '--short', 'HEAD').stdout.strip()
    base = default_base_ref(root)
    base_sha = git(root, 'rev-parse', '--short', base).stdout.strip()
    status_out = git(root, 'status', '-sb').stdout.strip()
    committed = git(root, 'diff', '--stat', f'{base}...HEAD', check=False).stdout.strip()
    uncommitted = git(root, 'diff', '--stat', check=False).stdout.strip()
    sender = args.sender or (branch.split('/', 1)[0] if '/' in branch else 'agent')

    lines = [
        f'# AgentRelay 接力单 · {args.task}',
        '',
        f'- **上一棒执行者**：`{sender}`',
        f'- **分支与当前提交**：`{branch}` (`{head}`) · 基线 `{base}` (`{base_sha}`)',
        f'- **工作目录**：`{root}`',
        f'- **生成时间**：{time.strftime("%Y-%m-%d %H:%M:%S")}',
        '',
        '## 当前工作区状态',
        '```text',
        status_out or '(clean)',
        '```',
        '',
        '## 已提交差异（相对基线）',
        '```text',
        committed or '(暂无相对基线的已提交差异)',
        '```',
    ]
    if uncommitted:
        lines += ['', '## 未提交差异', '```text', uncommitted, '```']
    lines += [
        '',
        '## 已测项（请补充）',
        '- [ ] 离线自动化测试：',
        '- [ ] 本地预览验证：',
        '',
        '## 未测项与下一步（给下一棒 Agent）',
        '1. 进入上述目录并执行 `git status -sb` 确认现场。',
        '2. 【填写剩余待完成步骤】',
        '3. 默认只做到本地验证，未经用户明确授权不提交/不合并/不部署。',
    ]
    report = '\n'.join(lines) + '\n'
    if args.out:
        out_path = Path(args.out)
        out_path.write_text(report, encoding='utf-8')
        print('已写入接力单:', out_path)
    else:
        print(report)
    return 0


def parse_worktrees(root):
    raw = git(root, 'worktree', 'list', '--porcelain').stdout
    items, cur = [], {}
    for line in raw.splitlines():
        if not line.strip():
            if cur:
                items.append(cur)
                cur = {}
            continue
        k, _, v = line.partition(' ')
        cur[k] = v
    if cur:
        items.append(cur)
    return items


def deterministic_port(task, base_port=3100, span=900):
    if not (1024 <= base_port <= 60000) or not (10 <= span <= 5000):
        raise ValueError('端口区间参数无效，请使用 1024..60000 与 span 10..5000')
    digest = int.from_bytes(hashlib.sha256(task.encode('utf-8')).digest()[:4], 'big')
    return base_port + (digest % span)


def cmd_port(args):
    print(deterministic_port(args.task, args.base_port, args.span))
    return 0


def cmd_status(_args):
    root = repo_root()
    worktrees = parse_worktrees(root)
    base = default_base_ref(root)
    base_short = git(root, 'rev-parse', '--short', base).stdout.strip()
    print(f'AgentRelay Dashboard  (base: {base} @ {base_short})')
    rows = []
    for idx, wt in enumerate(worktrees):
        wt_path = Path(wt['worktree'])
        branch = wt.get('branch', '(detached)').removeprefix('refs/heads/')
        prefix, sep, task = branch.partition('/')
        agent = prefix if (sep and prefix in AGENTS) else '-'
        port = str(deterministic_port(task)) if (sep and task and TASK_RE.fullmatch(task)) else '-'
        porcelain = git(wt_path, 'status', '--porcelain', check=False).stdout.splitlines() if wt_path.exists() else []
        changed = str(len(porcelain))
        state_lbl = 'dirty' if porcelain else 'clean'
        behind = git(wt_path, 'rev-list', '--count', f'HEAD..{base}', check=False).stdout.strip() or '0'
        role = 'main-base' if idx == 0 else 'worktree'
        rows.append((role, agent, branch, state_lbl, changed, behind, port, str(wt_path)))
    headers = ('ROLE', 'AGENT', 'BRANCH', 'STATE', 'FILES', 'BEHIND', 'PORT', 'PATH')
    widths = [max(len(headers[i]), *(len(r[i]) for r in rows)) for i in range(len(headers))]
    fmt = '  '.join(f'{{:<{w}}}' for w in widths)
    print(fmt.format(*headers))
    print(fmt.format(*('-' * w for w in widths)))
    for row in rows:
        print(fmt.format(*row))
    shared = shared_state_dir(root) / 'reservation.json'
    if shared.exists():
        info = json.loads(shared.read_text(encoding='utf-8'))
        print(f"Global @release lock: HELD by {info.get('task')} ({info.get('since')}) @ {info.get('root')}")
    else:
        print('Global @release lock: FREE')
    return 0


def cmd_doctor(_args):
    root = repo_root()
    worktrees = parse_worktrees(root)
    base = default_base_ref(root)
    print(f'Repository root: {root}')
    print(f'Base reference : {base} ({git(root, "rev-parse", "--short", base).stdout.strip()})')
    print(f'Worktrees ({len(worktrees)}):')
    for idx, wt in enumerate(worktrees):
        wt_path = Path(wt['worktree'])
        branch = wt.get('branch', '(detached)').removeprefix('refs/heads/')
        dirty = bool(git(wt_path, 'status', '--porcelain', check=False).stdout.strip())
        behind = git(wt_path, 'rev-list', '--count', f'HEAD..{base}', check=False).stdout.strip() or '0'
        role = 'main-base' if idx == 0 else 'worktree'
        print(f'  - [{role}] {wt_path}  branch={branch}  dirty={dirty}  behind_base={behind}')
    gitignore = root / '.gitignore'
    ignored = gitignore.exists() and '.agent-state/' in gitignore.read_text(encoding='utf-8')
    print(f'.agent-state/ ignored: {ignored}')
    shared = shared_state_dir(root) / 'reservation.json'
    if shared.exists():
        print('Active @release reservation:', shared.read_text(encoding='utf-8').strip())
    else:
        print('Active @release reservation: none')
    return 0


def cmd_prune(args):
    root = repo_root()
    base = default_base_ref(root)
    worktrees = parse_worktrees(root)
    candidates = []
    for idx, wt in enumerate(worktrees):
        if idx == 0:
            continue  # Never prune main repository root
        wt_path = Path(wt['worktree'])
        if not wt_path.exists():
            continue
        dirty = bool(git(wt_path, 'status', '--porcelain', check=False).stdout.strip())
        if dirty:
            continue
        merged = git(root, 'merge-base', '--is-ancestor', wt['HEAD'], base, check=False).returncode == 0
        if merged:
            candidates.append((wt_path, wt.get('branch', '').removeprefix('refs/heads/')))
    if not candidates:
        print('没有可安全清理的已合并干净 worktree。')
        return 0
    for wt_path, branch in candidates:
        if args.apply:
            git(root, 'worktree', 'remove', str(wt_path))
            print(f'REMOVED {wt_path} ({branch})')
        else:
            print(f'PRUNABLE {wt_path} ({branch})  # 追加 --apply 执行清理')
    return 0


def cmd_init(args):
    kit_root = Path(__file__).resolve().parents[1]
    target = Path(args.target).resolve()
    if not target.is_dir():
        raise ValueError(f'目标路径不存在或不是目录: {target}')
    mapping = [
        (kit_root / 'scripts' / 'relay.py', target / 'tools' / 'relay.py'),
        (kit_root / 'templates' / 'AGENTS.md', target / 'AGENTS.md'),
        (kit_root / 'docs' / 'COLLABORATION.md', target / 'docs' / 'COLLABORATION.md'),
        (kit_root / 'docs' / 'RELEASE.md', target / 'docs' / 'RELEASE.md'),
        (kit_root / 'docs' / 'HANDOFF_TEMPLATE.md', target / 'docs' / 'HANDOFF_TEMPLATE.md'),
        (kit_root / 'templates' / 'ci.yml', target / '.github' / 'workflows' / 'ci.yml'),
    ]
    if args.with_gemini or args.all_shims:
        mapping.append((kit_root / 'templates' / 'GEMINI.md', target / 'GEMINI.md'))
    if args.with_claude or args.all_shims:
        mapping.append((kit_root / 'templates' / 'CLAUDE.md', target / 'CLAUDE.md'))
    if args.with_cursor or args.all_shims:
        mapping.append((kit_root / 'templates' / 'cursor-agent-relay.mdc',
                        target / '.cursor' / 'rules' / 'agent-relay.mdc'))

    for src, dst in mapping:
        rel = dst.relative_to(target).as_posix()
        if dst.exists():
            print(f'SKIP (exists) {rel}')
            continue
        if args.dry_run:
            print(f'PLAN (create) {rel}')
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        print(f'CREATE        {rel}')

    gitignore = target / '.gitignore'
    existing = gitignore.read_text(encoding='utf-8') if gitignore.exists() else ''
    if '.agent-state/' not in existing:
        if args.dry_run:
            print('PLAN (append) .gitignore += .agent-state/')
        else:
            sep = '' if not existing or existing.endswith('\n') else '\n'
            gitignore.write_text(existing + sep + '.agent-state/\n', encoding='utf-8')
            print('UPDATE        .gitignore (+ .agent-state/)')
    return 0


def cmd_report_branch(_args):
    raw = os.environ.get('GITHUB_HEAD_REF', '')
    prefix, _, task = raw.partition('/')
    if prefix in AGENTS and task:
        msg = f'AgentRelay: 分支声明的开发者类型为 {prefix}'
    else:
        msg = 'AgentRelay: 建议使用 tools/relay.py start <agent> <task> 生成规范分支前缀。'
    print('::notice::' + msg)
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as f:
            print(msg, file=f)
    return 0


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='op', required=True)

    s_init = sub.add_parser('init', help='将 AgentRelay 协作骨架装配到目标项目（不覆盖已有文件）')
    s_init.add_argument('target', help='目标项目目录路径')
    s_init.add_argument('--dry-run', action='store_true', help='仅预检文件清单，不写入')
    s_init.add_argument('--with-gemini', action='store_true', help='同时写入 GEMINI.md 垫片')
    s_init.add_argument('--with-claude', action='store_true', help='同时写入 CLAUDE.md 垫片')
    s_init.add_argument('--with-cursor', action='store_true', help='同时写入 .cursor/rules/agent-relay.mdc 垫片')
    s_init.add_argument('--all-shims', action='store_true', help='一次性写入 Antigravity / Claude Code / Cursor 全部垫片')

    s_start = sub.add_parser('start', help='基于最新 origin/main 创建独立分支和同级 worktree')
    s_start.add_argument('agent', choices=AGENTS)
    s_start.add_argument('task')
    s_start.add_argument('--base', help='显式指定起点分支或提交')
    s_start.add_argument('--offline', action='store_true', help='离线模式，不执行 git fetch')

    sub.add_parser('list', help='查看当前目录文件占坑及全局 @release 预约')
    for op in ('claim', 'check', 'release'):
        c = sub.add_parser(op, help=f'{op} 文件占坑或 @release 锁')
        c.add_argument('task')
        if op == 'claim':
            c.add_argument('files', nargs='+')

    s_ho = sub.add_parser('handoff', help='生成标准化跨 Agent 接力单（额度耗尽换人续跑）')
    s_ho.add_argument('task')
    s_ho.add_argument('--from', dest='sender', help='显式声明上一棒执行者名称')
    s_ho.add_argument('--out', help='输出到指定 Markdown 文件')

    s_port = sub.add_parser('port', help='按任务名确定性分配防冲突的本地预览端口')
    s_port.add_argument('task')
    s_port.add_argument('--base-port', type=int, default=3100)
    s_port.add_argument('--span', type=int, default=900)

    sub.add_parser('status', help='展示所有并发 Worktree、Agent、改动数、端口与发布锁看板')

    sub.add_parser('doctor', help='检查多 Agent 协作环境、worktree 状态与发布锁')

    s_prune = sub.add_parser('prune', help='检查并清理已合并且干净的旧 worktree')
    s_prune.add_argument('--apply', action='store_true', help='实际执行移除（默认仅列出）')

    sub.add_parser('report-branch', help='供 GitHub Actions 报告 PR 分支执行者类型')
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    task = getattr(args, 'task', None)
    if task is not None and not TASK_RE.fullmatch(task):
        parser.error('任务名须为 2 至 60 位小写字母、数字、连字符或下划线，且以字母或数字开头')
    if args.op == 'init':
        return cmd_init(args)
    if args.op == 'start':
        return cmd_start(args)
    if args.op in ('list', 'claim', 'check', 'release'):
        return cmd_coord(args)
    if args.op == 'handoff':
        return cmd_handoff(args)
    if args.op == 'port':
        return cmd_port(args)
    if args.op == 'status':
        return cmd_status(args)
    if args.op == 'doctor':
        return cmd_doctor(args)
    if args.op == 'prune':
        return cmd_prune(args)
    if args.op == 'report-branch':
        return cmd_report_branch(args)
    return 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
