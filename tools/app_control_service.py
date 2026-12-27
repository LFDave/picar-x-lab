#!/usr/bin/env python3
"""Start tools/app_control.py (our version of SunFounder's 12.app_control.py) as a boot service.

picarx calls os.getlogin() to own its config file, which fails without a login terminal.
This launcher answers that call with the car's user, then runs app_control.py.
"""
import os
import runpy
import sys

user = os.environ.get("PICARX_USER", "picaradm")
os.getlogin = lambda: user

example_dir = os.path.expanduser(f"~{user}/picar-x/example")
os.chdir(example_dir)
sys.path.insert(0, example_dir)
app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_control.py")
sys.argv = [app]
runpy.run_path(app, run_name="__main__")
