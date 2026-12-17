"""Serve web/ locally and forward /api/* to the deployed backend, to test UI changes
before deploying.   python tools/dev_proxy.py [port]   (default 8765)"""
import http.server, os, sys, urllib.request, urllib.error
from pathlib import Path

UPSTREAM = os.environ.get("DHOOP_URL", "https://pe4hmrwgg7.execute-api.ap-southeast-2.amazonaws.com").rstrip("/")
WEB = Path(__file__).resolve().parents[1] / "web"

class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(WEB), **k)

    def _proxy(self):
        n = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(n) if n else None
        req = urllib.request.Request(UPSTREAM + self.path, data=body, method=self.command,
                                     headers={"content-type": self.headers.get("content-type", "application/json")})
        try:
            r = urllib.request.urlopen(req, timeout=60); code, data, ctype = r.status, r.read(), r.headers.get("content-type")
        except urllib.error.HTTPError as e:
            code, data, ctype = e.code, e.read(), e.headers.get("content-type")
        self.send_response(code); self.send_header("content-type", ctype or "application/json")
        self.send_header("content-length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        return self._proxy() if self.path.startswith("/api/") else super().do_GET()

    def do_POST(self):
        return self._proxy()

    def end_headers(self):
        self.send_header("cache-control", "no-store"); super().end_headers()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
