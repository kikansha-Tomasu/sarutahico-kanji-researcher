#!/usr/bin/env python3
"""Tiny static server with the MIME types required by ONNX Runtime Web.

Usage:
    python tools/serve.py            # http://127.0.0.1:8123/main.html

Python's default http.server reports .mjs as text/plain, which breaks ES module
imports used by onnxruntime-web 1.22. This server also avoids the unstable
Cache API behaviour of file:// URLs.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import os
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXTRA_TYPES = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".wasm": "application/wasm",
    ".data": "application/octet-stream",
    ".json": "application/json",
    ".gz": "application/gzip",
}

# main.html is a single file with an inline script, so 'unsafe-inline' is
# required here. Worker/media blob: URLs are created by Tesseract.js and Piper.
# The SRI-protected CDN fallback scripts are governed by script-src; allowing
# only connect-src would let the browser reject them before SRI is checked.
# connect-src uses scheme sources: CSP host grammar cannot express IPv6
# literals, and a literal http://[::1]:* source is rejected by Chromium.
# The app itself still restricts API URLs to loopback hosts.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "media-src 'self' blob:; "
    "worker-src 'self' blob:; "
    "connect-src 'self' http: https:; "
    "font-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)


class Handler(http.server.SimpleHTTPRequestHandler):
    ALLOWED_TOP_DIRS = {"vendor", "examples"}
    ALLOWED_ROOT_FILES = {"index.html", "main.html", "sarutahico_logo.png"}

    def translate_path(self, path: str) -> str:
        # Keep the development server confined to ROOT even when it is started
        # with --bind 0.0.0.0. SimpleHTTPRequestHandler alone follows "../".
        translated = super().translate_path(path)
        root = os.path.realpath(self.directory)
        target = os.path.realpath(translated)
        if target != root and not target.startswith(root + os.sep):
            return os.path.join(root, "__blocked__")
        # Only serve files needed by the app. Otherwise --bind 0.0.0.0 would
        # expose .git history, backups, tools and docs to other hosts.
        relative = os.path.relpath(target, root)
        parts = relative.split(os.sep)
        allowed = (
            parts[0] in self.ALLOWED_TOP_DIRS
            or (len(parts) == 1 and parts[0] in self.ALLOWED_ROOT_FILES)
            or relative == "."  # "/" serves index.html; list_directory() stays 404
        )
        if not allowed:
            return os.path.join(root, "__blocked__")
        return translated

    def list_directory(self, path: str):
        # Avoid exposing directory listings from the development server.
        self.send_error(404, "No permission to list directory")
        return None

    def guess_type(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower()
        if ext in EXTRA_TYPES:
            return EXTRA_TYPES[ext]
        return super().guess_type(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()


class BoundedThreadingHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    _semaphore = threading.BoundedSemaphore(32)

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._semaphore.release()

    def process_request(self, request, client_address) -> None:
        self._semaphore.acquire()
        try:
            super().process_request(request, client_address)
        except Exception:
            self._semaphore.release()
            raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8123)
    parser.add_argument("--bind", default="127.0.0.1")
    args = parser.parse_args()

    handler = functools.partial(Handler, directory=ROOT)
    with BoundedThreadingHTTPServer((args.bind, args.port), handler) as httpd:
        print(f"Serving {ROOT} at http://{args.bind}:{args.port}/ (also /main.html)", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
