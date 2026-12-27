"""Extra driving modes for the PiCar-X, run by tools/app_control.py (one step per main-loop pass).

Modes: voice control, random driving, singing, person following, object following,
"Was ist das?" (names the objects it sees), the game "Schatzsuche" (bring me a ...) and
"Eigene KI" (recognises classes you teach it on the website, see tools/learn.py).
Everything the car says is German (Piper voice "de_DE-thorsten-medium").
Safety in every driving mode: stop at a table edge and for obstacles, and say "Gestoppt, <Grund>".
"""
import glob
import json
import math
import os
import queue
import random
import subprocess
import tempfile
import threading
import time

import learn
import vision

VOICE = "de_DE-thorsten-medium"
SONG_DIR = "/home/picaradm/songs"         # put .mp3/.wav files here for the singing mode
REVERSE_SPEED = 10                       # reversing is always very slow (slowest reliable speed)
COMMANDS = ["links", "rechts", "geradeaus", "rückwärts", "zurück", "stopp", "halt", "ja", "nein", "weiter"]

px = None          # set by init()
Vilib = None
_status = "bereit"


def status():
    """Short German text for the website: what the current mode is doing."""
    return _status


def _set_status(text):
    global _status
    _status = text


# ---------------------------------------------------------------- speech out (queued, one at a time)
_speech = queue.Queue()
speaking = threading.Event()


muted = threading.Event()
muted.set()                              # sound is off until someone turns it on (website button)


def set_muted(on):
    """Mute or unmute every sound of the car: speech, songs, fanfares, the horn."""
    if on:
        muted.set()
        while not _speech.empty():
            try:
                _speech.get_nowait()
            except queue.Empty:
                break
        subprocess.run(["pkill", "-f", "picarx-song"], check=False)
    else:
        muted.clear()


def say(text):
    """Say something in German without blocking the driving loop (silent while muted)."""
    if not muted.is_set():
        _speech.put(text)


def _speaker():
    from picarx.tts import Piper
    tts = Piper()
    tts.set_model(VOICE)
    while True:
        text = _speech.get()
        speaking.set()
        try:
            tts.say(text)
        except Exception as e:
            print(f"say failed: {e}")
        finally:
            if _speech.empty():
                time.sleep(1.0)              # let the room (and the speaker echo) go quiet
                _clear_heard()
                speaking.clear()


# ---------------------------------------------------------------- speech in (only listens when a mode wants it)
listening = threading.Event()
_heard = queue.Queue()


def _listener():
    import vosk
    import sounddevice as sd
    from picarx.stt import Vosk
    stt = Vosk(language="de")                # downloads the model the first time
    rate = int(sd.query_devices(kind="input")["default_samplerate"])
    grammar = json.dumps(COMMANDS + ["[unk]"], ensure_ascii=False)
    rec = vosk.KaldiRecognizer(vosk.Model(str(stt.get_model_path("de"))), rate, grammar)
    audio = queue.Queue()
    import numpy as np
    peak, last_report = 0, time.time()
    print(f"listener ready ({rate} Hz)", flush=True)
    with sd.RawInputStream(samplerate=rate, blocksize=4000, dtype="int16", channels=1,
                           callback=lambda data, *_: audio.put(bytes(data))):
        while True:
            data = audio.get()
            if not listening.is_set() or speaking.is_set():
                rec.Reset()
                continue
            peak = max(peak, int(np.abs(np.frombuffer(data, np.int16)).max()))
            if time.time() - last_report > 3:
                print(f"listening, mic peak level {peak}", flush=True)
                peak, last_report = 0, time.time()
            # React to the in-progress (partial) result: background noise on the car means vosk
            # rarely detects the silence it needs to finish a sentence.
            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result()).get("text", "")
            else:
                text = json.loads(rec.PartialResult()).get("partial", "")
            found = [w for w in text.split() if w in COMMANDS]
            if found:
                print(f"heard: {text}", flush=True)
                _heard.put(found[-1])
                rec.Reset()                  # start fresh for the next command


def heard():
    """Next recognised command word, or None."""
    try:
        return _heard.get_nowait()
    except queue.Empty:
        return None


def _clear_heard():
    while heard():
        pass


# ---------------------------------------------------------------- safety shared by the driving modes
_said = {}


def _once(key, text):
    """Say text only when this situation is new (key not already active)."""
    if not _said.get(key):
        _said[key] = True
        say(text)


def _clear(key):
    _said[key] = False


def safe_forward(speed, distance, grayscale, obstacle_cm=20):
    """Drive forward unless there's an edge or an obstacle. Returns False when it had to stop."""
    if px.get_cliff_status(grayscale):
        px.stop(); _once("edge", "Gestoppt, Kante erkannt"); return False
    _clear("edge")
    if 0 < distance < obstacle_cm:
        px.stop(); _once("obstacle", "Gestoppt, Hindernis erkannt"); return False
    _clear("obstacle")
    px.forward(speed)
    return True


# ---------------------------------------------------------------- modes
_mode = None
_state = {}


def start(mode):
    """Called once when a mode is switched on."""
    global _mode, _state
    stop()
    _mode, _state = mode, {"t0": time.time()}
    _said.clear()
    _clear_heard()
    if mode == "voice":
        listening.set()
        say("Sprachsteuerung. Sag links, rechts, geradeaus, zurück oder stopp.")
        _set_status("höre zu")
        _state["cmd"] = "stopp"
    elif mode == "random":
        say("Zufallsfahrt")
        _set_status("fahre herum")
    elif mode == "sing":
        _set_status("singe")
        _state["thread"] = threading.Thread(target=_sing, daemon=True)
        _state["thread"].start()
    elif mode == "person":
        Vilib.face_detect_switch(True)
        say("Personen folgen. Ich suche ein Gesicht.")
        _set_status("suche ein Gesicht")
        px.set_cam_tilt_angle(15)
    elif mode == "identify":
        vision.enable()
        say("Was ist das? Zeig mir Sachen, ich sage dir, was ich sehe.")
        _set_status("schaue")
        _state.update(said_at={}, history=[])
    elif mode == "treasure":
        vision.enable()
        listening.set()
        say("Schatzsuche! Ich nenne dir einen Gegenstand. Bring ihn mir und halte ihn vor meine Kamera. "
            "Sag weiter, wenn du ihn nicht findest.")
        _state.update(round=0, points=0, target=None, history=[], wrong_said=set(), next_at=time.time() + 9)
        _set_status("Schatzsuche startet")
    elif mode == "ki":
        learn.enable()
        say("Eigene KI. Bring mir etwas bei: gib einer Klasse einen Namen und mach Fotos.")
        _state.update(history=[], said_at={})
        _set_status("schaue")
    elif mode == "object":
        listening.set()
        say("Objekt folgen. Halte das Objekt nah vor die Kamera.")
        _set_status("halte das Objekt nah vor die Kamera")
        _state.update(phase="identify", next_ask=time.time() + 4, color=None)
        px.set_cam_tilt_angle(0)


def stop():
    """Called when a mode is switched off."""
    global _mode
    listening.clear()
    if _mode == "person":
        Vilib.face_detect_switch(False)
    if _mode == "object":
        Vilib.color_detect("close")
    if _mode in ("identify", "treasure"):
        vision.enable(False)
    if _mode == "ki":
        learn.enable(False)
    if _mode == "sing":
        _state["stop_song"] = True
        subprocess.run(["pkill", "-f", "picarx-song"], check=False)
    px.stop()
    px.set_dir_servo_angle(0)
    px.set_cam_pan_angle(0)
    px.set_cam_tilt_angle(0)
    _mode = None
    _set_status("bereit")


def step(distance, grayscale):
    """One pass of the active mode; called many times per second by the main loop."""
    {"voice": _voice, "random": _random, "person": _person, "object": _object,
     "identify": _identify, "treasure": _treasure, "ki": _ki}.get(_mode, lambda *a: None)(distance, grayscale)


# --- voice control
def _voice(distance, grayscale):
    word = heard()
    if word:
        word = {"zurück": "rückwärts", "halt": "stopp"}.get(word, word)
        if word in ("links", "rechts", "geradeaus", "rückwärts", "stopp"):
            _state["cmd"] = word
            _set_status(f"gehört: {word}")
    cmd = _state["cmd"]
    if cmd == "stopp":
        px.stop(); return
    if cmd == "rückwärts":
        px.set_dir_servo_angle(0); px.backward(REVERSE_SPEED); return
    px.set_dir_servo_angle({"links": -30, "rechts": 30}.get(cmd, 0))
    if not safe_forward(20, distance, grayscale):
        _state["cmd"] = "stopp"             # wait for the next command after a stop


# --- random driving
def _random(distance, grayscale):
    now = time.time()
    if _state.get("backing_until", 0) > now:
        return                               # still reversing out of a stop
    if now > _state.get("next_turn", 0):
        px.set_dir_servo_angle(random.choice([-25, -12, 0, 0, 12, 25]))
        _state["next_turn"] = now + random.uniform(1, 3)
    if not safe_forward(15, distance, grayscale, obstacle_cm=25):
        # back up while turning, then pick a new direction
        px.set_dir_servo_angle(random.choice([-30, 30]))
        px.backward(REVERSE_SPEED)
        _state["backing_until"] = now + 1.2
        _state["next_turn"] = now + 1.2
        _clear("edge"); _clear("obstacle")


# --- person following (face detection)
def _person(distance, grayscale):
    p = Vilib.detect_obj_parameter
    if p.get("human_n", 0) > 0:
        _state["seen"] = time.time()
        _clear("lost")
        x, w = p["human_x"], p["human_w"]
        _set_status(f"folge einem Gesicht ({w} px)")
        px.set_dir_servo_angle(max(-30, min(30, (x - 320) / 320 * 30)))
        if w < 70:
            safe_forward(18, distance, grayscale, obstacle_cm=30)
        elif w > 120:
            px.backward(REVERSE_SPEED)       # too close: back off slowly
        else:
            px.stop()
    elif time.time() - _state.get("seen", 0) > 1.5:
        px.stop()
        _set_status("suche ein Gesicht")
        _once("lost", "Ich sehe niemanden")


# --- object following with teach-in
# German word forms: (ein ...es Objekt, dem ...en Objekt, etwas ...es)
GERMAN = {"red": ("rotes", "roten", "Rotes"), "orange": ("oranges", "orangen", "Oranges"),
          "yellow": ("gelbes", "gelben", "Gelbes"), "green": ("grünes", "grünen", "Grünes"),
          "blue": ("blaues", "blauen", "Blaues"), "purple": ("lila", "lila", "Lila"),
          "magenta": ("pinkes", "pinken", "Pinkes")}
# (spoken colour, vilib detection range, hue from, hue to); pinkish red is still called red
HUES = [("red", "red", 0, 8), ("orange", "orange", 9, 18), ("yellow", "yellow", 19, 40), ("green", "green", 41, 85),
        ("blue", "blue", 86, 125), ("purple", "purple", 126, 150), ("magenta", "magenta", 151, 157),
        ("red", "magenta", 158, 168), ("red", "red", 169, 180)]


def _center_color():
    """(colour name, vilib detection range) of the middle of the camera picture, or None."""
    import cv2
    import numpy as np
    img = Vilib.img
    if img is None or not hasattr(img, "shape"):
        return None
    h, w = img.shape[:2]
    patch = img[2 * h // 5: 3 * h // 5, 2 * w // 5: 3 * w // 5]   # small area in the very centre
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    hsv = hsv[(hsv[:, 1] > 110) & (hsv[:, 2] > 90)]         # only bright, clearly coloured pixels
    if len(hsv) < patch.shape[0] * patch.shape[1] * 0.4:    # the object must fill most of the centre
        return None
    hue = int(np.median(hsv[:, 0]))
    return next((name, detect) for name, detect, lo, hi in HUES if lo <= hue <= hi)


def confirm():
    """'Ja' button on the website does the same as saying 'ja'."""
    _heard.put("ja")


def _object(distance, grayscale):
    now = time.time()
    if _state["phase"] == "identify":
        seen = _center_color()
        color = seen[0] if seen else None
        word = heard()
        if word == "ja" and _state["color"]:
            Vilib.color_detect(_state["detect"])
            _state["phase"] = "step_back"
            say("Alles klar. Geh ein paar Schritte zurück.")
            _set_status("geh ein paar Schritte zurück")
            listening.clear()
            return
        if color and now > _state["next_ask"]:
            _state["color"], _state["detect"] = seen
            _set_status(f"ich sehe etwas {GERMAN[color][2]}. Richtig? Sag ja")
            say(f"Ich sehe gerade ein {GERMAN[color][0]} Objekt. Richtig?")
            _state["next_ask"] = now + 12            # give plenty of time to answer
        elif not color and now > _state["next_ask"]:
            _set_status("halte das Objekt nah vor die Kamera")
            _state["next_ask"] = now + 2
        return
    p = Vilib.detect_obj_parameter
    if _state["phase"] == "step_back":
        # wait (standing still) until the object is a bit away, then start following
        px.stop()
        if p.get("color_n", 0) > 0 and p["color_w"] < 220 and not (0 < distance < 20):
            _state.update(phase="follow", seen=now, pan=0.0, tilt=0.0)
            say("Los gehts. Ich folge dir.")
        return
    # follow: the head keeps the object in the middle of the picture, the wheels steer where the head looks
    if p.get("color_n", 0) > 0:
        _state["seen"] = now
        _clear("lost")
        x, y, w = p["color_x"], p["color_y"], p["color_w"]
        _state["pan"] = max(-80, min(80, _state["pan"] + (x - 320) * 0.04))
        _state["tilt"] = max(-30, min(30, _state["tilt"] - (y - 240) * 0.04))
        px.set_cam_pan_angle(_state["pan"])
        px.set_cam_tilt_angle(_state["tilt"])
        px.set_dir_servo_angle(max(-30, min(30, _state["pan"] * 0.6)))
        _set_status(f"folge dem {GERMAN[_state['color']][1]} Objekt ({w} px)")
        if 0 < distance < 15 or w > 280:
            px.set_dir_servo_angle(0)
            px.backward(REVERSE_SPEED)       # object comes close: back away slowly
        elif w < 170:
            safe_forward(18, distance, grayscale, obstacle_cm=15)   # a bit away: follow
        else:
            px.stop()                        # right distance: wait
    elif now - _state.get("seen", now) > 1.5:
        # lost: stop and slowly look left and right until the object shows up again
        px.stop()
        _set_status("Objekt verloren, suche")
        _once("lost", "Ich sehe das Objekt nicht mehr. Ich suche.")
        _state["pan"] = 70 * math.sin((now - _state["seen"]) * 0.7)
        _state["tilt"] = 0.0
        px.set_cam_pan_angle(_state["pan"])
        px.set_cam_tilt_angle(0)


# --- singing: robot song (melody + robot voice), then a song from SONG_DIR if there is one
# "Alle meine Entchen" (traditional German children's song, public domain): (syllable, MIDI note, beats)
ENTCHEN = [
    ("Al", 60, 1), ("le", 62, 1), ("mei", 64, 1), ("ne", 65, 1), ("Ent", 67, 2), ("chen", 67, 2),
    ("schwim", 69, 1), ("men", 69, 1), ("auf", 69, 1), ("dem", 69, 1), ("See", 67, 4),
    ("schwim", 69, 1), ("men", 69, 1), ("auf", 69, 1), ("dem", 69, 1), ("See", 67, 4),
    ("Köpf", 65, 1), ("chen", 65, 1), ("in", 65, 1), ("das", 65, 1), ("Was", 64, 2), ("ser", 64, 2),
    ("Schwänz", 62, 1), ("chen", 62, 1), ("in", 62, 1), ("die", 62, 1), ("Höh", 60, 4),
]
BEAT = 0.42
# more verses, same melody (one syllable per note)
VERSES = [
    [syl for syl, _, _ in ENTCHEN],
    "Al le mei ne Täub chen gur ren auf dem Dach gur ren auf dem Dach "
    "fliegt eins in die Lüf te flie gen al le nach".split(),
    "Al le mei ne Hühn chen schar ren in dem Stroh schar ren in dem Stroh "
    "fin det eins ein Körn chen sind sie al le froh".split(),
]
assert all(len(v) == len(ENTCHEN) for v in VERSES)


def _robot_song_wav():
    """Build the robot song once: each syllable spoken by espeak at the note's pitch over a soft tone."""
    out = "/tmp/picarx-song-entchen-3.wav"
    if os.path.exists(out):
        return out
    tmp = tempfile.mkdtemp()
    parts = []
    notes = [(syl, note, beats) for verse in VERSES for syl, (_, note, beats) in zip(verse, ENTCHEN)]
    for i, (syl, note, beats) in enumerate(notes):
        dur = beats * BEAT
        freq = 440 * 2 ** ((note - 69) / 12)
        voice = f"{tmp}/v{i}.wav"
        # espeak pitch 0-99; map C4..A4 roughly onto 30..80
        pitch = int(30 + (note - 60) * 5.5)
        subprocess.run(["espeak", "-v", "de", "-p", str(pitch), "-s", "130", "-w", voice, syl], check=True)
        tone = f"{tmp}/t{i}.wav"
        subprocess.run(["sox", "-n", "-r", "22050", "-c", "1", tone, "synth", f"{dur}", "triangle", f"{freq}",
                        "fade", "0.02", f"{dur}", "0.08", "vol", "0.25"], check=True)
        voice2 = f"{tmp}/w{i}.wav"
        subprocess.run(["sox", voice, "-r", "22050", "-c", "1", voice2, "pad", "0", f"{dur}"], check=True)
        seg = f"{tmp}/s{i}.wav"
        subprocess.run(["sox", "-m", tone, voice2, seg, "trim", "0", f"{dur}"], check=True)
        parts.append(seg)
    subprocess.run(["sox", *parts, out], check=True)
    return out


def _dance(stop_flag):
    """Wiggle the front wheels while singing. The camera head stays still: moving it makes the camera
    cable lose contact (see docs/findings.md), which freezes the camera picture."""
    n = 0
    while not stop_flag():
        px.set_dir_servo_angle(15 if n % 2 else -15)
        n += 1
        time.sleep(BEAT * 2)


def _sing():
    stop_flag = lambda: _state.get("stop_song") or _mode != "sing"
    dancer = threading.Thread(target=_dance, args=(stop_flag,), daemon=True)
    try:
        if muted.is_set():
            _set_status("Ton ist aus: zum Singen den Ton einschalten")
            return
        say("Ich singe dir ein Lied!")
        while speaking.is_set() or not _speech.empty():
            time.sleep(0.1)
        time.sleep(0.5)
        dancer.start()
        song = _robot_song_wav()
        subprocess.run(["aplay", "-q", "-N", song, "--process-id-file", "/tmp/picarx-song.pid"], check=False)
        songs = sorted(glob.glob(os.path.join(SONG_DIR, "*.mp3")) + glob.glob(os.path.join(SONG_DIR, "*.wav")))
        if songs and not stop_flag():
            pick = random.choice(songs)
            _set_status(f"spiele {os.path.basename(pick)}")
            subprocess.run(["play", "-q", pick, "--comment", "picarx-song"], check=False)
    except Exception as e:
        print(f"singing failed: {e}")
    finally:
        _state["stop_song"] = True
        if _mode == "sing" and not muted.is_set():
            _set_status("fertig gesungen")


# --- object recognition: "Was ist das?" and the game "Schatzsuche"
def objects():
    """What the camera recognises right now, for the boxes on the website."""
    return vision.results() if _mode in ("identify", "treasure") else []


def _steady(history, seen_now, needed=2):
    """Names seen in at least `needed` of the last 3 checks: ignores one-frame mistakes."""
    history.append(seen_now)
    del history[:-3]
    return {n for n in set().union(*history) if sum(n in h for h in history) >= needed}


def _join(phrases):
    return phrases[0] if len(phrases) == 1 else ", ".join(phrases[:-1]) + " und " + phrases[-1]


def _identify(distance, grayscale):
    now = time.time()
    if now - _state.get("checked", 0) < 0.4:
        return
    _state["checked"] = now
    found = vision.results()
    _set_status(", ".join(f"{o['short']} {round(o['score'] * 100)} %" for o in found) or "schaue")
    steady = _steady(_state["history"], {o["name"] for o in found})
    new = [n for n in steady if now - _state["said_at"].get(n, 0) > 20]
    if new and not speaking.is_set() and _speech.empty():
        for n in new:
            _state["said_at"][n] = now
        say("Ich sehe " + _join([vision.GERMAN[n][0] for n in new[:3]]) + ".")


TREASURES = ["bottle", "cup", "book", "cell phone", "banana", "apple", "orange", "teddy bear", "scissors",
             "remote", "spoon", "toothbrush", "backpack", "sports ball", "bowl", "keyboard", "mouse", "clock"]
ROUNDS = 5
ROUND_SECONDS = 60


def _fanfare():
    if muted.is_set():
        return
    subprocess.run(["play", "-q", "-n", "synth", "0.15", "triangle", "523", ":", "synth", "0.15", "triangle", "659",
                    ":", "synth", "0.15", "triangle", "784", ":", "synth", "0.5", "triangle", "1047",
                    "vol", "0.4"], check=False)


def _treasure(distance, grayscale):
    now = time.time()
    st = _state
    busy = speaking.is_set() or not _speech.empty()
    if st["target"] is None:                                   # between rounds
        if now < st["next_at"] or busy:
            return
        if st["round"] >= ROUNDS:
            if not st.get("finished"):
                st["finished"] = True
                threading.Thread(target=_fanfare, daemon=True).start()
                say(f"Spiel vorbei! Du hast {st['points']} von {ROUNDS} Punkten. "
                    + ("Du bist ein Schatzsucher-Profi!" if st["points"] >= 4 else "Super gespielt!"))
                _set_status(f"Spiel vorbei: {st['points']} von {ROUNDS} Punkten")
            return
        st["round"] += 1
        used = st.setdefault("used", set())
        st["target"] = random.choice([t for t in TREASURES if t not in used])
        used.add(st["target"])
        st["until"] = now + ROUND_SECONDS + 4
        st["history"].clear()
        st["wrong_said"] = set()
        _clear_heard()
        say(f"Runde {st['round']}. Bring mir {vision.GERMAN[st['target']][0]}!")
        return
    target_de = vision.GERMAN[st["target"]]
    left = max(0, int(st["until"] - now))
    _set_status(f"Runde {st['round']}/{ROUNDS}: bring mir {target_de[0]} · {left} s · {st['points']} Punkte")
    word = heard()
    if word in ("weiter", "ja"):                               # "ja" = the website button
        say("Okay, nächster Gegenstand.")
        st.update(target=None, next_at=now + 1)
        return
    if now > st["until"]:
        say(f"Die Zeit ist um. Das war {target_de[0]}.")
        st.update(target=None, next_at=now + 1)
        return
    if now - st.get("checked", 0) < 0.4:
        return
    st["checked"] = now
    steady = _steady(st["history"], {o["name"] for o in vision.results()})
    if st["target"] in steady:
        st["points"] += 1
        threading.Thread(target=_fanfare, daemon=True).start()
        say(f"Super! Das ist {target_de[0]}. Ein Punkt für dich!")
        st.update(target=None, next_at=now + 2)
        return
    wrong = [n for n in steady if n in TREASURES and n not in st["wrong_said"]]
    if wrong and not busy:
        st["wrong_said"].add(wrong[0])
        say(f"Hmm, das ist {vision.GERMAN[wrong[0]][0]}. Ich suche {target_de[0]}.")


# --- own AI: recognise the classes taught on the website
KI_SAYS = {"bellen": "Wuff! Wuff!", "miauen": "Miau! Miau!"}


def _ki(distance, grayscale):
    now = time.time()
    if now - _state.get("checked", 0) < 0.3:
        return
    _state["checked"] = now
    r = learn.result()
    if not learn.ready():
        _set_status("lade das Bildmodell")
        return
    if not r["scores"]:
        _set_status("noch nichts gelernt: Klasse anlegen und Fotos machen")
        return
    best = max(r["scores"], key=r["scores"].get)
    pct = round(r["scores"][best] * 100)
    _set_status(f"erkenne: {r['label']} {pct} %" if r["label"] else f"unbekannt (am ähnlichsten: {best} {pct} %)")
    steady = _steady(_state["history"], {r["label"]} if r["label"] else set())
    for label in steady:
        if now - _state["said_at"].get(label, 0) > 8 and not speaking.is_set() and _speech.empty():
            _state["said_at"][label] = now
            how = learn.reaction(label)
            if how != "nichts":
                say(KI_SAYS.get(how, f"Das ist {label}!"))


def camera_can_wait():
    """True while a song is playing: singing doesn't need the camera, so a camera restart can wait."""
    t = _state.get("thread") if _mode == "sing" else None
    return bool(t and t.is_alive())


def init(picarx, vilib):
    """Start the speaker and listener threads. Call once from app_control.py."""
    global px, Vilib
    px, Vilib = picarx, vilib
    vision.init(lambda: Vilib.img)
    learn.init(lambda: Vilib.img)
    threading.Thread(target=_speaker, daemon=True).start()
    threading.Thread(target=_listener, daemon=True).start()
    threading.Thread(target=_robot_song_wav, daemon=True).start()   # build the song now, not when asked
