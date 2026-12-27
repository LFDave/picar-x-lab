# AGENTS.md

Guide for AI coding agents (Claude Code, Codex, Copilot, ...) working in this repo.

## What this repo is

Starter code for a **SunFounder PiCar-X v2.0** robot car on a **Raspberry Pi 5** (Raspberry Pi OS 64-bit, Trixie),
used by a **child learning to program**, with a parent as admin. The code runs **on the Pi**, which is reached as
`picarx` over SSH (see `~/.ssh/config`). It uses SunFounder's `picarx` Python library (installed by `tools/install_on_pi.sh`).

## Repo map

| Path | What it is | Audience |
|---|---|---|
| [README.md](README.md) | How to run a mission, mission list, robot rules | kid |
| [SETUP.md](SETUP.md) | Flash, install, calibrate, health check, troubleshooting, EzBlock later | parent |
| [docs/how-it-works.md](docs/how-it-works.md) | Architecture diagram (car, Pi, SD card, laptop, Wi-Fi), remote control vs. programming, AI options | parent, kid, agents |
| [BACKLOG.md](BACKLOG.md) | Planned improvements to the setup | parent, agents |
| [prd/](prd/README.md) | One PRD per epic: goal, scope, requirements with status and evidence, acceptance criteria | agents, parent |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Components, control flow, state, dependencies, key decisions | agents |
| [docs/findings.md](docs/findings.md) | Verified facts: pin map, install quirks, zeroing risk, EzBlock Pi 5 status, sources | parent, agents |
| [tools/install_on_pi.sh](tools/install_on_pi.sh) | One-shot install of robot-hat, vilib, picar-x, I2C, sound | run once on the Pi |
| [tools/run.sh](tools/run.sh) | Run a mission on the car from the laptop without committing (`tools/run.sh 7`) | parent, kid |
| [tools/app_control.py](tools/app_control.py) | Phone-app remote control (GPL-2.0, based on SunFounder's 12.app_control.py): slow obstacle mode with speech, smooth line mode with stops | runs as service |
| [tools/picarx-app.service](tools/picarx-app.service), [tools/app_control_service.py](tools/app_control_service.py), [tools/install_app_service.sh](tools/install_app_service.sh) | Boot service for the app control (launcher works around `os.getlogin()` failing in services) | parent |
| [tools/web_control.py](tools/web_control.py), [tools/web/index.html](tools/web/index.html) | Steering website on port 8080 (German): camera, joystick, mode picker, battery, object boxes; served from inside app_control | parent, kid |
| [tools/modes.py](tools/modes.py) | Extra modes picked on the website: voice control, person/object following, random driving, singing, "Was ist das?", game "Schatzsuche"; German speech (Piper Thorsten) and Vosk listener | runs in the service |
| [tools/vision.py](tools/vision.py) | Object recognition: SSD MobileNet (COCO, /opt/vilib/detect.tflite) on LiteRT (`ai-edge-litert`), German names | runs in the service |
| [tools/learn.py](tools/learn.py) | "Eigene KI": teach the car your own classes from the website; MobileNetV3 Small image embedder + cosine similarity (no retraining, one class is enough); data in /home/picaradm/picarx-ki | runs in the service |
| [tools/mcp_server.py](tools/mcp_server.py), [tools/web/llms.txt](tools/web/llms.txt) | MCP server for agents at `POST /mcp` and the agent guide at `/llms.txt` | agents |
| [tools/health_check.py](tools/health_check.py) | Interactive test of every servo, motor and sensor, with summary | parent |
| [missions/01_hello_car.py](missions/01_hello_car.py) | Drive forward and stop; change numbers | kid, lesson 1 |
| [missions/02_wiggle.py](missions/02_wiggle.py) | Steering and camera pan/tilt | kid, lesson 2 |
| [missions/03_square_dance.py](missions/03_square_dance.py) | Loops and functions | kid, lesson 3 |
| [missions/04_parking_sensor.py](missions/04_parking_sensor.py) | Ultrasonic sensor and `if` | kid, lesson 4 |
| [missions/05_dont_fall.py](missions/05_dont_fall.py) | Grayscale / cliff sensor (needs calibration) | kid, lesson 5 |
| [missions/06_follow_the_line.py](missions/06_follow_the_line.py) | Line following with gentle/full steering, cliff stop, lost-line stop, 30 s limit | kid, lesson 6 |
| [missions/07_smooth_line.py](missions/07_smooth_line.py) | Proportional line following from raw sensor values, smoothing, slower in curves; `DEBUG = True` logs every sample | kid, lesson 7 |
| [missions/my_playground.py](missions/my_playground.py) | Blank template with an API cheat sheet | kid |

## Running code

- Always on the Pi, always with sudo: `sudo python3 missions/01_hello_car.py`.
- There is no simulator and no tests that run without the car. Check syntax off-device with
  `python3 -m py_compile missions/*.py tools/*.py`.
- Test new motion code with the wheels off the ground first.
- The `picarx-app` service owns the motors and camera while it runs: use `tools/run.sh` (pauses it) or `sudo systemctl stop picarx-app` before running anything else.
- After `Picarx()` wait about 1 s before reading sensors: it resets the HAT, and reads in the first ~0.5 s return junk.

## Rules for changes

- **Update the PRD in the same commit.** Every change to behaviour, scope or requirements updates its file in
  [prd/](prd/README.md) (status `planned`, `implemented` or `verified` with evidence); new epics get a PRD first.
  Changes to components, data flow or dependencies also update [ARCHITECTURE.md](ARCHITECTURE.md).
  Agent-facing behaviour (MCP tools, HTTP API) also updates [tools/web/llms.txt](tools/web/llms.txt).

- **Kid-facing files** (`README.md`, `missions/`): short, plain English, one idea per mission, a `# TRY THIS:` line
  at the top, lots of comments, no classes or advanced Python. Speeds 30 or less by default.
- **Always stop the motors**: wrap loops in `try` / `finally: px.stop()` and catch `KeyboardInterrupt`.
- Keep angles in range: steering -30..30, pan -90..90, tilt -35..35.
- **Never** add code that runs servo zeroing on the assembled car, or tells someone to use EzBlock's USR+RST zeroing.
  See the zeroing section in [docs/findings.md](docs/findings.md).
- Don't edit calibration values in code; they live in `/opt/picar-x/picar-x.conf` and come from `1.cali_servo_motor.py`.
- New missions: next number, add a row to the README table and to the map above.
- New facts you verify (hardware, install, docs): add them to [docs/findings.md](docs/findings.md) with the source.

## Picarx API cheat sheet

```python
from picarx import Picarx
px = Picarx()
px.forward(speed); px.backward(speed); px.stop()   # speed 0..100
px.set_dir_servo_angle(a)                         # steering
px.set_cam_pan_angle(a); px.set_cam_tilt_angle(a) # camera head
px.get_distance()                                 # cm, negative = no reading; retries 10x, can block ~0.6 s
px.ultrasonic.read(1)                             # single quick reading (max ~60 ms), use inside driving loops
gs = px.get_grayscale_data()                      # [left, middle, right]
px.get_line_status(gs)                            # [L, M, R]: 1 = black line, 0 = light floor
px.get_cliff_status(gs)                           # True = no floor (edge)
```

SunFounder's own examples (camera, line tracking, voice) live on the Pi in `~/picar-x/example/`.
