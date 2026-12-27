# Your playground! Write anything you like here.
#
# Useful commands:
#   px.forward(speed)           speed 0..100
#   px.backward(speed)
#   px.stop()
#   px.set_dir_servo_angle(a)   wheels, -30 (left) .. 30 (right)
#   px.set_cam_pan_angle(a)     head left/right, -90 .. 90
#   px.set_cam_tilt_angle(a)    head down/up, -35 .. 35
#   px.get_distance()           cm to the nearest thing in front
#   time.sleep(seconds)         wait

import time
from picarx import Picarx

px = Picarx()

try:
    pass   # <- replace this line with your code
finally:
    px.stop()
