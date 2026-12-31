"""Localhost-only HTTP server for the saved-results dashboard."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress

from .dashboard_model import SavedRun
from .dashboard_routes import route
from .jsonio import InputError

LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")


def require_loopback(host: str) -> str:
    """Refuse any bind address that is not loopback."""
    if host in LOOPBACK_HOSTS:
        return host
    try:
        if ipaddress.ip_address(host).is_loopback:
            return host
    except ValueError:
        pass
    raise InputError(f"dashboard binds to localhost only, not {host}")


def make_server(runs: tuple[SavedRun, ...], host: str = "127.0.0.1",
                port: int = 8765) -> ThreadingHTTPServer:
    """Create (but do not start) the dashboard server on a loopback address."""
    require_loopback(host)
    if not 0 <= port <= 65535:
        raise InputError(f"invalid port: {port}")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            status, document = route(runs, self.path)
            payload = document.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: object) -> None:
            pass

    return ThreadingHTTPServer((host, port), Handler)
