"""Test webhook receiver: records Zammad's webhook calls and checks their HMAC signatures.

POST <any path>    record the call (headers, body, which signatures verify under
                   ZAMMAD_WEBHOOK_SECRET); answers 200
GET  /received     the recorded calls, JSON
DELETE /received   forget them
GET  /health       ok

Signatures checked as the app's ZammadEvent.verify does: X-Hub-Signature-256 = sha256=<hex HMAC
of the raw body>; X-Hub-Signature (sha1) is recorded too. Standard library only.
"""

import hashlib
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

SECRET = os.environ.get("ZAMMAD_WEBHOOK_SECRET", "").encode()
CALLS: list[dict] = []
LOCK = Lock()


def check(header: str | None, algo, body: bytes) -> bool:
    if not SECRET or not header:
        return False
    given = header.split("=", 1)[1] if "=" in header else header
    expected = hmac.new(SECRET, body, algo).hexdigest()
    return hmac.compare_digest(expected, given.strip().lower())


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, payload) -> None:
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        if self.path == "/health":
            return self._send(200, {"ok": True, "secret_set": bool(SECRET)})
        if self.path == "/received":
            with LOCK:
                return self._send(200, list(CALLS))
        return self._send(404, {"error": "not found"})

    def do_DELETE(self):  # noqa: N802
        if self.path == "/received":
            with LOCK:
                CALLS.clear()
            return self._send(200, {"cleared": True})
        return self._send(404, {"error": "not found"})

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        with LOCK:
            sha1 = self.headers.get("X-Hub-Signature")
            sha256 = self.headers.get("X-Hub-Signature-256")
            try:
                parsed = json.loads(body)
            except ValueError:
                parsed = None
            CALLS.append({
                "path": self.path,
                "headers": {k: v for k, v in self.headers.items()
                            if k.lower().startswith(("x-", "content-type", "user-agent"))},
                "sha1_valid": check(sha1, hashlib.sha1, body),
                "sha256_valid": check(sha256, hashlib.sha256, body),
                "json": parsed,
                "raw": body.decode(errors="replace")[:20000],
            })
        print(f"POST {self.path} {len(body)} bytes sha256={'ok' if CALLS[-1]['sha256_valid'] else 'BAD'}")
        return self._send(200, {"ok": True})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("RECEIVER_PORT", "8000"))
    print(f"webhook receiver on :{port} (secret {'set' if SECRET else 'NOT set'})")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
