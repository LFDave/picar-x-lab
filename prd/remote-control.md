# Remote control: website, phone app, safety

Status: done · Updated: 2026-12-28

## Goal

Anyone in the family drives the car from a phone, tablet or laptop on the home Wi-Fi, without installing anything,
and the car can't hurt itself: it stops at table edges and in front of obstacles, and it stops when the connection
drops. The car's program starts by itself at boot.

## Scope

In: the `picarx-app` boot service, the steering website on port 8080 (German), SunFounder's phone app, the shared
safety rules, battery display, mute. Out: login or user accounts, access from outside the home, HTTPS (planned in
[car-setup.md](car-setup.md) SET-9).

## Requirements

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| RC-1 | One program (`tools/app_control.py`) owns motors, servos and camera and serves the phone app (port 8765), the camera stream (9000) and the website (8080), so they never fight over the motors | verified | 2026-12-27: website, app and modes used together |
| RC-2 | It runs as systemd service `picarx-app`, starts at boot and restarts after a crash | verified | 2026-12-27: came back after reboots; `NRestarts` counts watchdog restarts |
| RC-3 | Website: live camera, joystick (touch, mouse, W/A/S/D), STOP button, top speed, camera head sliders, distance scale, floor sensor bars, mode picker | verified | 2026-12-27: used by the owner |
| RC-4 | Drive commands expire after 0.5 s; the page resends while the joystick is held, so a closed tab or lost Wi-Fi stops the car | implemented | Code: `DRIVE_TIMEOUT`, deadman in the main loop |
| RC-5 | Driving forward stops at a table edge ("Gestoppt, Kante erkannt") and in front of an obstacle closer than 15 cm ("Gestoppt, Hindernis erkannt"), in every mode, whatever sends the command | verified | 2026-12-27: edge and obstacle stops seen in missions and app modes |
| RC-6 | Reversing is always very slow (speed 10 at most) and no mode starts by driving backwards | verified | 2026-12-27: owner's rule, tested in object following |
| RC-7 | Top speed is motor power in %, slider 10–80 labelled "langsam … schnell", and every page load starts at 10 % | verified | 2026-12-28: owner confirmed |
| RC-8 | Leaving line or obstacle mode stops the car and straightens the wheels | verified | 2026-12-28: owner tested "Hindernisse" → "Selbst fahren" |
| RC-9 | Battery in the header (percent and volts, from several filtered readings every 10 s); orange below 7.0 V, red bar and one spoken warning below 6.6 V | verified | 2026-12-27: owner heard the warning; display showed 6.6 V |
| RC-10 | A mute button in the header turns every car sound off (speech, songs, fanfare, horn). Sound is off by default after every start | implemented | 2026-12-28: API returns `muted: true` after restart and refuses `say`; button not yet tried by the owner |
| RC-11 | A camera watchdog restarts the program when the picture freezes for 5 s (vilib never recovers), but waits until a song has ended | verified | 2026-12-27: restarts seen in the log; singing ran 50 s without a cut |
| RC-12 | Phone app (SunFounder Controller): driving, camera head, slow obstacle mode with speech, line mode with stops | verified | 2026-12-27: owner drove with the app |
| RC-13 | When the phone app's obstacle switch is on, the website's "Selbst fahren" can't stop obstacle mode | implemented | Known limitation, documented in SETUP; the app switch wins |

## Acceptance criteria

- Open http://picarx.local:8080, drive to the table edge: the car stops before the edge.
- Close the tab while driving: the car stops within half a second.
- After a restart the header shows "Ton aus" and the car makes no sound until it is switched on.

## Design notes

- Code: [tools/app_control.py](../tools/app_control.py) (main loop, based on SunFounder's `12.app_control.py`, GPL-2.0),
  [tools/web_control.py](../tools/web_control.py) (HTTP server, shared state), [tools/web/index.html](../tools/web/index.html).
- Battery: the ADC shares the I2C bus with the main loop, so single readings are often junk (3 V, 85 V); the
  median of the believable ones (5–9 V) is used.
- If `picarx.home` doesn't resolve in Chrome, Chrome's Secure DNS bypasses the router: use `picarx.local` or the IP.

## Open decisions

- Should the website override the phone app's switches (RC-13)?
- Remember the top speed per browser instead of resetting to 10 %? (Owner chose reset for now.)
