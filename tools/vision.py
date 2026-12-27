"""Object recognition for the PiCar-X: which everyday objects are in the camera picture, with German names.

Uses the SSD MobileNet model that SunFounder's vilib installs (/opt/vilib/detect.tflite, trained on the COCO
dataset: 80 kinds of objects such as person, cup, bottle, banana, teddy bear) and Google's LiteRT runtime
(`pip install ai-edge-litert`). Runs in its own thread on the camera frames, about 4 times a second, only
while a mode has switched it on.
"""
import threading
import time

MODEL = "/opt/vilib/detect.tflite"
LABELS = "/opt/vilib/coco_labels.txt"
MIN_SCORE = 0.5            # how sure the model must be (0..1)

# English COCO name -> (German with article, as in "Ich sehe ...", short German name)
GERMAN = {
    "person": ("einen Menschen", "Mensch"), "bicycle": ("ein Fahrrad", "Fahrrad"), "car": ("ein Auto", "Auto"),
    "motorcycle": ("ein Motorrad", "Motorrad"), "airplane": ("ein Flugzeug", "Flugzeug"), "bus": ("einen Bus", "Bus"),
    "train": ("einen Zug", "Zug"), "truck": ("einen Lastwagen", "Lastwagen"), "boat": ("ein Boot", "Boot"),
    "traffic light": ("eine Ampel", "Ampel"), "fire hydrant": ("einen Hydranten", "Hydrant"),
    "stop sign": ("ein Stoppschild", "Stoppschild"), "parking meter": ("eine Parkuhr", "Parkuhr"),
    "bench": ("eine Bank", "Bank"), "bird": ("einen Vogel", "Vogel"), "cat": ("eine Katze", "Katze"),
    "dog": ("einen Hund", "Hund"), "horse": ("ein Pferd", "Pferd"), "sheep": ("ein Schaf", "Schaf"),
    "cow": ("eine Kuh", "Kuh"), "elephant": ("einen Elefanten", "Elefant"), "bear": ("einen Bären", "Bär"),
    "zebra": ("ein Zebra", "Zebra"), "giraffe": ("eine Giraffe", "Giraffe"), "backpack": ("einen Rucksack", "Rucksack"),
    "umbrella": ("einen Regenschirm", "Regenschirm"), "handbag": ("eine Handtasche", "Handtasche"),
    "tie": ("eine Krawatte", "Krawatte"), "suitcase": ("einen Koffer", "Koffer"), "frisbee": ("ein Frisbee", "Frisbee"),
    "skis": ("Skier", "Skier"), "snowboard": ("ein Snowboard", "Snowboard"), "sports ball": ("einen Ball", "Ball"),
    "kite": ("einen Drachen", "Drachen"), "baseball bat": ("einen Baseballschläger", "Baseballschläger"),
    "baseball glove": ("einen Baseballhandschuh", "Baseballhandschuh"), "skateboard": ("ein Skateboard", "Skateboard"),
    "surfboard": ("ein Surfbrett", "Surfbrett"), "tennis racket": ("einen Tennisschläger", "Tennisschläger"),
    "bottle": ("eine Flasche", "Flasche"), "wine glass": ("ein Weinglas", "Weinglas"), "cup": ("eine Tasse", "Tasse"),
    "fork": ("eine Gabel", "Gabel"), "knife": ("ein Messer", "Messer"), "spoon": ("einen Löffel", "Löffel"),
    "bowl": ("eine Schüssel", "Schüssel"), "banana": ("eine Banane", "Banane"), "apple": ("einen Apfel", "Apfel"),
    "sandwich": ("ein Sandwich", "Sandwich"), "orange": ("eine Orange", "Orange"), "broccoli": ("einen Brokkoli", "Brokkoli"),
    "carrot": ("eine Karotte", "Karotte"), "hot dog": ("einen Hotdog", "Hotdog"), "pizza": ("eine Pizza", "Pizza"),
    "donut": ("einen Donut", "Donut"), "cake": ("einen Kuchen", "Kuchen"), "chair": ("einen Stuhl", "Stuhl"),
    "couch": ("ein Sofa", "Sofa"), "potted plant": ("eine Topfpflanze", "Pflanze"), "bed": ("ein Bett", "Bett"),
    "dining table": ("einen Tisch", "Tisch"), "toilet": ("eine Toilette", "Toilette"), "tv": ("einen Fernseher", "Fernseher"),
    "laptop": ("einen Laptop", "Laptop"), "mouse": ("eine Computermaus", "Maus"),
    "remote": ("eine Fernbedienung", "Fernbedienung"), "keyboard": ("eine Tastatur", "Tastatur"),
    "cell phone": ("ein Handy", "Handy"), "microwave": ("eine Mikrowelle", "Mikrowelle"), "oven": ("einen Ofen", "Ofen"),
    "toaster": ("einen Toaster", "Toaster"), "sink": ("ein Waschbecken", "Waschbecken"),
    "refrigerator": ("einen Kühlschrank", "Kühlschrank"), "book": ("ein Buch", "Buch"), "clock": ("eine Uhr", "Uhr"),
    "vase": ("eine Vase", "Vase"), "scissors": ("eine Schere", "Schere"), "teddy bear": ("einen Teddybären", "Teddy"),
    "hair drier": ("einen Föhn", "Föhn"), "toothbrush": ("eine Zahnbürste", "Zahnbürste"),
}

_lock = threading.Lock()
_enabled = threading.Event()
_results = []              # list of {"name", "de", "short", "score", "box": [x0, y0, x1, y1] as 0..1}
_frame_source = None


def _load_labels():
    labels = {}
    with open(LABELS) as f:
        for line in f:
            parts = line.strip().split(maxsplit=1)
            if len(parts) == 2:
                labels[int(parts[0])] = parts[1].strip()
    return labels


def _worker():
    import cv2
    import numpy as np
    from ai_edge_litert.interpreter import Interpreter
    it = Interpreter(MODEL, num_threads=2)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    _, h, w, _ = inp["shape"]
    out = it.get_output_details()
    labels = _load_labels()
    print("object recognition ready", flush=True)
    while True:
        if not _enabled.wait(timeout=1):
            continue
        img = _frame_source() if _frame_source else None
        if img is None or not hasattr(img, "shape"):
            time.sleep(0.2)
            continue
        rgb = cv2.cvtColor(cv2.resize(img, (w, h)), cv2.COLOR_BGR2RGB)   # vilib frames are in BGR order
        it.set_tensor(inp["index"], np.expand_dims(rgb, 0).astype(np.uint8))
        it.invoke()
        boxes, classes, scores = (it.get_tensor(out[i]["index"])[0] for i in range(3))
        found = []
        for box, cls, score in zip(boxes, classes, scores):
            name = labels.get(int(cls))
            if score < MIN_SCORE or name not in GERMAN:
                continue
            y0, x0, y1, x1 = (float(max(0.0, min(1.0, v))) for v in box)
            found.append({"name": name, "de": GERMAN[name][0], "short": GERMAN[name][1],
                          "score": round(float(score), 2), "box": [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)]})
        with _lock:
            _results[:] = found
        time.sleep(0.15)


def init(frame_source):
    """frame_source: a function that returns the current camera frame (numpy BGR image)."""
    global _frame_source
    _frame_source = frame_source
    threading.Thread(target=_worker, daemon=True).start()


def enable(on=True):
    if on:
        _enabled.set()
    else:
        _enabled.clear()
        with _lock:
            _results.clear()


def results():
    """Objects seen in the latest frame (empty while switched off)."""
    with _lock:
        return [dict(r) for r in _results]
