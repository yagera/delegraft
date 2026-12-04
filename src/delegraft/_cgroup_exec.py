"""Move the trusted launcher into its assigned cgroup before executing a child."""
import os
import sys


def main():
    if len(sys.argv) < 3:
        raise SystemExit(2)
    with open(os.path.join(sys.argv[1], 'cgroup.procs'), 'w', encoding='ascii') as stream:
        stream.write(str(os.getpid()))
    os.execv(sys.argv[2], sys.argv[2:])


if __name__ == '__main__':
    main()
