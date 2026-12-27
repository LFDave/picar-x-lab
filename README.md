# 🚗 PiCar-X Lab

This is your robot car's code! Each file in `missions/` is a small program that makes the car do something.

## How to run a mission

1. Switch the car **ON** and wait for it to start (about a minute).
2. Open the terminal connected to the car.
3. Type this and press Enter:

```bash
cd ~/picar-x-lab
sudo python3 missions/01_hello_car.py
```

To stop a program that keeps running, press **Ctrl + C**.

From the laptop it's even quicker: in the `picar-x-lab` folder type `tools/run.sh 1` (or 2, 3, ...).
It sends the mission as you just changed it to the car and runs it.

## Missions

| # | File | What you learn |
|---|---|---|
| 1 | `01_hello_car.py` | drive and stop, change numbers |
| 2 | `02_wiggle.py` | steering and moving the head |
| 3 | `03_square_dance.py` | loops and functions |
| 4 | `04_parking_sensor.py` | sensors and `if` decisions |
| 5 | `05_dont_fall.py` | the floor sensor (ask a grown-up first) |
| 6 | `06_follow_the_line.py` | follow black tape with the floor sensors (ask a grown-up first) |
| 7 | `07_smooth_line.py` | smooth line following with a bit of maths (proportional steering) |
| ★ | `my_playground.py` | anything you want! |

Each mission has a **TRY THIS** idea at the top. Change something, run it again, see what happens!

## How does it work?

See the picture in [docs/how-it-works.md](docs/how-it-works.md): which part is the brain, the muscles and the memory,
and the difference between *driving* the car and *programming* it.

## Robot rules

1. Start slow: speed 30 or less until you know what your code does.
2. Test on the floor, never on a table.
3. Don't turn the wheels or the head with your hands while the car is on.
4. When the battery lights go out, charge it.
5. Save your work: `git add .`, `git commit -m "what I did"`, `git push`.
