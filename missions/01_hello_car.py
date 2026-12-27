# Mission 1: Hello, car!
# Make the car drive forward a little, then stop.
# Run it with:  sudo python3 missions/01_hello_car.py
#
# TRY THIS: change the speed (0 to 100) or the time. What happens?

import time
from picarx import Picarx

px = Picarx()

speed = 30        # how fast (0 = stop, 100 = full speed)
seconds = 1       # how long to drive

px.forward(speed)
time.sleep(seconds)
px.stop()
print("Done! The car drove forward.")
