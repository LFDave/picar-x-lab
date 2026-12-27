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

## Install notes (Raspberry Pi OS Trixie, 64-bit)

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
