"""Initial CLI; commands are added only when implemented."""
import argparse
import json
import shutil
import subprocess


def inspect_client(name: str, executable: str) -> dict:
    resolved = shutil.which(executable)
    result = {'executable': resolved, 'available': bool(resolved), 'capabilities': None}
    if name != 'opencode' or not resolved:
        return result
    try:
        completed = subprocess.run([resolved, 'run', '--help'], capture_output=True,
                                   text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return result
    if completed.returncode == 0:
        help_text = completed.stdout
        result['capabilities'] = {'json_output': '--format' in help_text and 'json' in help_text,
                                  'session_selection': '--session' in help_text}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(prog='delegraft')
    sub = parser.add_subparsers(dest='command', required=True)
    doctor = sub.add_parser('doctor', help='Inspect agent executables')
    doctor.add_argument('--json', action='store_true')
    doctor.add_argument('--codex', default='codex', help='Codex executable name or absolute path')
    doctor.add_argument('--opencode', default='opencode', help='OpenCode executable name or absolute path')
    mcp = sub.add_parser('mcp', help='MCP server')
    mcp_sub = mcp.add_subparsers(dest='mcp_command', required=True)
    serve_parser = mcp_sub.add_parser('serve', help='Serve MCP over stdio')
    serve_parser.add_argument('--trusted-local', action='store_true', help='Explicitly enable trusted local execution; not a sandbox')
    serve_parser.add_argument('--project', help='Single approved Git repository')
    serve_parser.add_argument('--worktrees', help='Existing directory outside the project')
    serve_parser.add_argument('--verifier', help='Trusted Python verifier outside the project')
    serve_parser.add_argument('--opencode', default='opencode')
    serve_parser.add_argument('--model', default='opencode/deepseek-v4.1-flash-free')
    serve_parser.add_argument('--timeout', type=int, default=300)
    args = parser.parse_args()
    if args.command == 'mcp':
        from delegraft.mcp_server import serve
        import sys
        from pathlib import Path
        settings = None
        if args.trusted_local:
            if not all((args.project, args.worktrees, args.verifier)) or args.timeout < 1:
                parser.error('Trusted Local requires --project, --worktrees, --verifier and positive --timeout')
            repo, root, verifier = (Path(value).resolve(strict=True) for value in (args.project, args.worktrees, args.verifier))
            if not repo.is_dir() or not root.is_dir() or not verifier.is_file():
                parser.error('Invalid project, worktree root or verifier')
            if repo == root or repo in root.parents or repo == verifier or repo in verifier.parents:
                parser.error('Worktrees and verifier must be outside the project')
            if shutil.which(args.opencode) is None:
                parser.error('OpenCode executable not found')
            print('WARNING: Trusted Local runs the agent with your user permissions; it is not an OS sandbox.', file=sys.stderr)
            settings = {'repo': repo, 'root': root, 'model': args.model, 'executable': args.opencode,
                        'timeout': args.timeout, 'verification': (sys.executable, '-I', str(verifier))}
        elif any((args.project, args.worktrees, args.verifier)):
            parser.error('Project, worktrees and verifier require --trusted-local')
        serve(settings)
        return
    if args.command == 'doctor':
        result = {name: inspect_client(name, executable) for name, executable in
                  (('codex', args.codex), ('opencode', args.opencode), ('git', 'git'))}
        if args.json:
            print(json.dumps(result))
        else:
            for name, info in result.items():
                print(f"{name}: {info['executable'] or 'not found'}")
                if info['capabilities'] is not None:
                    print(f"  capabilities: {info['capabilities']}")
