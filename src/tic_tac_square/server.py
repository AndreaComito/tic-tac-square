"""Lightweight local HTTP server for the Tic-Tac-Square interactive web app."""

from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class _QuietHandler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve_web(host: str = "127.0.0.1", port: int = 8765, directory: Path | None = None) -> None:
    web_dir = directory or (Path(__file__).resolve().parents[2] / "web")
    if not web_dir.exists():
        raise FileNotFoundError(f"Web directory not found: {web_dir}")

    handler = partial(_QuietHandler, directory=str(web_dir))
    server = ThreadingHTTPServer((host, port), handler)
    url = f"http://{host}:{port}"
    print(f"Tic-Tac-Square Web App running at {url} (serving {web_dir})")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Tic-Tac-Square web app locally.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve_web(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
