"""Minimal trusted egress broker and sandbox-side TCP bridge.

The broker is a host-side trusted component. It accepts HTTP proxy requests on
a Unix socket, enforces an exact destination allowlist, and forwards only to a
pinned upstream address. It is not a general TCP tunnel. HTTPS CONNECT is an
opaque byte tunnel to an allowed destination; content cannot be inspected.
"""

from __future__ import annotations

import ipaddress
import socket
import threading
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from delegraft.platform.contracts import PlatformSecurityError
from delegraft.state import prepare_state_directory


class EgressDenied(PlatformSecurityError):
    """A destination is not in the trusted allowlist."""


def _validate_host(host: str) -> None:
    if not host or host != host.lower() or host.startswith(".") or host.endswith("."):
        raise EgressDenied("Invalid host")
    if host in {"localhost", "localhost.localdomain", "0.0.0.0", "::", "::1"}:
        raise EgressDenied("Local destinations are not allowed")
    if host.endswith(".local") or host.endswith(".internal"):
        raise EgressDenied("Local destinations are not allowed")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return
    raise EgressDenied("IP-literal destinations are not allowed")


@dataclass(frozen=True)
class Destination:
    host: str
    port: int
    upstream: tuple[str, int] | None = None

    def __post_init__(self):
        _validate_host(self.host)
        if type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("Invalid destination port")
        if self.upstream is not None:
            upstream_host, upstream_port = self.upstream
            if (
                not upstream_host
                or type(upstream_port) is not int
                or not 1 <= upstream_port <= 65535
            ):
                raise ValueError("Invalid upstream")


class EgressPolicy:
    def __init__(self, destinations: Iterable[Destination]):
        self._destinations = {(d.host, d.port): d for d in destinations}
        if not self._destinations:
            raise ValueError("At least one destination is required")
        self._pinned: dict[tuple[str, int], tuple[str, int]] = {}
        for key, destination in self._destinations.items():
            self._pinned[key] = destination.upstream or self._resolve_public(
                destination.host, destination.port
            )

    @staticmethod
    def _resolve_public(host: str, port: int) -> tuple[str, int]:
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise EgressDenied("Allowed destination cannot be resolved") from exc
        addresses = []
        for family, _, _, _, sockaddr in infos:
            address = str(sockaddr[0])
            try:
                parsed = ipaddress.ip_address(address)
            except ValueError:
                continue
            if (
                parsed.is_private
                or parsed.is_loopback
                or parsed.is_link_local
                or parsed.is_multicast
                or parsed.is_unspecified
                or parsed.is_reserved
            ):
                raise EgressDenied(
                    "Allowed destination resolves to a non-public address"
                )
            addresses.append((family, address))
        if not addresses:
            raise EgressDenied("Allowed destination has no public address")
        family, address = addresses[0]
        return address, port

    def resolve(self, host: str, port: int) -> tuple[str, int]:
        _validate_host(host)
        try:
            return self._pinned[(host, port)]
        except KeyError as exc:
            raise EgressDenied("Destination is not allowed") from exc


class EgressBroker:
    """Trusted host-side proxy server bound to a private Unix socket."""

    def __init__(
        self, socket_path: Path, policy: EgressPolicy, *, max_headers: int = 65536
    ):
        if max_headers < 1024:
            raise ValueError("Header limit is too small")
        self.socket_path = socket_path
        self.policy = policy
        self.max_headers = max_headers
        self._stop = threading.Event()
        self._listener: socket.socket | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.socket_path.exists() or self.socket_path.is_symlink():
            raise EgressDenied("Broker socket already exists")
        prepare_state_directory(self.socket_path.parent, create=True)
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(str(self.socket_path))
        self.socket_path.chmod(0o600)
        listener.listen()
        listener.settimeout(0.2)
        self._listener = listener
        self._thread = threading.Thread(
            target=self._serve, name="delegraft-egress", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._listener is not None:
            try:
                self._listener.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2)
        try:
            self.socket_path.unlink()
        except FileNotFoundError:
            pass

    def _serve(self) -> None:
        assert self._listener is not None
        while not self._stop.is_set():
            try:
                client, _ = self._listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(client,), daemon=True).start()

    def _handle(self, client: socket.socket) -> None:
        try:
            client.settimeout(30)
            first, headers, body = self._read_request(client)
            method, target, _ = first
            if method == "CONNECT":
                host, port = self._parse_connect(target)
                upstream = self.policy.resolve(host, port)
                self._tunnel(client, upstream)
                return
            if method not in {
                "GET",
                "POST",
                "PUT",
                "PATCH",
                "DELETE",
                "HEAD",
                "OPTIONS",
            }:
                self._respond(client, 405, b"Method Not Allowed")
                return
            parsed = urllib.parse.urlsplit(target)
            if (
                parsed.scheme != "http"
                or not parsed.hostname
                or parsed.username
                or parsed.password
            ):
                self._respond(client, 403, b"Destination denied")
                return
            port = parsed.port or 80
            upstream = self.policy.resolve(parsed.hostname, port)
            path = urllib.parse.urlunsplit(
                ("", "", parsed.path or "/", parsed.query, "")
            )
            self._forward_http(
                client, method, path, parsed.hostname, port, headers, body, upstream
            )
        except EgressDenied:
            self._respond(client, 403, b"Destination denied")
        except (OSError, ValueError, KeyError):
            self._respond(client, 502, b"Bad Gateway")
        finally:
            try:
                client.close()
            except OSError:
                pass

    def _read_request(self, client: socket.socket):
        data = b""
        while b"\r\n\r\n" not in data:
            chunk = client.recv(4096)
            if not chunk:
                raise ValueError("Incomplete request")
            data += chunk
            if len(data) > self.max_headers:
                raise ValueError("Headers too large")
        head, body = data.split(b"\r\n\r\n", 1)
        lines = head.split(b"\r\n")
        parts = lines[0].split(b" ", 2)
        if len(parts) != 3:
            raise ValueError("Invalid request line")
        headers = []
        for line in lines[1:]:
            if b": " not in line:
                raise ValueError("Invalid header")
            name, value = line.split(b": ", 1)
            headers.append((name.decode("latin1"), value.decode("latin1")))
        return (parts[0].decode(), parts[1].decode(), parts[2].decode()), headers, body

    @staticmethod
    def _parse_connect(target: str) -> tuple[str, int]:
        if target.startswith("["):
            raise EgressDenied("IPv6 literals are not allowed")
        if ":" not in target:
            raise EgressDenied("CONNECT requires host:port")
        host, port_text = target.rsplit(":", 1)
        if not port_text.isdigit():
            raise EgressDenied("Invalid CONNECT port")
        _validate_host(host)
        port = int(port_text)
        if not 1 <= port <= 65535:
            raise EgressDenied("Invalid CONNECT port")
        return host, port

    def _forward_http(self, client, method, path, host, port, headers, body, upstream):
        upstream_conn = socket.create_connection(upstream, timeout=10)
        try:
            filtered = [
                (k, v)
                for k, v in headers
                if k.lower()
                not in {"proxy-connection", "proxy-authorization", "connection"}
            ]
            filtered = [(k, v) for k, v in filtered if k.lower() != "host"]
            request = [
                f"{method} {path} HTTP/1.1".encode(),
                f"Host: {host}:{port}".encode(),
            ]
            request.extend(f"{k}: {v}".encode() for k, v in filtered)
            request.append(b"Connection: close")
            upstream_conn.sendall(b"\r\n".join(request) + b"\r\n\r\n" + body)
            self._relay(upstream_conn, client)
        finally:
            upstream_conn.close()

    def _tunnel(self, client, upstream):
        upstream_conn = socket.create_connection(upstream, timeout=10)
        try:
            client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            self._relay(upstream_conn, client)
        finally:
            upstream_conn.close()

    @staticmethod
    def _relay(upstream, client):
        def copy(source, destination):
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

        writer = threading.Thread(target=copy, args=(upstream, client), daemon=True)
        writer.start()
        copy(client, upstream)
        writer.join(timeout=2)

    @staticmethod
    def _respond(client, status: int, reason: bytes):
        try:
            client.sendall(
                f"HTTP/1.1 {status} ".encode()
                + reason
                + b"\r\nContent-Length: 0\r\n\r\n"
            )
        except OSError:
            pass
