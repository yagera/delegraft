"""Sandbox-side TCP-to-Unix bridge.

This file is intentionally standalone: it may be bind-mounted read-only into a
bubblewrap sandbox and executed with ``python3 -I -S``. It exposes only the
trusted broker Unix socket on sandbox loopback; it has no other network route.
"""

import socket
import sys
import threading


def _pipe(source, destination):
    try:
        while True:
            data = source.recv(65536)
            if not data:
                break
            destination.sendall(data)
    except OSError:
        pass
    finally:
        try:
            destination.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def _handle(client, socket_path):
    try:
        upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        upstream.connect(socket_path)
    except OSError:
        client.close()
        return
    writer = threading.Thread(target=_pipe, args=(upstream, client), daemon=True)
    writer.start()
    _pipe(client, upstream)
    upstream.close()
    client.close()


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: egress_bridge.py SOCKET PORT")
    socket_path, port_text = sys.argv[1], sys.argv[2]
    port = int(port_text)
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    listener.listen()
    while True:
        client, _ = listener.accept()
        threading.Thread(
            target=_handle, args=(client, socket_path), daemon=True
        ).start()


if __name__ == "__main__":
    main()
