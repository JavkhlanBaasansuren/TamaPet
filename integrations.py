# -*- coding: utf-8 -*-
"""
TamaPet-ийн жижиг HTTP API (127.0.0.1): бусад програм (жишээ нь MT5 EA, өөрийн скрипт) тэжээврээр ярина.
Бүх үйл явдал `bus` (queue.Queue) руу {"kind": say|good|bad|alert, "text": ..., "source": ...} хэлбэрээр орно.
"""
import json
import os
import secrets
import socketserver
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_CONFIG = {
    "http_api": {"enabled": True, "port": 7777, "token": None},
    # Open-Meteo (түлхүүргүй). Асаавал эдгээр координат api.open-meteo.com руу явна.
    "weather": {"enabled": False, "city": "Улаанбаатар", "lat": 47.92, "lon": 106.92},
}


def save_config(path, cfg):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
# Өмнөх хувилбарын ажлын интеграцуудын түлхүүрүүд — config.json-оос цэвэрлэнэ
OBSOLETE_KEYS = ("worklog_reminder", "log_watchers", "git_watchers", "jenkins", "jira", "command_watchers",
                 "share_alerts_with_claude")


def load_config(path):
    """config.json-г уншина; байхгүй бол үүсгэнэ. HTTP token байхгүй бол санамсаргүй үүсгэнэ."""
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    changed = False
    try:
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
        cfg.update(saved)
        changed = any(k not in saved for k in DEFAULT_CONFIG)
    except FileNotFoundError:
        changed = True
    for k in OBSOLETE_KEYS:
        if cfg.pop(k, None) is not None:
            changed = True
    if not cfg.get("http_api", {}).get("token"):
        cfg.setdefault("http_api", {})["token"] = secrets.token_urlsafe(16)
        changed = True
    if changed:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
    return cfg


class _Handler(BaseHTTPRequestHandler):
    server_version = "TamaPet"

    def log_message(self, *args):  # консол руу бичихгүй
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _query(self):
        return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

    def _authorized(self):
        token = self.server.token
        if not token:
            return True
        given = self.headers.get("X-TamaPet-Token") or (self._query().get("token") or [None])[0]
        return given is not None and secrets.compare_digest(str(given), token)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/status":
            if not self._authorized():
                return self._send(401, {"error": "token"})
            return self._send(200, self.server.status_fn())
        return self._send(404, {"error": "POST /say | /good | /bad | /alert, GET /status"})

    def do_POST(self):
        kind = urllib.parse.urlparse(self.path).path.strip("/")
        if kind not in ("say", "good", "bad", "alert"):
            return self._send(404, {"error": "unknown endpoint"})
        if not self._authorized():
            return self._send(401, {"error": "token"})
        try:
            n = min(int(self.headers.get("Content-Length") or 0), 8192)
        except ValueError:
            n = 0
        raw = self.rfile.read(n).decode("utf-8", "replace").strip("\x00 \r\n") if n > 0 else ""
        text = ""
        try:
            if raw.startswith("{"):
                text = str(json.loads(raw).get("text", ""))
            elif raw:
                q = urllib.parse.parse_qs(raw)
                text = (q.get("text") or [raw])[0]
        except Exception:
            return self._send(400, {"error": "body"})
        if not text:
            text = (self._query().get("text") or [""])[0]
        text = text.strip()
        if not text:
            return self._send(400, {"error": "text хоосон"})
        self.server.bus.put({"kind": kind, "text": text[:300], "source": "http"})
        return self._send(200, {"ok": True})


class _Server(ThreadingHTTPServer):
    """HTTPServer.server_bind() нь socket.getfqdn() дууддаг. macOS дээр энэ нь локал сүлжээнд (mDNS) хайлт хийж
    "Local Network" зөвшөөрлийн асуулт гаргаад, хариулах хүртэл тэжээврийн цонх гарахгүй түгжинэ. Тиймээс алгасна."""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        host, port = self.server_address[:2]
        self.server_name, self.server_port = host, port


class HttpApi:
    def __init__(self, cfg, bus, status_fn):
        self.cfg, self.bus, self.status_fn = cfg, bus, status_fn
        self.server = None

    def start(self):
        c = self.cfg.get("http_api", {})
        if not c.get("enabled", True):
            return
        try:
            self.server = _Server(("127.0.0.1", int(c.get("port", 7777))), _Handler)
        except OSError as e:
            self.bus.put({"kind": "say", "source": "http",
                          "text": f"HTTP API асаж чадсангүй (порт {c.get('port')}): {e.strerror}"})
            return
        self.server.token = c.get("token")
        self.server.bus = self.bus
        self.server.status_fn = self.status_fn
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True, name="tamapet-http").start()

    def stop(self):
        if self.server:
            self.server.shutdown()
