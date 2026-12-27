# Findings

What we learned setting up this PiCar-X (v2.0, Raspberry Pi 5, December 2026).
Each item says where it comes from, so it can be checked again later.

## Hardware and library facts

| Fact | Source |
|---|---|
| Servo ports: **P0 = camera pan, P1 = camera tilt, P2 = steering** | `Picarx.__init__` in sunfounder/picar-x, branch 2.1.x |
| Motor pins: D4, D5 (direction), P13, P12 (PWM) | same |
| Grayscale sensor: A0, A1, A2. Ultrasonic: D2 (trig), D3 (echo) | same |
| Calibration is saved in `/opt/picar-x/picar-x.conf` and loaded by every `Picarx()` | same (`Picarx.CONFIG`) |
| `Picarx()` calls `reset_mcu()` on start and needs `sudo` to reach the hardware | same; every SunFounder example runs with `sudo python3` |
| `get_distance()` returns cm; negative values (-1, -2) mean no valid reading | robot-hat Ultrasonic |
| Software branches: robot-hat `2.5.x`, picar-x `2.1.x`, vilib default branch | SunFounder "Install All the Modules" page |

## First test of this car (2026-12-27)

Raspberry Pi 5 Model B Rev 1.1, 8 GB, Raspberry Pi OS Trixie 64-bit, robot-hat 2.5.8, vilib 0.4.0, picar-x 2.1.0.

| Part | Result |
|---|---|
| Robot HAT on I2C | answers at **0x14** (`sudo i2cdetect -y 1`). SunFounder's I2C appendix mentions 0x48, which is a different device. |
| Steering, camera pan, camera tilt | all straight at 0°, calibration offsets **0 / 0 / 0**, so the servos were zeroed correctly during assembly |
| Rear motors | both forward and both backward, direction calibration `[1, 1]` |
| Ultrasonic | follows a hand from 42 cm down to 4 cm, 0 read errors in 30 samples |
| Grayscale | reads steady values (~[386, 432, 517] on a box); **not calibrated yet** (needs black tape) |
| Speaker | `picarx.tts.Espeak` speaks; sound card `snd_rpi_hifiberry_dac` |
| Camera | first **not detected**; after reseating the ribbon cable at both ends it shows as `ov5647` (5 MP) in `rpicam-hello --list-cameras`, `rpicam-still` takes a sharp photo and `import vilib` works. Pi 5 needs the 22-pin camera cable. |

Calibration was done over SSH without the interactive tool, with `Picarx().dir_servo_calibrate(v)`,
`cam_pan_servo_calibrate(v)`, `cam_tilt_servo_calibrate(v)` and `motor_direction_calibrate(motor, ±1)`.
They write `/opt/picar-x/picar-x.conf`, which is created on the first `Picarx()` call.

## Floor sensor and line following (2026-12-27)

- **`get_line_status()` returns 1 for the black line and 0 for the light floor** (robot-hat `Grayscale_Module.read_status`:
  `0 if data > reference else 1`). The comment in SunFounder's `6.line_tracking.py` says the opposite.
- Readings on a light wooden table with black electrical tape (left / middle / right):
  table ~1026 / 792 / 1442, tape 125 / ~147 / 220, car in the air ~13 / 13 / 13.
  The three sensors differ a lot on the same surface, so each needs its own threshold.
- Saved: `line_reference = [576, 470, 831]` (halfway table/tape), `cliff_reference = [72, 80, 120]` (halfway air/tape).
  Calibrated over SSH with fixed positions (all on table, tape under left, tape under right, in the air) instead of
  `1.cali_grayscale.py`; a timed "slide the car" approach didn't work remotely.
- Reading right after `Picarx()` (0.5 s) returned `[2571, 3085, 3599]` = bytes `0x0A0B 0x0C0D 0x0E0F`: junk while the HAT
  restarts. Wait about 1 s or more.
- `missions/06_follow_the_line.py`, track with 2 curves on a table: run 1 (steer 0/±20) lost the line in the first curve;
  run 2 (±30 plus search toward the last-seen side) followed both curves; run 3 (gentle ±12 when the line is under two
  sensors) followed both curves, still weaving (camera frames every 0.5 s), and the cliff stop halted it at the table edge.
- `missions/07_smooth_line.py` (proportional steering from the raw values, with `DEBUG = True` logging every sample)
  on the same track: run 4 (`SMOOTH = 0.5`, 30 % slowdown in curves) lost the tape for 0.64 s in curve 1 and 0.48 s in
  curve 2, with 50 of 172 samples at full lock; run 5 (`SMOOTH = 0.3`, 50 % slowdown) lost it for 0.67 s in curve 1,
  0.15 s in curve 2, 13 of 149 samples at full lock, and stopped right at the tape's end.
- **Curve 1 is tighter than the car's turning circle**: even at full lock (-30°) the sensors leave the tape, and no
  tuning changed that. Rough estimate: about 15 cm between the axles and 30° maximum steering give a smallest radius of
  about 25-30 cm, so lay curves with a radius of 35-40 cm or more.
- Recording runs: `rpicam-still -n -t 20000 --timelapse 500 --width 640 --height 480 -o /tmp/run/f%03d.jpg` in the
  background while the mission runs; photos go to `runs/` on the laptop, which git ignores.

## Obstacle stop and phone app (2026-12-27)

- `px.get_distance()` calls `Ultrasonic.read(times=10)`; each try waits up to 0.03 s for an echo, so with nothing in
  range one call can block for roughly 0.6 s. With an object in range a reading took 6-7 ms on the car. Inside driving
  loops use `px.ultrasonic.read(1)`. Missions 6 and 7 check 10x per second and wait while something is closer than 15 cm.
- `12.app_control.py` needs `sunfounder_controller`, which "Install All the Modules" doesn't install. It's in
  `tools/install_on_pi.sh` now (github.com/sunfounder/sunfounder-controller, `pip3 install . --break-system-packages`).
- SunFounder Controller app on Android: the **PiCar-X preset is hidden off to the right** of a sideways-scrolling list
  (Blank, GalaxyRVR, Pico 4WD Car v2, Zeus Car, PiDog, Dual Stick, Single Stick, ...). With it, `12.app_control.py`
  connected and drove the car; camera stream at `http://<car>:9000/mjpg`.

- `12.app_control.py` sets steering, motors and the camera head on every loop and holds the camera, so no mission can run
  alongside it. Solution: run it as the `picarx-app` systemd service and let `tools/run.sh` stop it for a mission and
  start it again on exit (tested: service active and ports 8765/9000 back after the run).
- As a systemd service, `Picarx()` crashes at `fileDB(config, 777, os.getlogin())` with `OSError: [Errno -2]`, even when
  wrapped in `script` for a pseudo-terminal. `tools/app_control_service.py` replaces `os.getlogin` with the car's user.
- `tools/app_control.py` (GPL-2.0, from 12.app_control.py): obstacle mode at speed 15 that stops under 25 cm, says
  "obstacle found, stopping" (`picarx.tts.Espeak`) and resumes over 35 cm; line mode with mission 7's steering,
  obstacle wait under 15 cm and edge stop. Both tested in the app on 2026-12-27 and worked.

## Install notes (Raspberry Pi OS Trixie, 64-bit)

- The user created in Imager **needs a password for sudo** on Trixie. We added `/etc/sudoers.d/010_picaradm-nopasswd`
  (key-only SSH, see below), because the install, calibration and every car program run with `sudo`.
- SSH hardening on the car: `/etc/ssh/sshd_config.d/10-keys-only.conf` with `PasswordAuthentication no`,
  `KbdInteractiveAuthentication no`, `PermitRootLogin no`. Laptop side: `~/.ssh/picarx` key and a `Host picarx` entry.
- `i2cdetect` is in `/usr/sbin`, so as a normal user run `sudo i2cdetect -y 1`.
- `i2samp.sh` needs a terminal (`/dev/tty`); run over plain SSH it skips its last interactive step. Sound worked anyway after a reboot.
- `import vilib` fails with "No camera number 0 found" when no camera is connected; `import picarx` doesn't need vilib.
- `robot_hat.utils.enable_speaker()` works but is deprecated in favour of `device.enable_speaker()`.

- SunFounder's page shows `sudo pip3 install . --break`. On Trixie the full flag is
  `--break-system-packages` (system Python is "externally managed"). `tools/install_on_pi.sh` uses the full flag.
- Use the 64-bit OS. SunFounder says not to use 32-bit.
- I2C must be on. The install script runs `sudo raspi-config nonint do_i2c 0`. Check with `i2cdetect -y 1`.
- Sound needs `sudo bash ~/robot-hat/i2samp.sh`; it can need a second run plus a reboot.
- Raspberry Pi Connect (offered in Imager's customisation) is not needed; we left it off.

## Servo zeroing risk

- Servos ship at a random angle. SunFounder's zeroing (`servo_zeroing.py`, the Zero button on newer HATs,
  or USR+RST in EzBlock OS) sets 0°, and is meant to be done **before each servo arm is screwed on**.
- A servo fitted at the wrong angle can jam against the frame and "block and burn out" (SunFounder, Pi-Crawler EzBlock quick guide).
- Never turn a servo by hand while powered.
- Consequence for us: we test and calibrate in Python first (`1.cali_servo_motor.py`, small offsets),
  and never run USR+RST zeroing on the assembled car.

## Calibration scripts (in `~/picar-x/example`)

- `1.cali_servo_motor.py`: R test servos; 1/2/3 pick steering/pan/tilt then W/S adjust; E test drive;
  4/5 pick left/right motor then Q flip direction; Space then y to save.
- `1.cali_grayscale.py`: needs ~15 cm of black tape. Q line sweep, E cliff reference (car held in the air), Space save.
- Other examples: `2.move.py`, `3.keyboard_control.py` (w/a/s/d, i/j/k/l), `4.avoiding_obstacles.py`,
  `5.cliff_detection.py`, `6.line_tracking.py`, `7.computer_vision.py` and more up to `21.*` (voice and LLM demos).

## EzBlock (block coding)

- EzBlock needs its **own SD-card image** ("Raspberry Pi OS with EzBlock pre-installed"); it cannot be added to
  a normal Raspberry Pi OS install. Re-flashing wipes this setup, so push work to GitHub first.
- **Pi 5 support is contradictory:** the PiCar-X v2.0 docs say EzBlock does not support the Pi 5, but EzBlock's
  release notes (ezblock.cc/download/v31.html, entry 2024-11-18) say "Compatible with Raspberry Pi 5" and Bookworm.
  The notes file is named `release_notes_Beta2.txt`, so treat it as beta.
- Download page: https://ezblock.cc/download/v31.html ("Raspberry Pi OS with Ezblock Pre-installed" + release notes).
- Flash with Imager **v1.9.6** ("Use Custom" + the downloaded image). SunFounder's install page says Imager 2.x can't set Wi-Fi on custom images.
  Alternative: skip Wi-Fi in Imager and set it in the app.
- **Wi-Fi fix:** the EzBlock release notes have a newer entry (2026-06-02) "Fix Wi-Fi connection". So the current image
  may no longer need the Imager 1.9.6 workaround. Not tested yet; if Wi-Fi from Imager 2.x fails, fall back to 1.9.6 or set Wi-Fi in the app.
- EzBlock Studio: iOS App Store, Google Play / APK, or web at ezblock.cc/ezblock-studio. No native Windows/macOS app.
- Connection: Bluetooth from the app, device name `ezb-Raspberry`; then Wi-Fi, product choice, a name; then calibrate
  in the app (Settings > Calibrate: pan/tilt and front wheels).

## Resources

See also [how-it-works.md](how-it-works.md) for the architecture diagram.


- https://docs.sunfounder.com/projects/picar-x-v20/de/latest/_shared/pi_start/install_os_trixie.html
- https://docs.sunfounder.com/projects/picar-x-v20/en/latest/python/install_all_modules.html
- https://docs.sunfounder.com/projects/picar-x-v20/en/latest/python/py_servo_adjust.html
- https://docs.sunfounder.com/projects/picar-x-v20/en/latest/python/python_calibrate.html
- https://docs.sunfounder.com/projects/picar-x-v20/en/latest/ezblock/quick_guide_on_ezblock.html
- https://docs.sunfounder.com/projects/pi-crawler/en/latest/ezblock/quick_guide_on_ezblock.html
- https://docs.sunfounder.com/projects/ezblock3/en/latest/quick_guide_3.2/install_ezblock_os.html
- https://ezblock.cc/download/v31.html: EzBlock OS v3.1 download (Pi 5 compatible, beta) and release notes
- https://ezblock.cc/ezblock-studio: EzBlock Studio in the browser
- https://docs.sunfounder.com/projects/ezblock3/en/latest/: EzBlock 3 docs
- https://github.com/sunfounder/picar-x (branch 2.1.x)

## Camera freezes when the head moves (2026-12-27)

- Symptom: "Camera frontend has timed out!" in the `picarx-app` log, then the camera watchdog restarts the program
  (website shows "keine Verbindung" for about 30 s). Singing stopped after the first verse because of this.
- Test 1: moving only the camera head (pan ±25°, tilt -5..10°, like the dance) for 17 s froze the camera.
  Moving only the steering servo for 18 s did not.
- Test 2, a few minutes later: head ±2° for 16 s, tilt only -5..10°, pan only ±25°: no freeze at all.
- So it's intermittent and not clearly the cable (the parent checked it, it sits tight). Other suspects: low battery
  at the time (about 7.1 V while charging), or interference from the head servos next to the camera cable.
- Workaround in software: the singing dance keeps the head still, and the watchdog waits until a song ends.
  If it comes back: note the battery voltage, and try moving the head by hand with the servos unpowered.

## Object recognition (2026-12-27)

- vilib's own `object_detect_switch` imports `tflite_runtime`, which has no wheel for Python 3.13 on Trixie.
  `sudo pip3 install ai-edge-litert --break-system-packages` (Google's successor) works; `tools/vision.py` uses it directly.
- `/opt/vilib/detect.tflite`: SSD MobileNet, input 300×300 uint8 RGB, outputs boxes/classes/scores/count (10 objects).
  `/opt/vilib/efficientdet_lite0.tflite` has raw outputs without NMS (19206 anchors), so it's not used.
- `coco_labels.txt` is "id name" with gaps in the ids; the class output is that id.
- Works on the Pi 5 CPU at about 4 checks a second next to everything else. In a dark room it only found a chair at 50 %.

## Own AI / image embedder (2026-12-28)

- Model: MediaPipe image embedder MobileNetV3 Small, float32
  (`storage.googleapis.com/mediapipe-models/image_embedder/mobilenet_v3_small/float32/latest/mobilenet_v3_small.tflite`,
  4 MB, saved to `/opt/picarx-ki/`). Input 1×224×224×3 float32, output 1024 numbers.
- Input scaling 0..1 separates far better than -1..1: consecutive frames 0.98, same scene 1.00, different scenes
  0.04–0.25 (cosine), against 0.30–0.40 for unrelated scenes with -1..1.
- First test: 8 photos of the room scene, then the same scene scored 94 %. Default threshold 65 %.
