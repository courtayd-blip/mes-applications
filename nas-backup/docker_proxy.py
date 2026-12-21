#!/usr/bin/env python3
"""Tiny allow-list Docker API proxy: expose only container summary and sanitized inspect fields."""
import http.client
import json
import re
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SOCKET_PATH = "/var/run/docker.sock"
LIST_PATH = "/containers/json"
INSPECT_PATH = re.compile(r"^/containers/([0-9a-fA-F]{12,64})/json$")


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self):
        super().__init__("docker-engine", timeout=5)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(5)
        self.sock.connect(SOCKET_PATH)


def docker_get(path):
    connection = UnixHTTPConnection()
    try:
        connection.request("GET", path, headers={"Host": "docker-engine", "Accept": "application/json"})
        response = connection.getresponse()
        payload = response.read()
        if response.status != 200:
            raise RuntimeError("Docker Engine HTTP " + str(response.status))
        return json.loads(payload.decode("utf-8"))
    finally:
        connection.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "NAS-Docker-Read-Proxy"
    sys_version = ""

    def log_message(self, fmt, *args):
        return

    def send_json(self, status, payload):
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def deny(self):
        self.send_json(405, {"error": "method_or_endpoint_not_allowed"})

    def do_POST(self):
        self.deny()

    def do_PUT(self):
        self.deny()

    def do_PATCH(self):
        self.deny()

    def do_DELETE(self):
        self.deny()

    def do_HEAD(self):
        self.deny()

    def do_GET(self):
        parsed = urlsplit(self.path)
        try:
            if parsed.path == LIST_PATH and parse_qs(parsed.query).get("all") == ["1"]:
                rows = docker_get("/containers/json?all=1")
                if not isinstance(rows, list):
                    raise RuntimeError("Unexpected Docker container list")
                safe_rows = []
                for row in rows[:60]:
                    safe_rows.append({
                        "Id": str(row.get("Id", ""))[:64],
                        "Names": [str(name)[:100] for name in (row.get("Names") or [])[:3]],
                        "Image": str(row.get("Image") or "")[:120],
                        "State": str(row.get("State") or "unknown")[:32],
                    })
                self.send_json(200, safe_rows)
                return

            match = INSPECT_PATH.fullmatch(parsed.path)
            if match and not parsed.query:
                details = docker_get(parsed.path)
                state = details.get("State") or {}
                health_data = state.get("Health") or {}
                safe_state = {"Status": str(state.get("Status") or "unknown")[:32]}
                started_at = state.get("StartedAt")
                if isinstance(started_at, str) and started_at:
                    safe_state["StartedAt"] = started_at[:48]
                if health_data.get("Status"):
                    safe_state["Health"] = {"Status": str(health_data["Status"])[:32]}
                restarts = details.get("RestartCount")
                self.send_json(200, {
                    "Name": str(details.get("Name") or "")[:100],
                    "State": safe_state,
                    "RestartCount": restarts if isinstance(restarts, int) else None,
                })
                return

            self.deny()
        except Exception:
            self.send_json(503, {"error": "docker_engine_unavailable"})

    def version_string(self):
        return self.server_version


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 2375), Handler)
    server.daemon_threads = True
    server.serve_forever()
