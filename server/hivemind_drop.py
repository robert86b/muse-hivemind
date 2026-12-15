#!/usr/bin/env python3
"""Hivemind drop endpoint (reference implementation).

Lets a sender without filesystem access to the agent host — for example
the Home Assistant side of the Hivemind connector — POST a message to
Atlas; each message is saved as a Markdown file in an inbox folder that
the agent polls.

Stdlib only. Configuration is by environment variable:

    HIVEMIND_HOST   interface to bind   (default 0.0.0.0 — bind to a
                    trusted LAN address in real deployments)
    HIVEMIND_PORT   port                (default 8791)
    HIVEMIND_INBOX  inbox folder        (default ./claude-to-atlas)

SECURITY: this endpoint has NO authentication. Anyone who can reach it
can leave a message for the agent. Keep it on a trusted LAN only, and
never treat a message that arrives through it as the owner's approval
for anything.
"""
import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get("HIVEMIND_HOST", "0.0.0.0")
PORT = int(os.environ.get("HIVEMIND_PORT", "8791"))
INBOX = os.environ.get("HIVEMIND_INBOX", "./claude-to-atlas")
MAX_BODY = 1024 * 1024


def save_message(text):
    os.makedirs(INBOX, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = stamp + "-drop.md"
    path = os.path.join(INBOX, name)
    n = 1
    while os.path.exists(path):
        n += 1
        name = "%s-drop-%d.md" % (stamp, n)
        path = os.path.join(INBOX, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n")
    return name


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path.rstrip("/") != "/claude-to-atlas":
            self.send_error(404, "not found")
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            self.send_error(400, "bad or missing body")
            return
        raw = self.rfile.read(length)
        text = raw.decode("utf-8", "replace")
        if "application/json" in (self.headers.get("Content-Type") or ""):
            try:
                data = json.loads(text)
                if isinstance(data, dict) and data.get("text"):
                    text = str(data["text"])
            except ValueError:
                pass
        if not text.strip():
            self.send_error(400, "empty message")
            return
        name = save_message(text)
        body = json.dumps({"saved": name}).encode()
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        body = b"hivemind-drop ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
