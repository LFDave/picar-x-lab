# Mission 7: Smooth line following (a bit of maths!)
# Mission 6 only knew "line yes / no" for each sensor, so the car wiggled.
# Here we use the real sensor numbers to work out HOW FAR the line is off-centre,
# and steer exactly that much. That's called "proportional steering".
# Ask a grown-up to calibrate the floor sensor first (see SETUP.md).
#
# Safety: stops at a table edge, when it loses the line, or after 30 seconds.
# It also waits while something is in front of it (closer than 15 cm), then drives on.
#
# TRY THIS: change STEER. Too small = it misses curves. Too big = it wiggles again.

import time
from picarx import Picarx
from picarx import utils
from picarx.tts import Piper

# Sensor numbers measured on our table and tape: [left, middle, right]
TABLE = [1026, 792, 1442]   # light floor
TAPE = [125, 147, 220]      # black tape

SPEED = 12          # speed on straight parts
STEER = 30          # how hard to steer when the line is fully at one side
SMOOTH = 0.3        # 0 = jumpy steering, 0.9 = very calm (but slow to react)
OBSTACLE_CM = 15    # wait if something is closer than this
MAX_SECONDS = 30
DEBUG = False       # True = print the numbers while driving


def darkness(values):
    """How dark each sensor sees: 0.0 = table, 1.0 = tape."""
    result = []
    for i in range(3):
        d = (TABLE[i] - values[i]) / (TABLE[i] - TAPE[i])
        result.append(min(1.0, max(0.0, d)))   # keep it between 0 and 1
    return result


px = Picarx()
utils.enable_speaker()
tts = Piper()        # lets the car talk (German voice)
tts.set_model("de_DE-thorsten-medium")
time.sleep(1)                    # let the car wake up
px.set_cam_tilt_angle(-35)       # look down at the line

start = time.time()
last_seen_line = time.time()
last_check = 0.0
angle = 0.0
position = 0.0

try:
    while time.time() - start < MAX_SECONDS:
        values = px.get_grayscale_data()

        # 1. No floor? STOP!
        if px.get_cliff_status(values):
            px.stop()
            print("Edge! Stopping.")
            tts.say("Gestoppt, Kante erkannt")
            break

        # Something in front of us? Wait until it's gone.
        if time.time() - last_check > 0.1:      # measure 10 times per second
            last_check = time.time()
            distance = px.ultrasonic.read(1)    # 1 quick try (get_distance() tries 10x, too slow)
            if 0 < distance < OBSTACLE_CM:
                px.stop()
                print(f"Obstacle at {distance:.0f} cm! Waiting...")
                tts.say("Gestoppt, Hindernis erkannt")
                while 0 < px.ultrasonic.read(1) < OBSTACLE_CM and time.time() - start < MAX_SECONDS:
                    time.sleep(0.1)
                print("Free again, go!")
                last_seen_line = time.time()    # waiting doesn't count as losing the line

        left, middle, right = darkness(values)
        total = left + middle + right

        if total > 0.3:
            # 2. Where is the line? -1 = far left, 0 = middle, +1 = far right
            position = (right - left) / total
            last_seen_line = time.time()
        # else: line lost, keep the last position, so we keep turning towards it

        # 3. Lost the line for more than 1 second? Stop.
        if time.time() - last_seen_line > 1:
            print("Lost the line. Stopping.")
            break

        # 4. Steer in proportion, but smoothly (mix old and new angle)
        target = STEER * position
        angle = SMOOTH * angle + (1 - SMOOTH) * target
        px.set_dir_servo_angle(angle)

        # 5. Slow down in curves (down to half speed)
        px.forward(SPEED * (1 - 0.5 * abs(position)))

        if DEBUG:
            print(f"{time.time() - start:5.2f}s values={values} pos={position:+.2f} angle={angle:+.1f}")
        time.sleep(0.02)
except KeyboardInterrupt:
    pass
finally:
    px.stop()
    px.set_dir_servo_angle(0)
    px.set_cam_tilt_angle(0)
    print("Done.")
