"""Use the SDK for frozen instances, isolate historical flat CLI deployments."""

from urllib.parse import urlsplit

from ride.sdk import PeerClient, PythonControllerAdapter

from .legacy import Adapter as Legacy


def settings(config):
    endpoint = urlsplit(config["endpoint"])
    if endpoint.scheme != "http" or not endpoint.port:
        raise ValueError("Expected http://HOST:PORT")
    limit = config.get("max_concurrency", 1)
    if type(limit) is not int or limit < 1:
        raise ValueError("Expected positive integer max_concurrency")
    backend = PeerClient(config["backend"]).endpoint
    if backend == config["endpoint"].rstrip("/"):
        raise ValueError("Controller cannot forward to itself")
    return endpoint.hostname, endpoint.port, backend, limit


class Adapter(PythonControllerAdapter):
    role = "demo"
    module = "ride_controller_demo"

    @staticmethod
    def frozen(spec):
        return "configuration" in spec or "configuration_sha256" in spec

    @classmethod
    def configuration(cls, spec):
        if not all(spec.get(k) for k in ("configuration", "configuration_sha256")):
            raise ValueError("Both configuration and configuration_sha256 required")
        if any(k in spec for k in ("backend", "max_concurrency", "listen")):
            raise ValueError("Set backend and concurrency only in the frozen file")
        config = super().configuration(spec)
        settings(config)
        return config

    @classmethod
    def command(cls, spec):
        if cls.frozen(spec):
            return super().command(spec)
        return Legacy.command(spec)

    @classmethod
    def probe(cls, spec):
        if cls.frozen(spec):
            return super().probe(spec)
        return Legacy.probe(spec)
