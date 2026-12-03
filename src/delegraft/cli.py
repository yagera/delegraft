"""Initial CLI; commands are added only when implemented."""
import argparse
import json
import shutil


def main() -> None:
    parser = argparse.ArgumentParser(prog="delegraft")
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor", help="Locate agent executables on PATH")
    doctor.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.command == "doctor":
        result = {name: shutil.which(name) for name in ("codex", "opencode", "git")}
        print(json.dumps(result) if args.json else "\n".join(f"{k}: {v or 'not found'}" for k, v in result.items()))
