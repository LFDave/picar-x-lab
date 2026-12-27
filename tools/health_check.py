#!/usr/bin/env python3
"""PiCar-X health check: tests every servo, motor and sensor, one step at a time.

Run on the Pi with the car's WHEELS OFF THE GROUND (put it on a box or a cup):

    sudo python3 tools/health_check.py

Press Enter to run each step. Answer y/n so you get a summary at the end.
Run the calibration (1.cali_servo_motor.py) first if the wheels don't point straight.
"""
import time

from picarx import Picarx

results = {}


def step(name, instructions, action):
    print(f"\n=== {name} ===")
    print(instructions)
    input("Press Enter to start...")
    try:
        action()
    except Exception as exc:  # keep going so we see every problem at once
        print(f"ERROR: {exc}")
        results[name] = "error"
        return
    answer = input("Did that look right? [y/n] ").strip().lower()
    results[name] = "ok" if answer.startswith("y") else "PROBLEM"


px = Picarx()


def center_all():
    px.set_dir_servo_angle(0)
    px.set_cam_pan_angle(0)
    px.set_cam_tilt_angle(0)
    time.sleep(0.5)


def sweep(setter, angles):
    for a in angles:
        setter(a)
        time.sleep(0.4)
    setter(0)
    time.sleep(0.4)


def test_steering():
    sweep(px.set_dir_servo_angle, [0, -30, 0, 30, 0])


def test_pan():
    sweep(px.set_cam_pan_angle, [0, -45, 0, 45, 0])


def test_tilt():
    sweep(px.set_cam_tilt_angle, [0, -20, 0, 30, 0])


def test_forward():
    px.forward(30)
    time.sleep(1.5)
    px.stop()


def test_backward():
    px.backward(30)
    time.sleep(1.5)
    px.stop()


def test_turning_drive():
    px.set_dir_servo_angle(-30)
    px.forward(30)
    time.sleep(1)
    px.set_dir_servo_angle(30)
    time.sleep(1)
    px.stop()
    px.set_dir_servo_angle(0)


def test_ultrasonic():
    for _ in range(10):
        d = px.get_distance()
        print(f"  distance: {d:.1f} cm" if d >= 0 else f"  distance: no reading ({d})")
        time.sleep(0.3)


def test_grayscale():
    for _ in range(10):
        print(f"  grayscale [left, middle, right]: {px.get_grayscale_data()}")
        time.sleep(0.3)


try:
    center_all()
    step("Steering", "Front wheels should turn left, center, right, center.", test_steering)
    step("Camera pan", "Camera should look left, center, right, center.", test_pan)
    step("Camera tilt", "Camera should look down, center, up, center.", test_tilt)
    step("Motors forward", "Both rear wheels should spin FORWARD for 1.5 s.", test_forward)
    step("Motors backward", "Both rear wheels should spin BACKWARD for 1.5 s.", test_backward)
    step("Steer while driving", "Wheels spin forward, steering left then right.", test_turning_drive)
    step("Ultrasonic", "Move your hand in front of the 'eyes' (5-50 cm). Numbers should change.", test_ultrasonic)
    step("Grayscale", "Hold white paper, then something black, under the front sensor. Numbers should change.", test_grayscale)
finally:
    px.stop()
    center_all()

print("\n=== Summary ===")
for name, status in results.items():
    print(f"  {name:22s} {status}")
if all(s == "ok" for s in results.values()):
    print("\nAll good! The car is ready.")
else:
    print("\nSee the troubleshooting table in SETUP.md for each PROBLEM.")
