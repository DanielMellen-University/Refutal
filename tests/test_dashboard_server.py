import http.client
from pathlib import Path
import threading
import unittest

from refutal.dashboard_model import SavedRun
from refutal.dashboard_server import make_server, require_loopback
from refutal.evidence import Finding
from refutal.jsonio import InputError


def runs():
    return (SavedRun(Path("results.json"), (
        Finding("steady", "example/demo", "proved", 0.5, {}, "observed_trace", 3, None, None),
    )),)


class DashboardServerTests(unittest.TestCase):
    def test_only_loopback_hosts_are_allowed(self):
        for host in ("127.0.0.1", "localhost", "::1", "127.0.0.2"):
            self.assertEqual(require_loopback(host), host)
        for host in ("0.0.0.0", "192.168.1.10", "example.com", ""):
            with self.assertRaises(InputError, msg=host):
                require_loopback(host)
            with self.assertRaises(InputError, msg=host):
                make_server(runs(), host=host, port=0)

    def test_serves_dashboard_pages_over_http(self):
        server = make_server(runs(), port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
            connection.request("GET", "/run/0/check/0")
            response = connection.getresponse()
            body = response.read().decode("utf-8")
            connection.close()
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(response.status, 200)
        self.assertIn("text/html", response.getheader("Content-Type"))
        self.assertIn("default-src 'none'", response.getheader("Content-Security-Policy"))
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(response.getheader("Cache-Control"), "no-store")
        self.assertIn("steady", body)


    def test_head_and_read_only_methods(self):
        server = make_server(runs(), port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            for method, expected in (("HEAD", 200), ("POST", 405), ("DELETE", 405)):
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                connection.request(method, "/")
                response = connection.getresponse()
                body = response.read()
                connection.close()
                self.assertEqual(response.status, expected, method)
                self.assertEqual(body, b"", method)
                if expected == 405:
                    self.assertEqual(response.getheader("Allow"), "GET, HEAD")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
