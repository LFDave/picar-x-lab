# Mission 3: Square dance
# Use a LOOP and a FUNCTION to drive in a (wobbly) square.
#
# TRY THIS: can you make a triangle? A figure eight? Your own dance?

import time
from picarx import Picarx

px = Picarx()


def drive_straight(seconds):
    px.set_dir_servo_angle(0)
    px.forward(30)
    time.sleep(seconds)


def turn_left(seconds):
    px.set_dir_servo_angle(-30)
    px.forward(30)
    time.sleep(seconds)


try:
    for side in range(4):
        print("Side", side + 1)
        drive_straight(1)
        turn_left(1.2)      # change this until the corner looks right
finally:
    px.stop()
    px.set_dir_servo_angle(0)
