"""Serve the production export and audit endpoint together for release checks."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from api.agent import handler as agent
from api.audit import handler


class Preview(SimpleHTTPRequestHandler):
    send_json = handler.send_json

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") == "/api/agent":
            agent.do_POST(self)
        elif self.path.split("?")[0].rstrip("/") == "/api/audit":
            handler.do_POST(self)
        else:
            self.send_error(404)

    def do_GET(self):
        if self.path.split("?")[0].rstrip("/") == "/api/agent":
            agent.do_GET(self)
        elif self.path.split("?")[0].rstrip("/") == "/api/audit":
            handler.do_GET(self)
        else:
            super().do_GET()


if __name__ == "__main__":
    output = Path(__file__).resolve().parents[1] / "web/out"
    if not (output / "index.html").exists():
        raise SystemExit("Build the web app before serving its export")
    ThreadingHTTPServer(
        ("127.0.0.1", 4173), partial(Preview, directory=str(output))
    ).serve_forever()
