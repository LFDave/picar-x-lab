# Mission 4: Parking sensor
# The ultrasonic "eyes" measure how far away things are (in cm).
# Drive forward, and stop before you bump into something!
#
# TRY THIS: back up and turn when something is close (that's obstacle avoidance!).

import time
from picarx import Picarx

px = Picarx()
SAFE_DISTANCE = 25   # cm

try:
    while True:
        distance = px.get_distance()
        print("Distance:", round(distance), "cm")

        if 0 < distance < SAFE_DISTANCE:
            px.stop()
            print("Too close! Stopping.")
        else:
            px.forward(25)

        time.sleep(0.1)
except KeyboardInterrupt:      # press Ctrl+C to stop the program
    pass
finally:
    px.stop()
