"""Pytest fixtures for the browser tests.

Builds the static site once per session into a temporary folder (with
--now 2026-12-17T00:00:00Z so the output is deterministic), serves it with
http.server on a free port, and yields the base URL that pytest-playwright
tests use via browser.new_context(base_url=...).
"""

from __future__ import annotations

import functools
import http.server
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
sys.path.insert(0, str(TOOLS))

NOW = "2026-12-17T00:00:00Z"


class SilentHandler(http.server.SimpleHTTPRequestHandler):
    """SimpleHTTPRequestHandler that does not log every request."""

    def log_message(self, format, *args):  # noqa: ARG002
        pass


@pytest.fixture(scope="session")
def dist_dir(tmp_path_factory):
    """Build the site once, into a temp directory, for the whole session."""
    out = tmp_path_factory.mktemp("site")
    subprocess.run(
        [
            sys.executable,
            str(TOOLS / "build.py"),
            "--out",
            str(out),
            "--now",
            NOW,
        ],
        check=True,
    )
    return out


@pytest.fixture(scope="session")
def base_url(dist_dir):
    """Serve dist_dir on a free port and yield its base URL."""
    handler = functools.partial(SilentHandler, directory=str(dist_dir))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    port = httpd.server_address[1]
    try:
        yield f"http://127.0.0.1:{port}/"
    finally:
        httpd.shutdown()
        httpd.server_close()
