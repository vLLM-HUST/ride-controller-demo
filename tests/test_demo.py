import hashlib
import json
import shlex
import socket
import subprocess
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

from ride.registry import controller_adapter
from ride.sdk import ApiError, PeerClient


def until(read, condition):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        try:
            value = read()
            if condition(value):
                return value
        except OSError:
            pass
        time.sleep(0.03)
    raise AssertionError("Timed out waiting for controller state")


class DemoTest(unittest.TestCase):
    def test_sdk_and_queue(self):
        release = Event()
        received = []

        class Model(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = self.rfile.read(int(self.headers["Content-Length"]))
                query = json.loads(payload)["q"]
                received.append(query)
                self.send_response(200 if release.wait(7) and query != "fail" else 503)
                self.end_headers()
                self.wfile.write(payload)

        with (
            tempfile.TemporaryDirectory() as work,
            ThreadingHTTPServer(("127.0.0.1", 0), Model) as model,
        ):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                endpoint = f"http://127.0.0.1:{sock.getsockname()[1]}"
            path = Path(work).resolve() / "demo.json"
            config = dict(
                schema="ride.controller/v1",
                id="demo-test",
                endpoint=endpoint,
                role="demo",
                backend=f"http://127.0.0.1:{model.server_port}",
                state_file=str(path.with_suffix(".db")),
                max_concurrency=1,
            )
            path.write_text(json.dumps(config))
            spec = dict(
                id=config["id"],
                endpoint=endpoint,
                configuration=str(path),
                configuration_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            )
            adapter = controller_adapter("demo")
            with self.assertRaises(ValueError):
                adapter.command({**spec, "configuration_sha256": "0" * 64})
            with self.assertRaises(ValueError):
                adapter.command({**spec, "id": "another"})
            with self.assertRaises(ValueError):
                adapter.command({**spec, "backend": "http://other"})
            command = shlex.split(adapter.command(spec))
            process = subprocess.Popen(command)
            Thread(target=model.serve_forever, daemon=True).start()
            try:
                result = until(
                    lambda: adapter.probe(spec), lambda v: v["controller_ready"]
                )
                self.assertEqual(
                    result["identity"]["configuration_sha256"],
                    spec["configuration_sha256"],
                )
                client = PeerClient(endpoint, timeout=10)
                with ThreadPoolExecutor(2) as pool:
                    futures = [
                        pool.submit(client.post, "/v1/chat/completions", {"q": i})
                        for i in range(2)
                    ]
                    try:
                        until(
                            lambda: client.get("/status"),
                            lambda v: v["waiting"] == v["active"] == 1,
                        )
                    finally:
                        release.set()
                    self.assertEqual(
                        [f.result() for f in futures], [{"q": 0}, {"q": 1}]
                    )
                status = until(
                    lambda: client.get("/status"), lambda v: v["completed"] == 2
                )
                self.assertEqual(
                    (status["queued_total"], status["peak_active"], status["failed"]),
                    (1, 1, 0),
                )
                print(json.dumps(status))
                path_chat = "/v1/chat/completions"
                with self.assertRaises(ApiError) as failure:
                    client.post(path_chat, {"q": "fail"})
                self.assertEqual(failure.exception.status, 503)
                until(
                    lambda: client.get("/status"),
                    lambda v: v["active"] == v["waiting"] == 0 and v["failed"] == 1,
                )
                self.assertEqual(client.post(path_chat, {"q": "next"}), {"q": "next"})
                final = until(
                    lambda: client.get("/status"),
                    lambda v: v["active"] == 0 and v["completed"] == 3,
                )
                self.assertEqual(received[2:], ["fail", "next"])
                self.assertEqual((final["failed"], final["waiting"]), (1, 0))
                print(json.dumps({"after_recovery": final, "backend_requests": received}))
            finally:
                process.terminate()
                process.wait(timeout=5)
                model.shutdown()

    def test_legacy_command_and_probe(self):
        adapter = controller_adapter("demo")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            listen = f"127.0.0.1:{sock.getsockname()[1]}"
        spec = dict(endpoint=f"http://{listen}", listen=listen)
        with self.assertRaises(ValueError):
            adapter.command({**spec, "configuration_sha256": "0" * 64})
        process = subprocess.Popen(shlex.split(adapter.command(spec)))
        try:
            response = until(
                lambda: adapter.probe(spec), lambda v: v["controller_ready"]
            )
            self.assertEqual(response["identity"]["controller_type"], "demo")
            self.assertNotIn("configuration_sha256", response["identity"])
        finally:
            process.terminate()
            process.wait(timeout=5)
