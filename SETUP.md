# PiCar-X setup guide (for the grown-up)

Hardware: SunFounder PiCar-X v2.0 with a Raspberry Pi 5.
Plan: Raspberry Pi OS + Python first, so we can test and calibrate everything safely.
EzBlock (block coding) is optional later, on the same SD card (re-imaged).

How everything connects (diagram, Wi-Fi, remote control vs. programming, AI): [docs/how-it-works.md](docs/how-it-works.md)  
More background (pin map, install quirks, resources): [docs/findings.md](docs/findings.md)

---

## 0. Before you start

- Charge the battery: plug the battery cable in, then a USB-C charger (5 V / 3 A) into the Robot HAT.
  The red light goes off when it's full. If both battery LEDs are off, it needs charging.
- During long sessions you can leave the USB-C cable in. It runs the Pi and charges at the same time.
- Servos: **never turn a servo by hand while the power is on.**

## 1. Flash Raspberry Pi OS onto the microSD card

1. Open **Raspberry Pi Imager** and click **Choose device**, then **Raspberry Pi 5**.
2. Under **Choose OS** pick **Raspberry Pi OS (64-bit)**. Do not use the 32-bit version.
3. Under **Choose storage** pick the microSD card (64 GB "Storage Device"). Check it's the card, not your laptop disk!
4. Under customisation (Imager 2.x asks for these as you go; in 1.x press Ctrl+Shift+X):
   | Setting | Value |
   |---|---|
   | Hostname | `picarx` |
   | Username / password | your choice (e.g. `pi`). Write it down. |
   | Wi-Fi | your home SSID and password, country `CH` |
   | Locale | Europe/Zurich, keyboard `ch` |
   | SSH | **enabled**, password authentication |
   | Raspberry Pi Connect | optional, skip |
5. Write. It takes a few minutes and verifies at the end.

## 2. First boot

1. Put the card into the Pi on the car. Switch the Robot HAT power **ON**.
2. Wait about 2 minutes, then from your computer:
   ```bash
   ping picarx.local
   ssh pi@picarx.local
   ```
   (Replace `pi` with your username.)

## 3. Install the PiCar-X software (on the Pi, over SSH)

```bash
git clone https://github.com/LFDave/picar-x-lab.git
cd picar-x-lab
bash tools/install_on_pi.sh
sudo reboot
```

This follows SunFounder's "Install All the Modules" page: robot-hat (branch 2.5.x), vilib, picar-x (branch 2.1.x),
I2C enabled, and `i2samp.sh` for the speaker (answer `y` to its questions).
Check the hat is seen: `sudo i2cdetect -y 1`. You should see `14` in the table (the Robot HAT).

## 4. About servo zeroing (read this before moving any servo)

SunFounder's "servo zeroing" (`servo_zeroing.py`, the **Zero** button on newer HATs, or USR+RST in EzBlock) is meant to be done
**during assembly, before the servo arm is screwed on**. A servo fitted at a random angle can jam against the frame and burn out.

- If you zeroed each servo while assembling: you're fine, skip zeroing.
- If you did **not**: do step 5 with a hand on the power switch. If a servo buzzes, strains or hits the frame,
  switch off at once, unscrew that servo arm, run `sudo python3 ~/picar-x/example/servo_zeroing.py` with the servo in P11,
  and re-fit the arm in the straight position.

## 5. Calibrate (wheels up, car on a box)

```bash
cd ~/picar-x/example
sudo python3 1.cali_servo_motor.py
```

| Key | Does |
|---|---|
| `R` | test all 3 servos |
| `1` then `W`/`S` | straighten the front wheels |
| `2` then `W`/`S` | level the camera pan |
| `3` then `W`/`S` | level the camera tilt |
| `E` | test forward drive |
| `4` / `5` then `Q` | pick left/right motor, flip its direction if it spins backwards |
| `Space`, then `y` | save; `Ctrl+C` to exit |

Grayscale/cliff sensor (needs about 15 cm of black tape on the floor):

```bash
sudo python3 1.cali_grayscale.py
```
`Q` = line sweep over the tape, `E` = cliff reference with the car held in the air, `Space` = save.

## 6. Health check (wheels still up)

```bash
cd ~/picar-x-lab
sudo python3 tools/health_check.py
```

It steps through steering, pan, tilt, both motors, ultrasonic and grayscale, and prints a summary.
Then put the car on the floor and try SunFounder's keyboard drive:

```bash
cd ~/picar-x/example && sudo python3 3.keyboard_control.py
```
`w/a/s/d` drive, `i/j/k/l` head, Ctrl+C twice to quit.

### Troubleshooting

| Problem | Try |
|---|---|
| `picarx.local` not found | wait longer; check Wi-Fi details in Imager; look for the Pi's IP in your router |
| A servo doesn't move | check its cable: steering = P2, pan = P0, tilt = P1; brown wire to the edge marked `-` |
| A servo buzzes or strains | power off now, see step 4 |
| One wheel spins backwards | calibration, keys `4`/`5` then `Q` |
| Car pulls to one side | calibration, key `1`, straighten the wheels |
| Motors don't spin, servos work | battery low (charge it); check motor cables on the HAT |
| Ultrasonic always -1 / -2 | check the 4-wire cable to D2/D3 |
| No sound | run `sudo bash ~/robot-hat/i2samp.sh` again and reboot |

## 7. Drive it with the phone (SunFounder Controller app)

1. Install **SunFounder Controller** (Google Play / App Store). Phone and car on the same Wi-Fi.
2. Install the app control as a boot service, once: `ssh picarx 'cd picar-x-lab && bash tools/install_app_service.sh'`.
   From then on it starts by itself when the car is switched on (`tools/app_control.py`, our version of SunFounder's
   `12.app_control.py`). Camera stream: `http://picarx.local:9000/mjpg`.
   Stop / start / check by hand: `ssh picarx 'sudo systemctl stop|start|status picarx-app'`.
3. In the app: create a controller and pick the **PiCar-X** preset. On Android the preset list **scrolls sideways**:
   PiCar-X is off to the right, past Blank, GalaxyRVR, Pico 4WD, Zeus Car, PiDog, Dual Stick and Single Stick.
4. Connect, choose the car (or enter its IP), tap **Run**. Left stick drives, right stick moves the camera head;
   switches turn on obstacle avoidance, line following, colour/face/object recognition.
   - **Obstacle avoidance:** drives straight at speed 15, stops under 25 cm and says "obstacle found, stopping",
     drives on when the way is clear (over 35 cm). Stops at table edges.
   - **Line following:** smooth steering like mission 7, waits while an obstacle is under 15 cm, stops at table edges.
5. Only one program can use the motors. `tools/run.sh` pauses the app service for a mission and starts it again afterwards.

Put the car on the floor before driving with the app, not on a table.

## 7a. Steering website and modes

Open **http://picarx.local:8080** (or the car's IP) on any phone, tablet or laptop on the home Wi-Fi.
If `picarx.home` or `picarx.local` gives "address not found" in Chrome, use the IP or turn off Chrome's Secure DNS.

- Joystick, STOP, top speed (motor power in %, 10 slow to 80 fast), camera head sliders, battery in the header.
- Modes: Selbst fahren, Linie folgen, Hindernisse, Sprachsteuerung, Person folgen, Objekt folgen, Zufallsfahrt,
  Singen, **Was ist das?** (names the objects it sees, boxes on the camera picture), **Schatzsuche** (game: the car
  asks for an object, you bring it and hold it in front of the camera; 5 rounds, 60 s each, say "weiter" or
  press "Überspringen" to skip).
- **Eigene KI**: teach the car your own things (your pet, a toy). Type a class name, hold the thing in front of
  the camera and keep "Fotos aufnehmen" pressed (about 3 photos a second, 20+ from different sides). The car then
  shows "Bello 91 %" or "unbekannt" and reacts (say the name, bark, meow or nothing). New classes any time, no
  retraining. The slider sets how similar a picture must be (locker ↔ streng). A class "nichts" with photos of the
  usual surroundings cuts false alarms. Photos stay on the car in `/home/picaradm/picarx-ki/`.
- **Ton aus / Ton an** in the header: all car sounds are off after every start; switch them on when wanted.
- If the phone app's obstacle switch is on, the phone app wins: switch it off there to stop obstacle mode.
- **For AI agents**: the page links an agent guide at `/llms.txt`. Claude Code can drive the car through MCP:
  `claude mcp add --transport http picarx http://picarx.local:8080/mcp`.
- Object recognition knows the 80 COCO object kinds (cup, bottle, book, phone, banana, apple, teddy bear, ...).
  It needs light: in a dark room it sees little.

## 8. Your kid's workflow

- **Quickest:** edit a mission on the laptop, then run it on the car with `tools/run.sh 7` (number or name).
  It copies the file as it is (no commit needed) and runs it; Ctrl+C stops the program and the motors.
- **Alternative:** VS Code on your computer with the *Remote - SSH* extension: connect to `pi@picarx.local`,
  open `~/picar-x-lab`, edit a mission, run it in the terminal with `sudo python3 missions/01_hello_car.py`.
- **Without a computer:** the Pi desktop (HDMI monitor + keyboard), Thonny editor. Note `sudo` is needed for the hardware.
- Save work to GitHub from the Pi: `git add . && git commit -m "my square" && git push`.

## 9. Later, optional: EzBlock (block coding)

EzBlock needs its **own SD-card image** ("Raspberry Pi OS with EzBlock pre-installed"), so it replaces this setup.
**Push the kid's work to GitHub first**, or use a second microSD card.

- Pi 5: SunFounder's PiCar-X docs still say EzBlock doesn't support the Pi 5, but EzBlock's own release notes
  (ezblock.cc/download/v31.html, Nov 2024) say "Compatible with Raspberry Pi 5" (Bookworm-based). It works but is newer, so expect rough edges.
- Flash: download the image zip from ezblock.cc/download/v31.html, then in Imager pick **Use Custom** and choose the file.
  SunFounder recommends **Imager v1.9.6** for this, because Imager 2.x couldn't set Wi-Fi on custom images. The EzBlock release notes
  (2026-06-02) now say "Fix Wi-Fi connection", so Imager 2.x may work; if Wi-Fi fails, use 1.9.6 or set Wi-Fi in the app.
- App: **EzBlock Studio** for iOS/Android, or the web version at ezblock.cc/ezblock-studio.
- Connect: power the car, wait for the boot sound, connect over Bluetooth (device `ezb-Raspberry`), enter Wi-Fi, pick the product, give it a name.
- Calibrate in the app (Settings, then Calibrate) for the camera and the front wheels.
- **Do not** use the USR+RST "servo zeroing" on an assembled car (see step 4).

To go back to Python, re-flash Raspberry Pi OS and repeat steps 1 to 5.
