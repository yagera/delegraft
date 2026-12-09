"""Start the sandbox-side bridge, then exec the protected OpenCode binary."""

import os
import socket
import subprocess
import sys
import time

BRIDGE = "/run/egress_bridge.py"
SOCKET = "/run/egress.sock"
PORT = 18080
OPENCODE = "/run/opencode"


def main() -> None:
    bridge = subprocess.Popen([sys.executable, "-I", "-S", BRIDGE, SOCKET, str(PORT)])
    for _ in range(100):
        try:
            probe = socket.create_connection(("127.0.0.1", PORT), timeout=0.1)
            probe.close()
            break
        except OSError:
            time.sleep(0.02)
    else:
        bridge.terminate()
        raise SystemExit("egress bridge did not start")
    if not os.path.exists(OPENCODE):
        raise SystemExit("protected OpenCode binary is unavailable")
    os.execv(OPENCODE, [OPENCODE, *sys.argv[1:]])


if __name__ == "__main__":
    main()
