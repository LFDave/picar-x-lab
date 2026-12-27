# Mission 6: Follow the line!
# The 3 floor sensors under the front see the black tape.
# If the tape is in the middle: drive straight. Left: steer left. Right: steer right.
# Ask a grown-up to calibrate the floor sensor first (see SETUP.md).
#
# Safety: the car stops at a table edge, when it loses the line, or after 30 seconds.
# It also waits while something is in front of it (closer than 15 cm), then drives on.
#
# TRY THIS: change SPEED, TURN or GENTLE. What happens on the curves?

import time
from picarx import Picarx
from picarx import utils
from picarx.tts import Piper

SPEED = 10        # slow! try 15 or 20 once it works
TURN = 30         # steer this much when only an outer sensor sees the line (0 to 30)
GENTLE = 12       # steer this little when the line is between two sensors
OBSTACLE_CM = 15  # wait if something is closer than this
MAX_SECONDS = 30  # stop after this many seconds

px = Picarx()
utils.enable_speaker()
tts = Piper()        # lets the car talk (German voice)
tts.set_model("de_DE-thorsten-medium")
time.sleep(1)     # let the car wake up
px.set_cam_tilt_angle(-35)   # look down at the line

start = time.time()
last_seen_line = time.time()
last_check = 0.0
last_side = "middle"   # where did we see the line last?

try:
    while time.time() - start < MAX_SECONDS:
        floor = px.get_grayscale_data()

        # 1. No floor? STOP! (table edge, stairs)
        if px.get_cliff_status(floor):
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

        # 2. Where is the line? 1 = black line, 0 = light floor   [left, middle, right]
        left, middle, right = px.get_line_status(floor)

        if left == 1 and middle == 1:
            px.set_dir_servo_angle(-GENTLE)  # line a bit left: steer a little left
            last_side = "left"
            last_seen_line = time.time()
        elif right == 1 and middle == 1:
            px.set_dir_servo_angle(GENTLE)   # line a bit right: steer a little right
            last_side = "right"
            last_seen_line = time.time()
        elif middle == 1:
            px.set_dir_servo_angle(0)        # line in the middle: straight
            last_side = "middle"
            last_seen_line = time.time()
        elif left == 1:
            px.set_dir_servo_angle(-TURN)    # line on the left: steer left
            last_side = "left"
            last_seen_line = time.time()
        elif right == 1:
            px.set_dir_servo_angle(TURN)     # line on the right: steer right
            last_side = "right"
            last_seen_line = time.time()
        else:
            # No sensor sees the line: steer hard to where we saw it last
            if last_side == "left":
                px.set_dir_servo_angle(-30)
            elif last_side == "right":
                px.set_dir_servo_angle(30)

        # 3. Lost the line for more than 1 second? Stop.
        if time.time() - last_seen_line > 1:
            print("Lost the line. Stopping.")
            break

        px.forward(SPEED)
        time.sleep(0.01)
except KeyboardInterrupt:   # Ctrl+C stops the program
    pass
finally:
    px.stop()
    px.set_dir_servo_angle(0)
    px.set_cam_tilt_angle(0)     # look up again
    print("Done.")
