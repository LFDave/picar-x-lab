# Car setup

## Goal

A parent with no robotics background gets a freshly assembled SunFounder PiCar-X v2.0 (Raspberry Pi 5) from
"assembled" to "tested and calibrated", safely, with the steps written down so it can be repeated.

## Scope

In: flashing Raspberry Pi OS, first boot, SSH with a key, installing SunFounder's libraries, servo and sensor
calibration, a health check, troubleshooting. Out: EzBlock (block coding) for now, see [SETUP.md](../SETUP.md) step 9;
servo zeroing on an assembled car (risky, see [docs/findings.md](../docs/findings.md)); the SSH key in the imaging
step and HTTPS for the website are ideas in [BACKLOG.md](../BACKLOG.md).

## Requirements

| ID | Requirement |
|---|---|
| SET-1 | Raspberry Pi OS Trixie 64-bit is flashed with Raspberry Pi Imager, Wi-Fi and SSH set in Imager; the user name is not guessable |
| SET-2 | Login is by SSH key only; password login and root login are off |
| SET-3 | Admin user has passwordless sudo (needed for the hardware and for agents) |
| SET-4 | `tools/install_on_pi.sh` installs robot-hat 2.5.x, vilib, picar-x 2.1.x, sunfounder-controller, LiteRT, I2C and sound in one run |
| SET-5 | Servos are calibrated without servo zeroing; offsets live in `/opt/picar-x/picar-x.conf` |
| SET-6 | Floor sensor references are calibrated on the real table and tape |
| SET-7 | `tools/health_check.py` tests every servo, motor and sensor and prints a summary |

## Acceptance criteria

- From a blank microSD card, following [SETUP.md](../SETUP.md) gives a car that passes the health check.
- `ssh picarx` works with the key; `ssh -o PreferredAuthentications=password picarx` is refused.

## Design notes

- Steps: [SETUP.md](../SETUP.md). Facts and their sources: [docs/findings.md](../docs/findings.md).
- The laptop reaches the car as `picarx` via `~/.ssh/config` (`HostName picarx.home`, key `~/.ssh/picarx`).
  `picarx.local` (mDNS) also works but failed once after a reboot.
- `.env` (git-ignored) holds the car's user name; agents never read or use the password.

## Open decisions

- EzBlock later or never (Pi 5 support exists from EzBlock 3.1, see SETUP step 9).
