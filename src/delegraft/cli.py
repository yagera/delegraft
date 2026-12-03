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
    mcp_sub.add_parser('serve', help='Serve MCP over stdio')
    args = parser.parse_args()
    if args.command == 'mcp':
        from delegraft.mcp_server import serve
        serve()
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
