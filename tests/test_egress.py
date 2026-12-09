import http.server
import json
import os
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

from delegraft.egress import Destination, EgressBroker, EgressDenied, EgressPolicy

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "src" / "delegraft" / "egress_bridge.py"


class MockHandler(http.server.BaseHTTPRequestHandler):
    requests = []
    response_text = "DELEGRAFT_OK"

    def log_message(self, *_args):
        pass

    def do_GET(self):
        self.requests.append(("GET", self.path))
        body = json.dumps({"data": [{"id": "mock", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("content-length", "0"))
        raw = self.rfile.read(length)
        self.requests.append(("POST", self.path))
        try:
            payload = json.loads(raw or b"{}")
        except ValueError:
            payload = {}
        if payload.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Connection", "close")
            self.end_headers()
            chunk = {
                "id": "chatcmpl-mock",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "mock",
                "choices": [
                    {
                        "index": 0,
                        "delta": {"role": "assistant", "content": self.response_text},
                        "finish_reason": None,
                    }
                ],
            }
            self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
            self.wfile.flush()
            done = {
                "id": "chatcmpl-mock",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "mock",
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            self.wfile.write(("data: " + json.dumps(done) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
            return
        body = json.dumps(
            {
                "id": "chatcmpl-mock",
                "object": "chat.completion",
                "created": 1,
                "model": "mock",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": self.response_text},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 1,
                    "completion_tokens": 1,
                    "total_tokens": 2,
                },
            }
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)


class MockServer:
    def __init__(self):
        MockHandler.requests = []
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


def request_broker(socket_path: Path, target: str, *, method="GET", body=b""):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(5)
    try:
        client.connect(str(socket_path))
        request = f"{method} {target} HTTP/1.1\r\nHost: test\r\nConnection: close\r\n"
        if body:
            request += f"Content-Length: {len(body)}\r\n"
        client.sendall(request.encode() + b"\r\n" + body)
        response = b""
        while True:
            chunk = client.recv(65536)
            if not chunk:
                break
            response += chunk
        return response
    finally:
        client.close()


@unittest.skipUnless(os.name == "posix", "Unix-socket broker PoC is POSIX-only")
class EgressBrokerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        self.mock = MockServer()
        self.policy = EgressPolicy(
            [
                Destination(
                    "mock-provider.test", 80, upstream=("127.0.0.1", self.mock.port)
                ),
            ]
        )
        self.broker = EgressBroker(self.state / "egress.sock", self.policy)
        self.broker.start()

    def tearDown(self):
        self.broker.close()
        self.mock.close()
        self.directory.cleanup()

    def test_allowed_http_destination_reaches_mock_only(self):
        response = request_broker(
            self.state / "egress.sock",
            "http://mock-provider.test/v1/models",
        )
        self.assertIn(b"200", response.split(b"\r\n", 1)[0])
        self.assertEqual(MockHandler.requests, [("GET", "/v1/models")])

    def test_arbitrary_host_ip_localhost_and_ipv6_are_denied(self):
        targets = [
            "http://127.0.0.1/",
            "http://localhost/",
            "http://[::1]/",
            "http://example.invalid/",
            "http://mock-provider.test.evil/",
            "http://mock-provider.test:81/",
        ]
        for target in targets:
            with self.subTest(target=target):
                response = request_broker(self.state / "egress.sock", target)
                self.assertIn(b"403", response.split(b"\r\n", 1)[0])
        self.assertEqual(MockHandler.requests, [])

    def test_connect_is_restricted_and_does_not_open_arbitrary_tunnel(self):
        response = request_broker(
            self.state / "egress.sock",
            "127.0.0.1:12345",
            method="CONNECT",
        )
        self.assertIn(b"403", response.split(b"\r\n", 1)[0])

    def test_policy_rejects_private_upstream_without_explicit_mapping(self):
        with self.assertRaises(EgressDenied):
            EgressPolicy([Destination("localhost", 80)])

    def test_malformed_and_oversized_requests_fail_closed(self):
        for request in (
            b"BAD\r\n\r\n",
            b"GET http://mock-provider.test/ HTTP/1.1\r\nX: "
            + b"a" * 70000
            + b"\r\n\r\n",
        ):
            client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            client.settimeout(5)
            try:
                client.connect(str(self.state / "egress.sock"))
                try:
                    client.sendall(request)
                    response = client.recv(1024)
                except BrokenPipeError:
                    response = b""
                self.assertTrue(
                    response == b"" or b"502" in response or b"400" in response
                )
            finally:
                client.close()

    def test_fail_closed_without_broker(self):
        missing = self.state / "missing.sock"
        with self.assertRaises((FileNotFoundError, OSError)):
            request_broker(missing, "http://mock-provider.test/v1/models")


class SandboxEgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import shutil

        if not (
            shutil.which("bwrap")
            and shutil.which("opencode")
            and Path("/usr/bin/python3").exists()
        ):
            raise unittest.SkipTest("bwrap, opencode and system Python are required")

    def test_opencode_mock_provider_through_unix_broker(self):
        import shutil

        mock = MockServer()
        directory = tempfile.TemporaryDirectory()
        root = Path(directory.name)
        state = root / "state"
        state.mkdir(mode=0o700)
        runtime = root / "runtime"
        runtime.mkdir(mode=0o700)
        shutil.copy2(BRIDGE, runtime / "egress_bridge.py")
        (runtime / "egress_launch.py").write_text(
            "import os, socket, subprocess, sys, time\n"
            'bridge = subprocess.Popen([sys.executable, "-I", "-S", '
            '"/run/runtime/egress_bridge.py", "/run/egress.sock", "18080"])\n'
            "for _ in range(100):\n"
            "    try:\n"
            '        s = socket.create_connection(("127.0.0.1", 18080), timeout=.1)\n'
            "        s.close(); break\n"
            "    except OSError:\n"
            "        time.sleep(.02)\n"
            "else:\n"
            '    raise SystemExit("egress bridge did not start")\n'
            'for name in ("config", "data", "state", "cache"):\n'
            '    os.makedirs("/tmp/oc/" + name, exist_ok=True)\n'
            'os.execv("/run/opencode", ["/run/opencode", *sys.argv[1:]])\n'
        )
        for item in runtime.iterdir():
            item.chmod(0o755)
        workspace = root / "workspace"
        workspace.mkdir(mode=0o700)
        (workspace / "opencode.json").write_text(
            json.dumps(
                {
                    "$schema": "https://opencode.ai/config.json",
                    "model": "mock/mock",
                    "providers": {
                        "mock": {
                            "name": "Mock",
                            "package": "@opencode/ai/providers/openai-compatible",
                            "settings": {"baseURL": "http://mock-provider.test/v1"},
                            "models": {"mock": {"name": "Mock", "modelID": "mock"}},
                        }
                    },
                }
            )
        )
        policy = EgressPolicy(
            [
                Destination(
                    "mock-provider.test", 80, upstream=("127.0.0.1", mock.port)
                ),
            ]
        )
        broker = EgressBroker(state / "egress.sock", policy)
        broker.start()
        opencode = shutil.which("opencode")
        bwrap = shutil.which("bwrap")
        assert opencode and bwrap
        common = [
            bwrap,
            "--unshare-all",
            "--die-with-parent",
            "--new-session",
            "--ro-bind",
            "/usr",
            "/usr",
            "--ro-bind",
            "/lib",
            "/lib",
            "--ro-bind",
            "/lib64",
            "/lib64",
            "--proc",
            "/proc",
            "--dev",
            "/dev",
            "--tmpfs",
            "/tmp",
            "--tmpfs",
            "/home",
            "--dir",
            "/run",
            "--ro-bind",
            str(runtime),
            "/run/runtime",
            "--ro-bind",
            str(state / "egress.sock"),
            "/run/egress.sock",
            "--ro-bind",
            opencode,
            "/run/opencode",
            "--bind",
            str(workspace),
            "/workspace",
            "--chdir",
            "/workspace",
            "--clearenv",
            "--setenv",
            "HOME",
            "/tmp/home",
            "--setenv",
            "PATH",
            "/usr/bin:/bin",
            "--setenv",
            "HTTP_PROXY",
            "http://127.0.0.1:18080",
            "--setenv",
            "HTTPS_PROXY",
            "http://127.0.0.1:18080",
            "--setenv",
            "XDG_CONFIG_HOME",
            "/tmp/oc/config",
            "--setenv",
            "XDG_DATA_HOME",
            "/tmp/oc/data",
            "--setenv",
            "XDG_STATE_HOME",
            "/tmp/oc/state",
            "--setenv",
            "XDG_CACHE_HOME",
            "/tmp/oc/cache",
        ]
        try:
            result = subprocess.run(
                [
                    *common,
                    "--",
                    "/usr/bin/python3",
                    "-I",
                    "-S",
                    "/run/runtime/egress_launch.py",
                    "run",
                    "--standalone",
                    "--model",
                    "mock/mock",
                    "--format",
                    "json",
                    "Reply with exactly DELEGRAFT_OK",
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("DELEGRAFT_OK", result.stdout)
            self.assertTrue(any(method == "POST" for method, _ in MockHandler.requests))
            # The sandbox has no host network. Its loopback has no host mock.
            probe = (
                "import socket\n"
                "a = socket.socket(); a.settimeout(.2)\n"
                f'assert a.connect_ex(("127.0.0.1", {mock.port})) != 0\n'
                "b = socket.socket(); b.settimeout(.2)\n"
                'assert b.connect_ex(("1.1.1.1", 53)) != 0\n'
                "try:\n"
                '    socket.getaddrinfo("example.com", 80)\n'
                '    raise AssertionError("DNS unexpectedly available")\n'
                "except OSError:\n"
                "    pass\n"
            )
            network = subprocess.run(
                [*common, "--", "/usr/bin/python3", "-I", "-S", "-c", probe],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(network.returncode, 0, network.stderr)
            # A synthetic host file outside the workspace is not visible.
            secret = root / "outside-secret"
            secret.write_text("not-visible")
            visible = subprocess.run(
                [
                    *common,
                    "--",
                    "/usr/bin/python3",
                    "-I",
                    "-S",
                    "-c",
                    f"from pathlib import Path; Path({str(secret)!r}).read_text()",
                ],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertNotEqual(visible.returncode, 0)
        finally:
            broker.close()
            mock.close()
            directory.cleanup()


class ProtectedCommandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import shutil

        if not (shutil.which("bwrap") and shutil.which("opencode")):
            raise unittest.SkipTest("bwrap and opencode are required")

    def test_command_is_standalone_and_does_not_mount_host_home(self):
        import shutil
        from delegraft.adapters.protected_opencode import (
            ProtectedOpenCodeAdapter,
            ProtectedOpenCodeConfig,
        )
        from delegraft.core import ExecutionRequest

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            state.mkdir(mode=0o700)
            identity = root / "identity"
            identity.mkdir(mode=0o700)
            workspace = root / "workspace"
            workspace.mkdir(mode=0o700)
            adapter = ProtectedOpenCodeAdapter(
                ProtectedOpenCodeConfig(
                    executable=shutil.which("opencode") or "opencode",
                    state_dir=state,
                    policy=EgressPolicy(
                        [
                            Destination(
                                "mock-provider.test", 80, upstream=("127.0.0.1", 9)
                            ),
                        ]
                    ),
                    identity_root=identity,
                    timeout_seconds=10,
                )
            )
            adapter._broker_socket = state / "egress.sock"
            command = adapter._command(
                ExecutionRequest("task", "attempt", "hello", workspace, "mock/mock"),
                workspace,
            )
            self.assertIn("--unshare-all", command)
            self.assertIn("--standalone", command)
            self.assertIn("/run/launcher.py", command)
            self.assertIn("HTTP_PROXY", command)
            self.assertNotIn("--server", command)
            self.assertIn("--bind", command)
            self.assertIn(str(identity), command)
            self.assertIn("/identity", command)
            self.assertIn("HOME", command)
            self.assertIn("/identity/home", command)


class ProtectedTaskManagerTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        import shutil
        from delegraft.cgroups import CgroupLease, CgroupUnavailable

        if not (
            shutil.which("bwrap")
            and shutil.which("opencode")
            and Path("/usr/bin/python3").exists()
        ):
            raise unittest.SkipTest("bwrap, opencode and system Python are required")
        try:
            lease = CgroupLease.create()
        except CgroupUnavailable as exc:
            raise unittest.SkipTest(str(exc)) from exc
        lease.close()

    async def test_protected_adapter_through_task_manager(self):
        import shutil
        from delegraft.adapters.protected_opencode import (
            ProtectedOpenCodeAdapter,
            ProtectedOpenCodeConfig,
        )
        from delegraft.manager import TaskManager
        from delegraft.profiles import ExecutionProfile
        from delegraft.isolation import IsolationUnavailable

        mock = MockServer()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            repo.mkdir()
            (repo / "main.py").write_text("print(0)\n")
            (repo / "opencode.json").write_text(
                json.dumps(
                    {
                        "model": "mock/mock",
                        "providers": {
                            "mock": {
                                "name": "Mock",
                                "package": "@opencode/ai/providers/openai-compatible",
                                "settings": {"baseURL": "http://mock-provider.test/v1"},
                                "models": {"mock": {"name": "Mock", "modelID": "mock"}},
                            }
                        },
                    }
                )
            )
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(
                ["git", "-C", str(repo), "add", "main.py", "opencode.json"], check=True
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    "commit",
                    "-qm",
                    "initial",
                ],
                check=True,
            )
            state = root / "state"
            state.mkdir(mode=0o700)
            identity = root / "identity"
            identity.mkdir(mode=0o700)
            policy = EgressPolicy(
                [
                    Destination(
                        "mock-provider.test", 80, upstream=("127.0.0.1", mock.port)
                    ),
                ]
            )
            adapter = ProtectedOpenCodeAdapter(
                ProtectedOpenCodeConfig(
                    executable=shutil.which("opencode") or "opencode",
                    state_dir=state,
                    policy=policy,
                    identity_root=identity,
                    timeout_seconds=60,
                )
            )
            manager = TaskManager(
                state,
                adapter,
                profile=ExecutionProfile.SANDBOXED,
                backend_verified=True,
                project_allowed=True,
            )
            try:
                task = manager.submit(
                    repo, root, "Reply with exactly DELEGRAFT_OK", "mock/mock"
                )
                await manager.running[task]
                self.assertEqual(
                    manager.store.state(task).value, "verification_pending"
                )
                try:
                    outcome = await manager.verify_task(
                        task, (), blackbox=("main.py", (((), b"0\n"),))
                    )
                except IsolationUnavailable as exc:
                    self.skipTest(str(exc))
                self.assertEqual(outcome.exit_code, 0)
                manager.review(task, "accept")
                self.assertEqual(manager.result(task)["state"], "accepted")
            finally:
                await manager.close()
        mock.close()
