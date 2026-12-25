#!/usr/bin/env python3
"""Nihongo Lab for Mac and Linux: opens nihongo-lab.dat in your browser. Needs only Python 3.
Run:  python3 nihongo-lab.py      Close this window (or press Ctrl+C) to stop."""
import mimetypes, sys, threading, webbrowser, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

PORT = 47210          # never change it: the browser files your account under this address
HOME = f"http://localhost:{PORT}/"
DATA = Path(__file__).resolve().parent / "nihongo-lab.dat"
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".webp": "image/webp", ".ttf": "font/ttf", ".svg": "image/svg+xml"}
reading = threading.Lock()


class Site(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self, body=True):
        if self.headers.get("Host") not in (f"localhost:{PORT}", f"127.0.0.1:{PORT}"):
            return self.answer(403)
        path = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        try:
            entry = self.server.site.getinfo(path)
        except KeyError:
            return self.answer(404)
        tag = f'"{entry.CRC:x}-{entry.file_size:x}"'
        if self.headers.get("If-None-Match") == tag:
            return self.answer(304, {"ETag": tag, "Cache-Control": "no-cache"})
        with reading:
            data = self.server.site.read(entry)
        end = Path(path).suffix.lower()
        kind = TYPES.get(end) or mimetypes.guess_type(path)[0] or "application/octet-stream"
        if kind.startswith("text/") or end == ".json":
            kind += "; charset=utf-8"
        head, code = {"ETag": tag, "Cache-Control": "no-cache", "Content-Type": kind, "Accept-Ranges": "bytes"}, 200
        wanted = self.headers.get("Range", "")
        if wanted.startswith("bytes=") and "," not in wanted:
            a, _, b = wanted[6:].partition("-")
            if a.isdigit() or b.isdigit():
                total = len(data)
                first = int(a) if a.isdigit() else max(0, total - int(b))
                last = min(int(b), total - 1) if a.isdigit() and b.isdigit() else total - 1
                if first > last:
                    return self.answer(416, {"Content-Range": f"bytes */{total}"})
                data, code = data[first:last + 1], 206
                head["Content-Range"] = f"bytes {first}-{last}/{total}"
        self.answer(code, head, data, body)

    def do_HEAD(self):
        self.do_GET(False)

    def answer(self, code, head=None, data=b"", body=True):
        self.send_response(code)
        for name, value in {**(head or {}), "X-Content-Type-Options": "nosniff"}.items():
            self.send_header(name, value)
        if code != 304:
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if body and code != 304:
            self.wfile.write(data)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    if not DATA.exists():
        sys.exit("nihongo-lab.dat is missing. Unzip the whole download and keep the files together.")
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Site)
    except OSError:
        webbrowser.open(HOME + "dashboard.html")
        sys.exit("Nihongo Lab seems to be open already, so I opened its page in your browser.")
    server.site = zipfile.ZipFile(DATA)
    print("Nihongo Lab is open in your browser. Keep this window open while you study.")
    webbrowser.open(HOME + "dashboard.html")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
