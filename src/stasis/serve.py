"""``stasis serve``: a simple local web server for the publish directory."""

from __future__ import annotations

import contextlib
import functools
import http.server

from .config import Config


def serve(args, conf: Config) -> None:
    rootdir = conf.dir("DIR_PUBLISH")
    port = conf["SERVER_PORT"]
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(rootdir))
    with http.server.ThreadingHTTPServer(("localhost", port), handler) as httpd:
        print(f"Starting server at: http://localhost:{port}/")
        with contextlib.suppress(KeyboardInterrupt):
            httpd.serve_forever()
    print("Stopping server.")
