# How it all fits together

## The big picture

```mermaid
flowchart LR
    subgraph CAR["a) Car / hardware"]
        direction TB
        BAT["Battery<br/>(power switch, USB-C charge)"]
        HAT["Robot HAT<br/>(the car's 'nervous system')"]
        SERVOS["3 servos<br/>P0 pan · P1 tilt · P2 steering"]
        MOTORS["2 rear motors<br/>(driving)"]
        SENS["Sensors<br/>ultrasonic 'eyes' · grayscale floor sensor"]
        CAM["Camera"]
        SPK["Speaker (on the HAT)<br/>USB mic (optional)"]
        BAT --> HAT
        HAT --> SERVOS
        HAT --> MOTORS
        SENS --> HAT
    end

    subgraph PI["b) Raspberry Pi 5 (the 'brain')"]
        direction TB
        PROG["Your program<br/>sudo python3 missions/…"]
        LIB["picarx · robot-hat · vilib<br/>(SunFounder libraries)"]
        PROG --> LIB
    end

    subgraph SD["c) microSD card (the 'disk')"]
        direction TB
        OS["Raspberry Pi OS 64-bit<br/>— or EzBlock OS (swap the card!)"]
        CODE["~/picar-x-lab (this repo)<br/>~/picar-x/example (SunFounder demos)"]
        CONF["/opt/picar-x/picar-x.conf<br/>(calibration)"]
    end

    subgraph LAPTOP["d) Laptop (staging)"]
        direction TB
        IMG["Raspberry Pi Imager<br/>(writes the card, once)"]
        ED["VS Code Remote-SSH / terminal<br/>(edit + run code on the Pi)"]
    end

    subgraph NET["e) Home Wi-Fi + Internet"]
        direction TB
        WIFI(("Wi-Fi router"))
        GH["GitHub<br/>LFDave/picar-x-lab"]
        PKG["apt / pip / git<br/>(installs + updates)"]
        AI["Cloud AI (optional)<br/>OpenAI, Gemini, …"]
        PHONE["Phone / tablet<br/>SunFounder Controller or EzBlock Studio"]
    end

    LIB -- "I2C + GPIO pins<br/>(on the Pi's header)" --> HAT
    CAM -- "camera ribbon" --> PI
    SPK -- "I2S sound · USB" --> PI
    BAT -. "powers via HAT" .-> PI
    SD -- "boots from" --> PI
    IMG -- "card reader" --> SD

    ED -- "SSH" --> WIFI
    WIFI -- "picarx.local" --> PI
    PI -- "git pull / push" --> GH
    LAPTOP -- "git push / pull" --> GH
    PI --> PKG
    PI -. "API calls" .-> AI
    PHONE -- "Wi-Fi (control + video)<br/>Bluetooth (EzBlock setup)" --> PI
```

**In one sentence:** the laptop writes the card and is the keyboard for the Pi, the Pi runs the program,
the Robot HAT turns the program's commands into motor and servo movement, and Wi-Fi is only the cable
between people/internet and the Pi — not between the Pi and the wheels.

## What each part does

| Part | Job | Analogy |
|---|---|---|
| **a) Car / hardware** | Battery, chassis, motors (drive), servos (steering, camera head), sensors, camera, speaker. The **Robot HAT** board sits on top of the Pi, makes the power for motors and servos, and reads the sensors. | body + muscles + senses |
| **b) Raspberry Pi 5** | A full Linux computer. Runs Python programs that call `picarx`, which talks to the HAT over I2C/GPIO. | brain |
| **c) microSD card** | Everything the Pi knows: the OS, SunFounder's libraries, this repo, the calibration file. Different card = different brain (e.g. EzBlock OS). | memory |
| **d) Laptop** | Writes the card once with Imager. After that: edit and run code on the Pi over SSH, push work to GitHub. Not needed while the car drives. | remote keyboard + screen |
| **e) Wi-Fi** | See below. | the house's "air cable" |

## What Wi-Fi is actually for

| Needs Wi-Fi | Doesn't need Wi-Fi |
|---|---|
| SSH from the laptop (`ssh pi@picarx.local`) to edit and start programs | The car **running** a program once it's started — sensors, motors, servos are all wired |
| `git pull` / `git push` to GitHub | Calibration (stored on the card) |
| Installing / updating software (`apt`, `pip`, `git clone`) | Line following, obstacle avoidance, local face/colour detection |
| Phone remote control and live camera video (SunFounder Controller app, video at `http://picarx.local:9000/mjpg`) | Offline voice (Vosk speech-to-text, Piper/Espeak voice) |
| EzBlock Studio sending block programs (first setup goes via Bluetooth) | |
| Cloud AI (OpenAI, Gemini, …) | Local AI with Ollama running on the Pi |

If the car drives out of Wi-Fi range, a running program keeps going; you just lose the SSH window / video.
That's why every mission stops itself (or with Ctrl+C) — never rely on Wi-Fi as the "off" switch. The real off switch is the power switch.

## Driving it directly vs. programming it

There are two ways to make the car "turn left":

**1. Steer it directly (remote control)** — a human decides every move, live.

| Way | How | Needs |
|---|---|---|
| Keyboard over SSH | `cd ~/picar-x/example && sudo python3 3.keyboard_control.py`, then `a` = turn left, `w` = go | laptop + Wi-Fi |
| Phone app | **SunFounder Controller** app + `sudo python3 12.app_control.py` on the Pi: joystick, buttons, live video | phone + Wi-Fi |
| EzBlock remote | EzBlock Studio "Remote Control" page (only on the EzBlock card) | phone/tablet |

**2. Program it** — you write the decisions down in advance, the car follows them by itself.

```python
px.set_dir_servo_angle(-30)   # "turn left" = point the front wheels left…
px.forward(30)                # …and drive
time.sleep(1)                 # for 1 second
px.stop()
```

Even "turn left" isn't one command: the car has no "turn" — it points the front wheels and drives, like a real car.
Programming gets interesting when the car decides **by itself** using sensors: "if something is closer than 25 cm,
stop" (`missions/04_parking_sensor.py`). That's the step from remote-control toy to robot.

A nice lesson path: drive it with the keyboard → write mission 1 to repeat the same moves → add a sensor so it reacts on its own.

## Adding AI features

SunFounder's examples (on the Pi in `~/picar-x/example/`) already cover several levels. From easiest to hardest:

| Level | Example | What it does | Runs | Cost / setup |
|---|---|---|---|---|
| Vision | `7.computer_vision.py`, `8.stare_at_you.py` | detect colours, faces, QR codes; head follows a face | on the Pi (vilib) | free, offline |
| Voice out | `14.voice_promt_car.py` | the car talks (text-to-speech: Espeak, Pico2Wave, Piper) | on the Pi | free, offline |
| Voice in | `16.voice_controlled_car.py` | spoken commands ("forward", "left") via Vosk speech recognition | on the Pi | free, offline; language model download |
| Local chatbot | `19.local_voice_chatbot.py`, `17.text_vision_talk.py` | talk with an LLM, describe what the camera sees | **Ollama** on the Pi (`llama3.2:3b`, `moondream:1.8b`) or on the laptop | free; needs RAM (8 GB Pi 5 recommended for vision); slow |
| Cloud chatbot | `18.online_llm_test.py` | chat with a cloud model | internet | API key, pay per use |
| AI driver | `21.voice_active_car_gpt.py` | talk to the car, the LLM picks actions from a list (drive, nod, sounds…) and can look through the camera | internet | API key, pay per use |

Supported providers in SunFounder's library (`sunfounder_voice_assistant.llm`): OpenAI, Gemini, Deepseek, Grok, Qwen, Doubao,
Ollama, plus a generic `LLM` class. Cloud examples read the key from a `secret.py` file next to the script.

Recommendations for a kid setup:

- Start with the **offline** ones (vision, voice in/out). They're free and don't send the kid's voice or camera anywhere.
- For cloud AI: use a separate API key with a **low monthly spending limit**, keep `secret.py` out of git
  (this repo's `.gitignore` already ignores it), and remember the microphone and camera images go to that provider.
- Local LLMs are a great lesson in "the AI runs right here" — but on a Pi they are slow; running Ollama on the laptop
  (`Ollama(ip="<laptop-ip>")`) is much faster.
- A good bridge mission: write a function `do(action)` that maps words ("left", "spin", "nod") to car moves.
  That's exactly what the AI driver does — the AI just chooses the word.
