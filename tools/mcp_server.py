"""MCP server for the PiCar-X: lets an AI agent (Claude Code, Claude Desktop, any MCP client) use the car.

Served by tools/web_control.py at POST http://<car>:8080/mcp (MCP "Streamable HTTP" transport, JSON responses,
no streaming, no sessions). It drives the same shared state as the website, so every safety rule of the website
applies: edge and obstacle stop, slow reversing, drive commands that expire.

Add it to Claude Code:  claude mcp add --transport http picarx http://picarx.local:8080/mcp
Protocol: https://modelcontextprotocol.io/specification/2025-06-18/basic/transports
"""
import base64
import json
import time
import urllib.request

import web_control as web

PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_SPEED = 40           # agents drive gently
MAX_SECONDS = 3.0        # one drive call moves at most this long, then the car stops

INSTRUCTIONS = """You control a small robot car (SunFounder PiCar-X) that drives on a table or floor in a family home,
often with a child watching. Be gentle: speeds 10-30, short drive calls, look before you drive.
Typical loop: car_status (distance, mode) -> camera_snapshot (see what is in front) -> drive for 0.5-2 s -> repeat.
The car stops by itself at table edges and in front of obstacles closer than 15 cm. The car speaks German.
Sound is off by default (set_mute) - ask the user before turning it on."""

MODES_HELP = {
    "manual": "drive yourself (drive tool, website joystick)", "line": "follow a black line on the floor",
    "obstacle": "drive around slowly and avoid obstacles", "voice": "German voice commands (links, rechts, ...)",
    "person": "follow a face", "object": "follow a coloured object (teach-in: hold it close, confirm)",
    "random": "random driving", "sing": "sing a song and dance", "identify": "name the objects it sees",
    "treasure": "game: the car asks for an object, the user brings it", "ki": "recognise classes taught by the user",
}

TOOLS = [
    {"name": "car_status",
     "description": "Current state: mode, distance to the nearest thing in front (cm, -1 = nothing), floor sensors, "
                    "battery, mute, what the current mode is doing, recognised objects. Cheap: call it often.",
     "inputSchema": {"type": "object", "properties": {}},
     "annotations": {"readOnlyHint": True}},
    {"name": "camera_snapshot",
     "description": "One JPEG picture from the car's camera (640x480), as seen from the car's head.",
     "inputSchema": {"type": "object", "properties": {}},
     "annotations": {"readOnlyHint": True}},
    {"name": "drive",
     "description": f"Drive for a short time, then stop. Switches to manual mode. speed > 0 forward, < 0 backward "
                    f"(reversing is always very slow); steer -100 full left .. 100 full right. At most "
                    f"{MAX_SECONDS:g} s and speed {MAX_SPEED} per call. Stops early at a table edge or an obstacle; "
                    f"the result says why.",
     "inputSchema": {"type": "object", "required": ["speed", "seconds"], "properties": {
         "speed": {"type": "number", "minimum": -MAX_SPEED, "maximum": MAX_SPEED, "description": "motor power %"},
         "steer": {"type": "number", "minimum": -100, "maximum": 100, "default": 0},
         "seconds": {"type": "number", "minimum": 0.1, "maximum": MAX_SECONDS}}}},
    {"name": "stop",
     "description": "Stop the car now and switch to manual mode.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "set_mode",
     "description": "Switch the car's mode. " + "; ".join(f"{k}: {v}" for k, v in MODES_HELP.items()) +
                    ". Modes other than manual can make the car drive by itself.",
     "inputSchema": {"type": "object", "required": ["mode"], "properties": {
         "mode": {"type": "string", "enum": list(MODES_HELP)}}}},
    {"name": "move_head",
     "description": "Turn the camera head. pan -90 (left) .. 90 (right), tilt -35 (down) .. 65 (up), 0/0 = straight.",
     "inputSchema": {"type": "object", "required": ["pan", "tilt"], "properties": {
         "pan": {"type": "number", "minimum": -90, "maximum": 90},
         "tilt": {"type": "number", "minimum": -35, "maximum": 65}}}},
    {"name": "say",
     "description": "Say a short German sentence through the car's speaker. Fails while the sound is muted.",
     "inputSchema": {"type": "object", "required": ["text"], "properties": {
         "text": {"type": "string", "maxLength": 200}}}},
    {"name": "set_mute",
     "description": "Turn all car sounds off (true) or on (false). Sound is off by default.",
     "inputSchema": {"type": "object", "required": ["muted"], "properties": {"muted": {"type": "boolean"}}}},
    {"name": "confirm",
     "description": "Press the website's confirm button: 'yes, that is it' in object mode, 'skip' in treasure mode.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "own_ai",
     "description": "The car's own AI (mode 'ki'): classes the user teaches by photos, recognised by similarity. "
                    "action list: classes, photo counts, latest recognition. add_class: new class (name). "
                    "capture: take `count` photos (1-30) of what the camera sees now for class `name`. "
                    "delete_class: remove a class and its photos. threshold: how similar a picture must be (0.3-0.95). "
                    "reaction: what the car does on recognition (name, bellen, miauen, nichts).",
     "inputSchema": {"type": "object", "required": ["action"], "properties": {
         "action": {"type": "string", "enum": ["list", "add_class", "capture", "delete_class", "threshold", "reaction"]},
         "name": {"type": "string", "maxLength": 30},
         "count": {"type": "integer", "minimum": 1, "maximum": 30, "default": 10},
         "value": {"type": "number"},
         "reaction": {"type": "string", "enum": ["name", "bellen", "miauen", "nichts"]}}},
     "annotations": {"destructiveHint": True}},
]


class ToolError(Exception):
    pass


def _status():
    with web._lock:
        s = {"mode": web._state["mode"], "battery": web._state["battery"], **web._state["telemetry"]}
    s["muted"] = web._muted()
    return s


def _text(obj):
    return {"content": [{"type": "text", "text": obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)}]}


def _snapshot():
    try:
        with urllib.request.urlopen(web.CAMERA, timeout=5) as r:
            buf = b""
            while len(buf) < 2_000_000:
                buf += r.read1(65536)
                start = buf.find(b"\xff\xd8")
                end = buf.find(b"\xff\xd9", start + 2) if start >= 0 else -1
                if end > 0:
                    return buf[start:end + 2]
    except OSError as e:
        raise ToolError(f"camera not ready: {e}")
    raise ToolError("no picture from the camera")


def _drive(speed, steer, seconds):
    speed = max(-MAX_SPEED, min(MAX_SPEED, float(speed)))
    steer = max(-100, min(100, float(steer)))
    seconds = max(0.1, min(MAX_SECONDS, float(seconds)))
    with web._lock:
        web._state["mode"] = "manual"
    reason, end = None, time.time() + seconds
    while time.time() < end:
        with web._lock:
            if web._state["mode"] != "manual":
                reason = "mode changed by someone else"
                break
            web._state["drive"] = (steer, speed)
            web._state["drive_ts"] = time.time()
        if speed > 0 and _blocked():
            reason = "stopped by the car's safety (edge or obstacle)"
            break
        time.sleep(0.1)
    with web._lock:
        web._state["drive"] = (0, 0)
        web._state["drive_ts"] = time.time()
    time.sleep(0.15)
    result = {"drove_seconds": round(seconds - max(0.0, end - time.time()), 2), "stopped_early": reason}
    return {**result, "status": _status()}


def _blocked():
    """Same rules as the website joystick: obstacle closer than 15 cm, or no floor under a sensor (table edge).
    The car's main loop enforces both anyway; this only lets the tool stop and explain why."""
    t = web._state["telemetry"]
    try:
        near = 0 < float(t.get("distance", -1)) < 15
        edge = any(float(g) < 60 for g in t.get("grayscale", []))    # floor ~1000, tape ~150, air ~13
        return near or edge
    except (TypeError, ValueError):
        return False


def _own_ai(args):
    import learn
    action, name = args.get("action"), str(args.get("name", ""))
    try:
        if action == "add_class":
            learn.add_class(name, args.get("reaction", "name"))
        elif action == "capture":
            for _ in range(int(args.get("count", 10))):
                learn.capture(name)
                time.sleep(0.3)
        elif action == "delete_class":
            learn.delete_class(name)
        elif action == "threshold":
            learn.set_threshold(args.get("value", 0.65))
        elif action == "reaction":
            learn.set_reaction(name, args.get("reaction"))
        elif action != "list":
            raise ToolError(f"unknown action {action}")
    except (ValueError, RuntimeError) as e:
        raise ToolError(str(e))
    return learn.info()


def _call(name, args):
    import modes
    if name == "car_status":
        return _text(_status())
    if name == "camera_snapshot":
        img = _snapshot()
        return {"content": [{"type": "image", "data": base64.b64encode(img).decode(), "mimeType": "image/jpeg"}]}
    if name == "drive":
        return _text(_drive(args.get("speed", 0), args.get("steer", 0), args.get("seconds", 1)))
    if name == "stop":
        with web._lock:
            web._state.update(mode="manual", drive=(0, 0), drive_ts=time.time())
        return _text("stopped")
    if name == "set_mode":
        mode = args.get("mode")
        if mode not in web.MODES:
            raise ToolError(f"mode must be one of {', '.join(web.MODES)}")
        with web._lock:
            web._state["mode"] = mode
        return _text({"mode": mode})
    if name == "move_head":
        with web._lock:
            web._state["head"] = (web._clamp(args.get("pan", 0), -90, 90), web._clamp(args.get("tilt", 0), -35, 65))
        return _text("ok")
    if name == "say":
        if modes.muted.is_set():
            raise ToolError("sound is muted; ask the user, then call set_mute with muted=false")
        modes.say(str(args.get("text", ""))[:200])
        return _text("said")
    if name == "set_mute":
        modes.set_muted(bool(args.get("muted", True)))
        return _text({"muted": modes.muted.is_set()})
    if name == "confirm":
        with web._lock:
            web._state["confirm"] = True
        return _text("ok")
    if name == "own_ai":
        return _text(_own_ai(args))
    raise KeyError(name)


def handle(msg):
    """One JSON-RPC message in, one response dict out (None for notifications)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
    method, mid, params = msg["method"], msg.get("id"), msg.get("params") or {}
    if mid is None:                       # notification (e.g. notifications/initialized): no answer
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    if method == "initialize":
        asked = params.get("protocolVersion")
        return ok({"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "picarx", "title": "PiCar-X robot car", "version": "1.0"},
                   "instructions": INSTRUCTIONS})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        try:
            return ok(_call(name, params.get("arguments") or {}))
        except KeyError:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {name}"}}
        except ToolError as e:
            return ok({"content": [{"type": "text", "text": str(e)}], "isError": True})
        except Exception as e:            # never take the car program down because of an agent call
            return ok({"content": [{"type": "text", "text": f"error: {e}"}], "isError": True})
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
