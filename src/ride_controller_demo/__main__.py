"""Observable non-streaming request concurrency limiter."""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from ride.sdk import PROTOCOL_VERSION, load_configuration

from .adapter import settings


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--listen")
    p.add_argument("--backend")
    p.add_argument("--max-concurrency", type=int)
    p.add_argument("--configuration")
    p.add_argument("--configuration-sha256")
    a = p.parse_args()
    identity = {"controller_type": "demo", "version": "0.2.0"}
    if a.configuration is not None or a.configuration_sha256 is not None:
        if (
            not a.configuration
            or not a.configuration_sha256
            or any(v is not None for v in (a.listen, a.backend, a.max_concurrency))
        ):
            p.error(
                "Frozen configuration requires both file and digest without CLI overrides"
            )
        cfg = load_configuration(a.configuration, a.configuration_sha256, role="demo")
        host, port, a.backend, a.max_concurrency = settings(cfg)
        a.listen = f"{host}:{port}"
        identity.update(
            id=cfg["id"],
            role="demo",
            configuration_sha256=cfg["_sha256"],
            protocol_version=PROTOCOL_VERSION,
        )
    else:
        a.listen = a.listen or "0.0.0.0:9012"
        if a.max_concurrency is None:
            a.max_concurrency = 1
        if a.max_concurrency < 1:
            p.error("max-concurrency must be positive")
    identity.update(backend=a.backend, max_concurrency=a.max_concurrency)
    semaphore = threading.BoundedSemaphore(a.max_concurrency)
    lock = threading.Lock()
    state = {
        "active": 0,
        "waiting": 0,
        "completed": 0,
        "failed": 0,
        "peak_active": 0,
        "queued_total": 0,
    }

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, status=200):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            with lock:
                snapshot = dict(state)
            routes = {
                "/health": {"status": "ok"},
                "/identity": identity,
                "/status": snapshot,
            }
            if self.path not in routes:
                self.send_error(404)
                return
            self.reply(json.dumps(routes[self.path]).encode())

        def do_POST(self):
            if self.path != "/v1/chat/completions" or not a.backend:
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 1048576:
                    raise ValueError("Invalid body size")
                payload = self.rfile.read(length)
                data = json.loads(payload)
                if not isinstance(data, dict):
                    raise ValueError("Request must be a JSON object")
                if data.get("stream", False) is not False:
                    raise ValueError("Streaming is not supported by this demo")
            except (ValueError, TypeError):
                self.reply(b'{"error":"invalid or unsupported request"}', 400)
                return
            acquired = semaphore.acquire(blocking=False)
            if not acquired:
                with lock:
                    state["waiting"] += 1
                    state["queued_total"] += 1
                semaphore.acquire()
                with lock:
                    state["waiting"] -= 1
            with lock:
                state["active"] += 1
                state["peak_active"] = max(state["peak_active"], state["active"])
            try:
                with urlopen(
                    Request(
                        a.backend.rstrip("/") + self.path,
                        data=payload,
                        headers={"Content-Type": "application/json"},
                    ),
                    timeout=None,
                ) as response:
                    body = response.read()
                self.reply(body)
                with lock:
                    state["completed"] += 1
            except HTTPError as error:
                self.reply(error.read(), error.code)
                with lock:
                    state["failed"] += 1
            except Exception as error:
                with lock:
                    state["failed"] += 1
                try:
                    self.reply(
                        json.dumps({"error": type(error).__name__}).encode(), 502
                    )
                except OSError:
                    pass
            finally:
                with lock:
                    state["active"] -= 1
                semaphore.release()

    host, port = a.listen.rsplit(":", 1)
    print(
        json.dumps(
            {
                "event": "starting",
                "controller_type": "demo",
                "listen": a.listen,
                "backend": a.backend,
                "max_concurrency": a.max_concurrency,
            }
        ),
        flush=True,
    )
    ThreadingHTTPServer((host, int(port)), Handler).serve_forever()


if __name__ == "__main__":
    main()
