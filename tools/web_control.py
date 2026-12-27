"""Steering website for the PiCar-X, served by tools/app_control.py on port 8080.

Runs inside the app-control program, so the website, the phone app and the driving modes share one
Picarx and never fight over the motors. Open http://picarx.local:8080 on any phone, tablet or laptop.

Safety: drive commands expire after DRIVE_TIMEOUT seconds; the page resends them while you hold the
joystick, so a closed tab or a dropped Wi-Fi connection stops the car.
"""
import json
import os
import ssl
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8080
DRIVE_TIMEOUT = 0.5
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "index.html")
AGENT_GUIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "llms.txt")
CAMERA = "http://127.0.0.1:9000/mjpg"   # vilib's stream, passed through as /video (same origin, works over HTTPS)
# HTTPS turns on when these exist (see SETUP.md); otherwise plain HTTP
CERT_DIR = "/etc/picarx-web"
CERT, KEY = os.path.join(CERT_DIR, "cert.pem"), os.path.join(CERT_DIR, "key.pem")

# Battery: 2 Li-ion cells, 8.4 V full. Below about 6.4 V the Pi can reboot when the motors pull power.
BATTERY_FULL, BATTERY_EMPTY = 8.4, 6.4
BATTERY_LOW, BATTERY_CRITICAL = 7.0, 6.6

MODES = ("manual", "line", "obstacle", "voice", "person", "object", "random", "sing", "identify", "treasure", "ki")
EXTRA_MODES = ("voice", "person", "object", "random", "sing", "identify", "treasure", "ki")   # run by tools/modes.py

_lock = threading.Lock()
_state = {
    "mode": "manual",        # manual | line | obstacle
    "drive": (0, 0),         # (steer -100..100, speed -100..100)
    "drive_ts": 0.0,
    "head": None,            # (pan, tilt) waiting to be applied
    "telemetry": {},
    "confirm": False,        # "Ja" button for object following
    "battery": None,         # {"volts", "percent", "level": ok | low | critical}
}


def get_mode():
    with _lock:
        return _state["mode"]


def get_drive():
    """Latest (steer, speed) from the page, or None if it is older than DRIVE_TIMEOUT."""
    with _lock:
        if time.time() - _state["drive_ts"] > DRIVE_TIMEOUT:
            return None
        return _state["drive"]


def take_head():
    """New (pan, tilt) from the page since the last call, else None."""
    with _lock:
        head, _state["head"] = _state["head"], None
        return head


def take_confirm():
    """True once after the page's "Ja" button was pressed."""
    with _lock:
        c, _state["confirm"] = _state["confirm"], False
        return c


def set_telemetry(**values):
    with _lock:
        _state["telemetry"] = values


def _battery_watch():
    """Read the battery every 10 s. Other threads use the same chip, so single reads are sometimes junk
    (3 V, 85 V): take several, keep the believable ones and use the middle one."""
    from robot_hat import utils
    warned = None
    while True:
        reads, raw, err = [], [], None
        for _ in range(15):
            try:
                v = utils.get_battery_voltage()
                raw.append(round(v, 2))
                if 5.0 < v < 9.0:
                    reads.append(v)
            except Exception as e:
                err = e
            time.sleep(0.05)
        if len(reads) < 3:
            print("battery: no clear reading", raw[:8], repr(err), flush=True)
        if len(reads) >= 3:
            v = sorted(reads)[len(reads) // 2]
            pct = round(max(0, min(100, (v - BATTERY_EMPTY) / (BATTERY_FULL - BATTERY_EMPTY) * 100)))
            level = "critical" if v < BATTERY_CRITICAL else "low" if v < BATTERY_LOW else "ok"
            with _lock:
                _state["battery"] = {"volts": round(v, 2), "percent": pct, "level": level}
            if level == "critical" and warned != "critical":
                try:
                    import modes
                    modes.say("Mein Akku ist fast leer. Bitte lade mich auf.")
                except Exception:
                    pass
            warned = level
        time.sleep(10)


def _muted():
    try:
        import modes
        return modes.muted.is_set()
    except Exception:
        return True


def _clamp(v, lo, hi):
    return max(lo, min(hi, float(v)))


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):   # keep the service log quiet
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(PAGE, "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif self.path == "/llms.txt":
            with open(AGENT_GUIDE, "rb") as f:
                self._send(200, f.read(), "text/plain; charset=utf-8")
        elif self.path == "/mcp":
            self._send(405, {"error": "use POST (MCP Streamable HTTP, JSON responses only)"})
        elif self.path == "/video":
            self._video()
        elif self.path == "/api/ki":
            import learn
            self._send(200, learn.info())
        elif self.path == "/api/status":
            with _lock:
                self._send(200, {"mode": _state["mode"], "battery": _state["battery"], "muted": _muted(),
                                 **_state["telemetry"]})
        else:
            self._send(404, {"error": "not found"})

    def _video(self):
        try:
            upstream = urllib.request.urlopen(CAMERA, timeout=5)
        except OSError:
            return self._send(503, {"error": "camera not ready"})
        self.send_response(200)
        self.send_header("Content-Type", upstream.headers.get("Content-Type", "multipart/x-mixed-replace"))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            while True:
                chunk = upstream.read1(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass                                  # viewer closed the page
        finally:
            upstream.close()

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._send(400, {"error": "bad json"})
        if self.path == "/mcp":
            return self._mcp(body)
        if self.path.startswith("/api/ki/"):
            return self._ki(self.path[len("/api/ki/"):], body)
        with _lock:
            if self.path == "/api/drive":
                _state["drive"] = (_clamp(body.get("steer", 0), -100, 100), _clamp(body.get("speed", 0), -100, 100))
                _state["drive_ts"] = time.time()
            elif self.path == "/api/head":
                _state["head"] = (_clamp(body.get("pan", 0), -90, 90), _clamp(body.get("tilt", 0), -35, 65))
            elif self.path == "/api/mode":
                mode = body.get("mode")
                if mode not in MODES:
                    return self._send(400, {"error": f"mode must be one of {', '.join(MODES)}"})
                _state["mode"] = mode
            elif self.path == "/api/mute":
                import modes
                modes.set_muted(bool(body.get("muted", True)))
            elif self.path == "/api/confirm":
                _state["confirm"] = True
            elif self.path == "/api/stop":
                _state["mode"] = "manual"
                _state["drive"] = (0, 0)
                _state["drive_ts"] = time.time()
            else:
                return self._send(404, {"error": "not found"})
            self._send(200, {"ok": True, "mode": _state["mode"]})


    def _mcp(self, body):
        """MCP endpoint for AI agents (tools/mcp_server.py)."""
        import mcp_server
        origin = self.headers.get("Origin")
        if origin and origin.split("://")[-1] != self.headers.get("Host", ""):
            return self._send(403, {"error": "cross-origin MCP requests are not allowed"})
        replies = [r for r in (mcp_server.handle(m) for m in (body if isinstance(body, list) else [body])) if r]
        if not replies:
            self.send_response(202)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self._send(200, replies if isinstance(body, list) else replies[0])

    def _ki(self, action, body):
        """Own AI ("Eigene KI"): classes, photos, threshold. See tools/learn.py."""
        import learn
        name = str(body.get("name", ""))
        try:
            if action == "class":
                name = learn.add_class(name, body.get("reaction", "name"))
            elif action == "reaction":
                learn.set_reaction(name, body.get("reaction"))
            elif action == "capture":
                learn.capture(name)
            elif action == "undo":
                learn.undo(name)
            elif action == "delete":
                learn.delete_class(name)
            elif action == "threshold":
                learn.set_threshold(body.get("value", 0.65))
            else:
                return self._send(404, {"error": "not found"})
        except (ValueError, RuntimeError) as e:
            return self._send(400, {"error": str(e)})
        self._send(200, learn.info())


def start():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), _Handler)
    scheme = "http"
    if os.path.exists(CERT) and os.path.exists(KEY):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(CERT, KEY)
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        scheme = "https"
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=_battery_watch, daemon=True).start()
    print(f"steering website on {scheme}://<car>:{PORT}")
    return server
