# Driving modes

## Goal

The car does fun things by itself, picked from the website's mode picker (or the phone app): follow a line, avoid
obstacles, obey German voice commands, drive around randomly, follow a face or a coloured object, sing and dance.
Everything it says is German, in a friendly voice.

## Scope

In: modes `line`, `obstacle` (in `app_control.py`) and `voice`, `random`, `person`, `object`, `sing` (in
`tools/modes.py`), speech in and out. Out: the vision/AI modes (see [vision-ai.md](vision-ai.md)).

## Requirements

| ID | Requirement |
|---|---|
| DM-1 | Speech out uses Piper voice `de_DE-thorsten-medium`, queued so driving never waits; every stop is announced as "Gestoppt, <Grund>" |
| DM-2 | Speech in uses Vosk (`vosk-model-small-de-0.15`) with a fixed word list (links, rechts, geradeaus, rückwärts, zurück, stopp, halt, ja, nein, weiter) and reacts to partial results |
| DM-3 | The car doesn't hear itself: listening pauses while it speaks and for 1 s after |
| DM-4 | Line mode follows the tape smoothly (mission 07 logic) and stops for obstacles and at edges |
| DM-5 | Obstacle mode drives at speed 15, stops under 25 cm saying "Gestoppt, Hindernis erkannt", continues over 35 cm |
| DM-6 | Voice mode: links, rechts, geradeaus, rückwärts (slow), stopp, at speed 20, with edge and obstacle stops |
| DM-7 | Random mode drives at speed 15 and turns away (reversing slowly) when it stops |
| DM-8 | Person mode follows a face: forward when it looks small, back slowly when it looks big |
| DM-9 | Object mode: teach-in ("Halte das Objekt nah vor die Kamera"), says the colour it sees ("rotes Objekt"), waits for "ja" (voice or website button), asks the person to step back, then follows; never starts by driving backwards |
| DM-10 | Object mode keeps the object in view with the camera head, steers where the head looks, starts following sooner, and searches (head sweep) when the object is lost for 1.5 s |
| DM-11 | Singing: three verses of "Alle meine Entchen" (traditional) sung by espeak over a melody, then a random file from `/home/picaradm/songs` if any; the dance wiggles the front wheels only, the head stays still |
| DM-12 | All sounds respect mute ([remote-control.md](remote-control.md) RC-10); singing while muted says so in the status line instead of singing |

## Acceptance criteria

- Each mode can be started and stopped from the website; stopping a mode stops the motors and centres the servos.
- In every driving mode the car stops at a table edge and in front of a hand.

## Design notes

- Code: [tools/modes.py](../tools/modes.py) (`start`, `stop`, `step` called by the main loop), line and obstacle
  logic in [tools/app_control.py](../tools/app_control.py).
- Colours come from vilib's HSV detection; vilib frames are BGR. Pinkish red (hue 158–168) counts as red.
- The camera picture froze sometimes when the head moved (see findings); the cause is open, so the dance keeps
  the head still.
- Clearer singing would need a cloud voice (e.g. ElevenLabs): paid, and the lyrics would leave the house.

## Open decisions

- Clearer singing with a cloud voice? (Owner has a key; not decided.)
