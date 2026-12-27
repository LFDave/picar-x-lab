# Vision and AI

Status: done, first real use pending · Updated: 2026-12-28

## Goal

The child explores machine learning with the car: it names what it sees, plays a fetch game, and learns the
child's own things (a pet, a toy) from photos the child takes. Everything runs on the car; no picture leaves the house.

## Scope

In: mode `identify` ("Was ist das?"), game `treasure` ("Schatzsuche"), mode `ki` ("Eigene KI"), object boxes on the
website. Out: cloud AI (chatting, describing pictures with an LLM): parent decision, see [BACKLOG.md](../BACKLOG.md).

## Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| AI-1 | Object recognition with SSD MobileNet (COCO, 80 kinds, `/opt/vilib/detect.tflite`) on LiteRT (`ai-edge-litert`), about 4 checks a second, only while a mode needs it | verified | 2026-12-27: found a chair at 50 % in a dark room |
| AI-2 | Every COCO kind has a German name with article ("eine Tasse", "einen Hund") | implemented | `tools/vision.py` table |
| AI-3 | "Was ist das?": says "Ich sehe eine Tasse und ein Handy." for objects seen in 2 of the last 3 checks, at most every 20 s per object; the website draws boxes with name and % on the camera picture | verified | 2026-12-27: status and box for the chair |
| AI-4 | "Schatzsuche": 5 rounds of 60 s; the car asks for a carryable object, celebrates with a fanfare and a point when it sees it, says what it sees instead when wrong, skips on "weiter" or the website's "Überspringen", announces the score | implemented | 2026-12-27: rounds and skip tested by remote; not played with real objects yet |
| AI-5 | "Eigene KI": the user creates classes by name and takes photos (hold the button, about 3 a second); recognition compares each camera picture with the stored photos (MobileNetV3 Small embedder, cosine similarity, mean of the 3 closest), so new classes need no retraining and one class is enough | verified | 2026-12-28: test class of 8 photos recognised at 94 % via the API |
| AI-6 | Below the similarity threshold (slider 40–90 %, default 65 %) the result is "unbekannt" | implemented | Code; threshold saved in `settings.json` |
| AI-7 | Per class reaction: say the name, bark ("Wuff! Wuff!"), meow, or nothing; at most every 8 s | implemented | Not heard by the owner yet |
| AI-8 | Photos are kept on the car (`/home/picaradm/picarx-ki/<class>/`, 320×240 JPEG); the numbers are recomputed from them at every start, so the image model can be swapped | verified | 2026-12-28: photos written, undo and delete remove them |
| AI-9 | Undo the last photo, delete a class; class names can't escape the data folder | verified | 2026-12-28: "../etc" became "etc" |
| AI-10 | Pet mode: bark or meow when any dog or cat is seen (COCO), and recognise our own pet with "Eigene KI" | planned | [BACKLOG.md](../BACKLOG.md); "Eigene KI" with reaction "bellen" already covers our own pet |

## Acceptance criteria

- Teach "Bello" with 20+ photos: Bello in front of the camera shows "Bello" above the threshold and the car barks;
  an empty room shows "unbekannt".
- In "Schatzsuche", holding the asked-for object in front of the camera scores a point within 2 s.

## Design notes

- Code: [tools/vision.py](../tools/vision.py) (COCO detector thread), [tools/learn.py](../tools/learn.py) (own AI),
  game and mode logic in [tools/modes.py](../tools/modes.py), panel in [tools/web/index.html](../tools/web/index.html).
- Embedder: MediaPipe `mobilenet_v3_small.tflite` (float32, 4 MB) in `/opt/picarx-ki/`, input scaled 0..1
  (measured to separate far better than -1..1, see findings). Downloaded on first start if missing.
- "Eigene KI" looks at the centre square of the frame (scaled to 224×224), so hold things in the middle.
- Why similarity instead of a trained classifier: works with one class, adding a class needs no retraining, and the
  child sees the effect of each photo at once.

## Open decisions

- MobileNetV3 Large embedder for better accuracy? (Small chosen for speed; switching is one path change.)
