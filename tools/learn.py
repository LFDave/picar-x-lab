"""Teach the PiCar-X your own things (your pet, a toy, a box) and let it recognise them: "Eigene KI".

How it works ("how similar is it?" instead of a trained classifier):
  1. An image model (Google's MobileNetV3 image embedder) turns each picture into 1024 numbers that describe it.
  2. Taking photos of a class stores those numbers. That *is* the training: no retraining, so classes can be
     added at any time, and a single class works.
  3. For each camera picture the car measures how close it is to the stored photos of every class (cosine
     similarity, 0..1). The closest class wins if it is closer than the threshold, otherwise "unbekannt".

Everything stays on the car. Photos are kept (small JPEGs) so bad ones can be deleted and the numbers can be
recomputed if the image model ever changes. Data: /home/picaradm/picarx-ki/<class>/*.jpg and settings.json.
"""
import json
import os
import re
import shutil
import threading
import time

MODEL = "/opt/picarx-ki/mobilenet_v3_small_embedder.tflite"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/image_embedder/"
             "mobilenet_v3_small/float32/latest/mobilenet_v3_small.tflite")
DATA = "/home/picaradm/picarx-ki"
SETTINGS = os.path.join(DATA, "settings.json")
REACTIONS = ("bellen", "miauen", "name", "nichts")     # what the car does when it recognises a class
TOP_K = 3                                               # a class's score: mean of its 3 closest photos

_lock = threading.RLock()            # guards the model and the stored examples
_enabled = threading.Event()
_frame_source = None
_interp = None
_vectors = {}                        # class -> list of (filename, numpy vector)
_settings = {"threshold": 0.65, "reactions": {}}
_result = {"label": None, "score": 0.0, "scores": {}}


def _safe_name(name):
    name = re.sub(r"[^\w äöüÄÖÜß-]", "", str(name)).strip()[:30]
    return name


def _load_model():
    global _interp
    from ai_edge_litert.interpreter import Interpreter
    if not os.path.exists(MODEL):
        import urllib.request
        os.makedirs(os.path.dirname(MODEL), exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, MODEL)
    _interp = Interpreter(MODEL, num_threads=2)
    _interp.allocate_tensors()


def _embed(img):
    """1024 numbers describing the centre square of a BGR camera frame, scaled to length 1."""
    import cv2
    import numpy as np
    h, w = img.shape[:2]
    s = min(h, w)
    y, x = (h - s) // 2, (w - s) // 2
    rgb = cv2.cvtColor(cv2.resize(img[y:y + s, x:x + s], (224, 224)), cv2.COLOR_BGR2RGB)
    with _lock:
        _interp.set_tensor(_interp.get_input_details()[0]["index"], (rgb.astype(np.float32) / 255)[None])
        _interp.invoke()
        v = _interp.get_tensor(_interp.get_output_details()[0]["index"])[0].copy()
    return v / (np.linalg.norm(v) + 1e-9)


def _frame():
    img = _frame_source() if _frame_source else None
    return img if img is not None and hasattr(img, "shape") else None


def _load():
    """Read settings and recompute the numbers for every stored photo."""
    import cv2
    os.makedirs(DATA, exist_ok=True)
    if os.path.exists(SETTINGS):
        with open(SETTINGS) as f:
            _settings.update(json.load(f))
    for cls in sorted(os.listdir(DATA)):
        folder = os.path.join(DATA, cls)
        if not os.path.isdir(folder):
            continue
        _vectors[cls] = []
        for fn in sorted(os.listdir(folder)):
            img = cv2.imread(os.path.join(folder, fn))
            if img is not None:
                _vectors[cls].append((fn, _embed(img)))
    print(f"own AI ready: {', '.join(f'{c} ({len(v)})' for c, v in _vectors.items()) or 'no classes yet'}", flush=True)


def _save_settings():
    with open(SETTINGS, "w") as f:
        json.dump(_settings, f, ensure_ascii=False, indent=1)


def _worker():
    _load_model()
    _load()
    while True:
        if not _enabled.wait(timeout=1):
            continue
        img = _frame()
        if img is not None:
            recognise(img)
        time.sleep(0.25)


# ------------------------------------------------------------------ public API
def init(frame_source):
    """frame_source: function returning the current camera frame (numpy BGR). Starts the background thread."""
    global _frame_source
    _frame_source = frame_source
    threading.Thread(target=_worker, daemon=True).start()


def enable(on=True):
    (_enabled.set if on else _enabled.clear)()
    if not on:
        _result.update(label=None, score=0.0, scores={})


def ready():
    return _interp is not None


def recognise(img):
    import numpy as np
    v = _embed(img)
    scores = {}
    with _lock:
        for cls, items in _vectors.items():
            if items:
                sims = np.sort(np.array([vec @ v for _, vec in items]))[::-1][:TOP_K]
                scores[cls] = round(float(sims.mean()), 3)
    best = max(scores, key=scores.get) if scores else None
    label = best if best and scores[best] >= _settings["threshold"] else None
    _result.update(label=label, score=scores.get(best, 0.0), scores=scores)
    return label


def result():
    """Latest recognition: {"label": class or None (= unbekannt), "score", "scores": {class: 0..1}}."""
    return dict(_result)


def info():
    with _lock:
        classes = [{"name": c, "count": len(items), "reaction": _settings["reactions"].get(c, "name")}
                   for c, items in _vectors.items()]
    return {"classes": classes, "threshold": _settings["threshold"], "ready": ready(), **result()}


def add_class(name, reaction="name"):
    name = _safe_name(name)
    if not name:
        raise ValueError("Name fehlt")
    with _lock:
        os.makedirs(os.path.join(DATA, name), exist_ok=True)
        _vectors.setdefault(name, [])
        _settings["reactions"].setdefault(name, reaction if reaction in REACTIONS else "name")
        _save_settings()
    return name


def set_reaction(name, reaction):
    if name in _vectors and reaction in REACTIONS:
        with _lock:
            _settings["reactions"][name] = reaction
            _save_settings()


def reaction(name):
    return _settings["reactions"].get(name, "name")


def set_threshold(value):
    with _lock:
        _settings["threshold"] = round(max(0.3, min(0.95, float(value))), 2)
        _save_settings()


def capture(name):
    """Take one photo from the camera for this class. Returns the new number of photos."""
    import cv2
    if name not in _vectors:
        raise ValueError("Klasse unbekannt")
    img = _frame()
    if img is None or not ready():
        raise RuntimeError("Kamera oder Modell noch nicht bereit")
    img = img.copy()
    v = _embed(img)
    fn = f"{time.strftime('%Y%m%d-%H%M%S')}-{int(time.time() * 1000) % 1000:03d}.jpg"
    cv2.imwrite(os.path.join(DATA, name, fn), cv2.resize(img, (320, 240)), [cv2.IMWRITE_JPEG_QUALITY, 85])
    with _lock:
        _vectors[name].append((fn, v))
        return len(_vectors[name])


def undo(name):
    """Delete the newest photo of a class (for a blurry or wrong one)."""
    with _lock:
        if _vectors.get(name):
            fn, _ = _vectors[name].pop()
            try:
                os.remove(os.path.join(DATA, name, fn))
            except FileNotFoundError:
                pass


def delete_class(name):
    with _lock:
        if name in _vectors:
            del _vectors[name]
            _settings["reactions"].pop(name, None)
            _save_settings()
            shutil.rmtree(os.path.join(DATA, name), ignore_errors=True)
