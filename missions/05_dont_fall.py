# Mission 5: Don't fall off the table!
# The grayscale sensor under the front sees the floor.
# If there is no floor (a "cliff"), back up!
# Ask a grown-up to run the grayscale calibration first (see SETUP.md).
#
# TRY THIS FIRST ON THE FLOOR, with a dark edge, NOT on a real table.

import time
from picarx import Picarx

px = Picarx()

try:
    while True:
        floor = px.get_grayscale_data()
        if px.get_cliff_status(floor):
            print("Cliff! Backing up.")
            px.backward(30)
            time.sleep(0.5)
            px.stop()
        else:
            px.forward(20)
        time.sleep(0.05)
except KeyboardInterrupt:
    pass
finally:
    px.stop()
