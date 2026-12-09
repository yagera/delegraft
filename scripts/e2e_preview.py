#!/usr/bin/env python3
"""Reproducible Delegraft Preview E2E scenario.

Default mode is deterministic and uses a synthetic local executable, not a
model. Live mode requires an explicit --confirm-live flag and a model name; it
never falls back to a paid model.
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def git(repo: Path, *args: str) -> None:
    subprocess.run(['git', '-C', str(repo), *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def make_repo(root: Path) -> Path:
    repo = root / 'repo'
    repo.mkdir()
    (repo / 'main.py').write_text('print(0)\n')
    git(repo, 'init', '-q')
    git(repo, 'add', 'main.py')
    git(repo, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'initial')
    return repo


def make_fake_opencode(root: Path) -> Path:
    path = root / 'fake-opencode.py'
    path.write_text('''#!/usr/bin/env python3
import json, pathlib, sys
args = sys.argv[1:]
prompt = args[-1]
value = 42 if '42' in prompt else 0
pathlib.Path('main.py').write_text(f'print({value})\\n')
session = 'fake-session'
if '--session' in args:
    session = args[args.index('--session') + 1]
print(json.dumps({'type': 'text', 'sessionID': session, 'text': 'done'}))
print(json.dumps({'type': 'step_finish', 'part': {'tokens': {'input': 1, 'output': 1}, 'cost': 0}}))
''')
    path.chmod(0o755)
    return path


def write_cases(root: Path) -> Path:
    path = root / 'cases.json'
    path.write_text(json.dumps([{'args': [], 'stdout': '42\n'}]))
    return path


async def call(session, name, arguments):
    result = await session.call_tool(name, arguments)
    if result.isError:
        raise RuntimeError(f'{name} failed: {result.model_dump()}')
    return result.structuredContent or json.loads(result.content[0].text)


async def wait_for(session, task_id: str, states: set[str], timeout: float = 30) -> str:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        state = (await call(session, 'get_task_status', {'task_id': task_id}))['state']
        if state in states:
            return state
        await asyncio.sleep(.05)
    raise TimeoutError(f'task {task_id} did not reach {states}')


async def run(root: Path, repo: Path, worktrees: Path, state: Path, cases: Path,
              executable: str, model: str, timeout: int) -> dict:
    args = [
        sys.executable, '-c', 'from delegraft.cli import main; main()',
        'mcp', 'serve', '--trusted-local', '--project', str(repo),
        '--worktrees', str(worktrees), '--verification-mode', 'blackbox',
        '--blackbox-program', 'main.py', '--blackbox-cases', str(cases),
        '--opencode', executable, '--model', model, '--timeout', str(timeout),
    ]
    env = dict(os.environ, DELEGRAFT_STATE_DIR=str(state))
    params = StdioServerParameters(command=sys.executable, args=args[1:], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            task_id = (await call(session, 'delegate_task', {'prompt': 'Set VALUE to 0'}))['task_id']
            await wait_for(session, task_id, {'verification_pending'})
            first = await call(session, 'verify_task', {'task_id': task_id})
            assert first['verification_exit'] == 1, first
            await call(session, 'review_task', {'task_id': task_id, 'decision': 'request_changes'})
            await call(session, 'continue_task', {'task_id': task_id, 'feedback': 'Set VALUE to 42'})
            await wait_for(session, task_id, {'verification_pending'})
            second = await call(session, 'verify_task', {'task_id': task_id})
            assert second['verification_exit'] == 0, second
            accepted = await call(session, 'review_task', {'task_id': task_id, 'decision': 'accept'})
            return {'task_id': task_id, 'state': accepted['state'],
                    'first_verification': first['verification_exit'],
                    'second_verification': second['verification_exit'],
                    'session_id': accepted.get('session_id')}


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, '-c', 'from delegraft.cli import main; main()', *args],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true', help='Use a real model; requires --confirm-live')
    parser.add_argument('--confirm-live', action='store_true')
    parser.add_argument('--model', default='opencode/deepseek-v4.1-flash-free')
    parser.add_argument('--opencode', default='opencode')
    parser.add_argument('--timeout', type=int, default=30)
    args = parser.parse_args()
    if args.live and not args.confirm_live:
        parser.error('Live mode requires explicit --confirm-live consent')
    with tempfile.TemporaryDirectory(prefix='delegraft-e2e-') as directory:
        root = Path(directory)
        repo = make_repo(root)
        worktrees = root / 'worktrees'
        worktrees.mkdir(mode=0o700)
        state = root / 'state'
        state.mkdir(mode=0o700)
        cases = write_cases(root)
        executable = args.opencode if args.live else str(make_fake_opencode(root))
        if args.live:
            print('LIVE MODE: model calls require explicit user approval. No paid fallback is configured.')
        result = asyncio.run(run(root, repo, worktrees, state, cases, executable, args.model, args.timeout))
        preview = run_cli('task', 'apply', result['task_id'], '--state-dir', str(state), '--project', str(repo))
        digest = re.search(r'SHA-256: ([0-9a-f]{64})', preview.stdout).group(1)
        apply_result = run_cli('task', 'apply', result['task_id'], '--state-dir', str(state),
                               '--project', str(repo), '--confirm', digest)
        applied = (repo / 'main.py').read_text()
        rollback = run_cli('task', 'apply', result['task_id'], '--state-dir', str(state),
                           '--project', str(repo), '--reverse', '--confirm', digest)
        rolled_back = (repo / 'main.py').read_text()
        print(json.dumps({
            'mode': 'live' if args.live else 'deterministic-fake',
            'result': result,
            'apply_digest': digest,
            'apply_output': apply_result.stdout.strip(),
            'applied_value': applied.strip(),
            'rollback_output': rollback.stdout.strip(),
            'rolled_back_value': rolled_back.strip(),
        }, indent=2))


if __name__ == '__main__':
    main()
