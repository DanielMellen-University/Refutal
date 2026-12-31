"""Localhost-only HTTP server for the saved-results dashboard."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress

from .dashboard_model import SavedRun
from .dashboard_routes import route
from .jsonio import InputError

def require_loopback(host: str) -> str:
    """Accept only a canonical numeric IPv4 loopback bind address.

    Hostnames are never resolved, and IPv6 is refused outright: the
    server socket is IPv4, so accepting ::1 would promise a bind it
    cannot make.
    """
    try:
        address = ipaddress.IPv4Address(host)
    except ValueError:
        address = None
    if address is None or not address.is_loopback or str(address) != host:
        raise InputError(
            f"dashboard binds to a numeric IPv4 loopback address only "
            f"(for example 127.0.0.1), not {host}"
        )
    return host


def valid_authority(authority: str | None, host: str, port: int) -> bool:
    """True when a request Host header names exactly the bound address."""
    if authority is None:
        return False
    allowed = {f"{host}:{port}"}
    if port == 80:
        allowed.add(host)
    return authority in allowed


def make_server(runs: tuple[SavedRun, ...], host: str = "127.0.0.1",
                port: int = 8765) -> ThreadingHTTPServer:
    """Create (but do not start) the dashboard server on a loopback address."""
    require_loopback(host)
    if not 0 <= port <= 65535:
        raise InputError(f"invalid port: {port}")

    class Handler(BaseHTTPRequestHandler):
        def _respond(self, *, head_only: bool = False) -> None:
            bound_host, bound_port = self.server.server_address[:2]
            authorities = self.headers.get_all("Host", [])
            if len(authorities) != 1 or not valid_authority(
                authorities[0], bound_host, bound_port
            ):
                status, document = 400, "<h1>Bad request</h1><p>Unknown host.</p>"
            else:
                status, document = route(runs, self.path)
            payload = document.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if not head_only:
                self.wfile.write(payload)

        def do_GET(self) -> None:
            self._respond()

        def do_HEAD(self) -> None:
            self._respond(head_only=True)

        def _method_not_allowed(self) -> None:
            self.send_response(405)
            self.send_header("Allow", "GET, HEAD")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_POST = _method_not_allowed
        do_PUT = _method_not_allowed
        do_DELETE = _method_not_allowed
        do_PATCH = _method_not_allowed

        def log_message(self, format: str, *args: object) -> None:
            pass

    return ThreadingHTTPServer((host, port), Handler)
