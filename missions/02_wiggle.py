# Mission 2: Wiggle!
# Turn the front wheels and the camera head left and right.
#
# TRY THIS: make the head say "no" (left-right) and then "yes" (up-down).

import time
from picarx import Picarx

px = Picarx()

for _ in range(3):
    px.set_dir_servo_angle(-30)   # wheels left  (-30 to 30)
    px.set_cam_pan_angle(-40)     # head left    (-90 to 90)
    time.sleep(0.5)
    px.set_dir_servo_angle(30)    # wheels right
    px.set_cam_pan_angle(40)      # head right
    time.sleep(0.5)

# look straight again
px.set_dir_servo_angle(0)
px.set_cam_pan_angle(0)
px.set_cam_tilt_angle(0)          # head up/down (-35 to 35)
