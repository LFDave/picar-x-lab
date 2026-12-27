# Architecture

How the PiCar-X software fits together. What each part must do is in the PRDs ([prd/](prd/README.md)); the
physical setup (car, Pi, laptop, Wi-Fi) is explained for people in [docs/how-it-works.md](docs/how-it-works.md).

## Components

```mermaid
flowchart TB
  subgraph clients["On the home Wi-Fi"]
    browser["Browser: steering website"]
    phone["Phone: SunFounder Controller app"]
    agent["AI agent (MCP client)"]
    laptop["Laptop: tools/run.sh, SSH"]
  end
  subgraph car["Raspberry Pi 5 on the car"]
    subgraph service["picarx-app service: one Python process (tools/app_control.py)"]
      main["Main loop: safety, driving, line and obstacle modes"]
      web["web_control.py: HTTP :8080, shared state"]
      mcp["mcp_server.py: /mcp"]
      modes["modes.py: extra modes, speech in and out"]
      vision["vision.py: object recognition"]
      learn["learn.py: own AI"]
      vilib["vilib: camera, colour and face detection, MJPEG :9000"]
      sc["sunfounder-controller: websocket :8765"]
    end
    mission["Missions (tools/run.sh pauses the service)"]
    hat["Robot HAT: motors, servos, ADC, speaker"]
  end
  browser --> web
  agent --> mcp --> web
  phone --> sc
  laptop -->|SSH| mission
  web --> main
  sc --> main
  main --> modes
  modes --> vision
  modes --> learn
  vision --> vilib
  learn --> vilib
  main --> hat
  mission --> hat
```

| Component | Owns | Code |
|---|---|---|
| Main loop | The one `Picarx` object (motors, servos, sensors); edge and obstacle stops; deadman; line and obstacle modes; picks which input drives (voice command, website, phone app); camera watchdog | [tools/app_control.py](tools/app_control.py) |
| Website server | HTTP on port 8080: page, `/video` proxy, `/api/*`, `/mcp`, `/llms.txt`; the shared state (mode, drive, head, telemetry, confirm); battery reading thread | [tools/web_control.py](tools/web_control.py), [tools/web/](tools/web/) |
| MCP server | JSON-RPC tool calls for agents, translated into the shared state | [tools/mcp_server.py](tools/mcp_server.py) |
| Modes | Voice, random, person and object following, singing, "Was ist das?", "Schatzsuche", "Eigene KI"; speech queue (Piper), listener (Vosk), mute | [tools/modes.py](tools/modes.py) |
| Object recognition | COCO detector thread with German names | [tools/vision.py](tools/vision.py) |
| Own AI | Classes, photos, embeddings, similarity, settings | [tools/learn.py](tools/learn.py) |
| Missions | Kid programs, run one at a time while the service is paused | [missions/](missions/), [tools/run.sh](tools/run.sh) |

## Control flow

- The main loop runs many times a second: read distance and floor sensors, apply the active mode, then drive.
  Inputs in order of priority: a voice command from the phone app, an extra mode (`modes.step`), line or obstacle
  mode, the website joystick (expires after 0.5 s), the phone app joystick.
- The website, the MCP server and the phone app never touch the hardware. They write requests into shared state;
  only the main loop moves the car, so every safety rule applies to every input.
- Background threads: website server, battery watch, speech out, speech in, object recognition, own-AI
  recognition, camera watchdog, song and dance.

## State

| State | Where | Lifetime |
|---|---|---|
| Calibration (servo offsets, floor sensor references) | `/opt/picar-x/picar-x.conf` | permanent |
| Mode, drive, head, telemetry, confirm | `web_control._state` (memory) | until restart; starts in manual |
| Mute | `modes.muted` (memory) | until restart; starts muted |
| Own-AI classes, photos, threshold, reactions | `/home/picaradm/picarx-ki/` | permanent |
| Models | `/opt/vilib/` (SunFounder), `/opt/picarx-ki/` (embedder), `/root/.piper_models`, `/root/.vosk_models` | permanent |
| Generated song | `/tmp/picarx-song-entchen-3.wav` | until reboot, rebuilt at start |

## External dependencies

- SunFounder: `robot-hat` 2.5.x, `picar-x` 2.1.x, `vilib`, `sunfounder-controller`, `sunfounder_voice_assistant`
  (Piper, Vosk, espeak wrappers). Installed by [tools/install_on_pi.sh](tools/install_on_pi.sh).
- Google LiteRT (`ai-edge-litert`) for TensorFlow Lite models; OpenCV and picamera2 from Raspberry Pi OS.
- Models downloaded at install or first use: Piper `de_DE-thorsten-medium`, Vosk `vosk-model-small-de-0.15`,
  MediaPipe MobileNetV3 Small image embedder.

## Key decisions

- **One process owns the hardware.** Two programs driving the same motors fight; the website, MCP and phone app
  share one process, and missions pause the service.
- **Safety lives in the main loop, not in the clients.** A buggy page or agent can't bypass the edge stop.
- **Everything local.** Speech, recognition and own AI run on the Pi; no picture or voice leaves the house.
  Cloud AI is a parent decision ([BACKLOG.md](BACKLOG.md)).
- **Own AI by similarity, not training.** Works with one class, new classes need no retraining (see
  [prd/vision-ai.md](prd/vision-ai.md)).
- **MCP without an SDK.** The protocol subset needed is small; no extra dependency on the car.
- **Watchdog restart instead of camera recovery.** vilib can't recover from a camera timeout in-process.
