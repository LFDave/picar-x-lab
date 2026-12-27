# PiCar-X phone-app remote control (SunFounder Controller app, "PiCar-X" preset).
#
# Based on SunFounder's picar-x example 12.app_control.py (branch 2.1.x),
# https://github.com/sunfounder/picar-x, licensed GPL-2.0. Modified for picar-x-lab:
#   - line following (switch I) uses the smooth steering of missions/07_smooth_line.py,
#     stops at a table edge (says "stopped, edge found") and waits while an obstacle is in front
#   - obstacle mode (switch E) drives slowly, stops at an obstacle and says "stopped, obstacle found",
#     drives on once the way is clear; also stops at a table edge
#   - distance is read with one quick try (get_distance() retries 10x and can block ~0.6 s)
#   - steering website on port 8080 (tools/web_control.py), sharing this one Picarx with the app
#   - extra modes from tools/modes.py (voice control, random driving, singing, person/object following),
#     all speech in German (Piper voice de_DE-thorsten-medium)
# Runs as the picarx-app service (tools/picarx-app.service); tools/run.sh pauses it during missions.

from sunfounder_controller import SunFounderController
from picarx import Picarx
from picarx import utils
from picarx.music import Music
from vilib import Vilib
import os
import threading
import time
from time import sleep

try:
    from tflite_runtime.interpreter import Interpreter
    TF_SUPPORTED = True
except ImportError:
    TF_SUPPORTED = False

# reset robot_hat
utils.reset_mcu()
sleep(0.2)

# init SunFounder Controller class
sc = SunFounderController()
sc.set_name('Picarx-001')
sc.set_type('Picarx')
sc.start()

# steering website (same program, so it never fights the app over the motors)
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import web_control as web
web.start()

# init picarx
px = Picarx()
speed = 0

VOICE_SPEED = 50  # default speed for voice commands (independent of joystick speed)
VOICE_ACTION_TIME = 2.0  # seconds a voice action keeps executing (matches turn maneuver ~2s)

current_line_state = None
last_line_state = "stop"
LINE_TRACK_SPEED = 10
LINE_TRACK_ANGLE_OFFSET = 20

AVOID_OBSTACLES_SPEED = 15   # SunFounder used 40
REVERSE_MAX = 10             # reversing is always very slow, whatever the joystick says
OBSTACLE_STOP_CM = 25        # stop when something is closer than this
OBSTACLE_CLEAR_CM = 35       # drive on when it is further away than this

# line following (same as missions/07_smooth_line.py), measured on our table: [left, middle, right]
LINE_TABLE = [1026, 792, 1442]
LINE_TAPE = [125, 147, 220]
LINE_STEER = 30
LINE_SMOOTH = 0.3
LINE_OBSTACLE_CM = 15
line_angle = 0.0
line_position = 0.0
line_last_seen = 0.0
obstacle_waiting = False
at_edge = False              # so we only say it once per edge

DETECT_COLOR = 'red' # red, green, blue, yellow , orange, purple
last_values = {}

# init music player
User = os.popen('echo ${SUDO_USER:-$LOGNAME}').readline().strip()
UserHome = os.popen('getent passwd %s | cut -d: -f 6' %User).readline().strip()

music = Music()
utils.enable_speaker()
import modes                                   # voice, random, singing, person and object modes (tools/modes.py)
if os.geteuid() != 0:
    print('\033[33mPlay sound needs to be run with sudo.\033[m')

def horn(): 
    _status, _result = utils.run_command('sudo killall pulseaudio')
    if not modes.muted.is_set():
        music.sound_play_threading(f'{UserHome}/picar-x/sounds/car-double-horn.wav')

def say(text):
    """Speak through the car's speaker (German Piper voice, queued so driving doesn't wait)."""
    modes.say(text)


def edge_stop(grayscale):
    """True (and stop, and say so once) when there's no floor under the front sensors."""
    global at_edge
    if px.get_cliff_status(grayscale):
        px.stop()
        if not at_edge:
            at_edge = True
            say("Gestoppt, Kante erkannt")
        return True
    at_edge = False
    return False


def manual_obstacle_stop(distance):
    """When driving forward by hand: True (and stop, and say so once) if something is very close."""
    global obstacle_waiting
    if 0 < distance < LINE_OBSTACLE_CM:
        px.stop()
        if not obstacle_waiting:
            obstacle_waiting = True
            say("Gestoppt, Hindernis erkannt")
        return True
    obstacle_waiting = False
    return False


def avoid_obstacles(distance, grayscale):
    """Drive slowly; stop at an obstacle (and say so) or a table edge; go on when clear."""
    global obstacle_waiting
    if edge_stop(grayscale):
        return
    if obstacle_waiting:
        if distance < 0 or distance > OBSTACLE_CLEAR_CM:
            obstacle_waiting = False          # way is clear again
        else:
            px.stop()
            return
    if 0 < distance < OBSTACLE_STOP_CM:
        px.stop()
        obstacle_waiting = True
        say("Gestoppt, Hindernis erkannt")
        return
    px.set_dir_servo_angle(0)
    px.forward(AVOID_OBSTACLES_SPEED)

def get_status(val_list):
    _state = px.get_line_status(val_list)  # [bool, bool, bool], 0 means line, 1 means background
    if _state == [0, 0, 0]:
        return 'stop'
    elif _state[1] == 1:
        return 'forward'
    elif _state[0] == 1:
        return 'right'
    elif _state[2] == 1:
        return 'left'

def outHandle():
    global last_line_state, current_line_state
    if last_line_state == 'left':
        px.set_dir_servo_angle(-30)
        px.backward(10)
    elif last_line_state == 'right':
        px.set_dir_servo_angle(30)
        px.backward(10)
    while True:
        gm_val_list = px.get_grayscale_data()
        gm_state = get_status(gm_val_list)
        currentSta = gm_state
        if currentSta != last_line_state:
            break
    sleep(0.001)

def line_track(distance, grayscale):
    """Smooth line following (missions/07_smooth_line.py) with edge and obstacle stop."""
    global line_angle, line_position, line_last_seen, obstacle_waiting
    if edge_stop(grayscale):
        return
    if 0 < distance < LINE_OBSTACLE_CM:
        px.stop()
        line_last_seen = time.time()          # waiting doesn't count as losing the line
        if not obstacle_waiting:
            obstacle_waiting = True
            say("Gestoppt, Hindernis erkannt")
        return
    obstacle_waiting = False
    dark = [min(1.0, max(0.0, (LINE_TABLE[i] - grayscale[i]) / (LINE_TABLE[i] - LINE_TAPE[i]))) for i in range(3)]
    total = sum(dark)
    if total > 0.3:
        line_position = (dark[2] - dark[0]) / total
        line_last_seen = time.time()
    if time.time() - line_last_seen > 1:
        px.stop()                             # line lost: wait until it's back under the sensors
        return
    line_angle = LINE_SMOOTH * line_angle + (1 - LINE_SMOOTH) * LINE_STEER * line_position
    px.set_dir_servo_angle(line_angle)
    px.forward(LINE_TRACK_SPEED * (1 - 0.5 * abs(line_position)))

def camera_watchdog():
    """Restart the service if the camera picture freezes (vilib never recovers from a camera timeout)."""
    import hashlib
    time.sleep(15)                             # give the camera time to start
    last, same_since, waiting = None, time.time(), False
    while True:
        img = Vilib.img
        digest = hashlib.md5(img.tobytes()[::997]).hexdigest() if hasattr(img, "tobytes") else None
        if digest != last:
            last, same_since = digest, time.time()
        elif time.time() - same_since > 5:
            if modes.camera_can_wait():          # don't cut off a song: restart once it's over
                if not waiting:
                    print("camera picture frozen: restarting after the song", flush=True)
                waiting = True
                time.sleep(1)
                continue
            print("camera picture frozen for 5 s: restarting (systemd starts the service again)", flush=True)
            px.stop()
            os._exit(1)
        time.sleep(1)


def main():
    global speed

    ip = utils.get_ip()
    print('ip : %s'%ip)
    sc.set('video','http://'+ip+':9000/mjpg')

    Vilib.camera_start(vflip=False,hflip=False)
    Vilib.display(local=False, web=True)
    modes.init(px, Vilib)
    active_extra = None                        # which tools/modes.py mode is running
    was_auto = False                           # line or obstacle mode was on in the last pass
    threading.Thread(target=camera_watchdog, daemon=True).start()
    speak = None
    last_cmd = None
    prev_j = None
    ack_ts = 0
    web_driving = False
    last_q = None
    while True:
        # --- send data ---
        sc.set("A", speed)

        grayscale_data = px.get_grayscale_data()
        sc.set("D", grayscale_data )

        distance = px.ultrasonic.read(1)     # one quick try instead of get_distance()'s 10
        sc.set("F", distance)

        # --- control ---

        # # horn
        if sc.get('M') == True:
            horn()

        # speaker (J-key ack protocol: receive -> ack(1) -> execute -> done(0))
        # Note: the App clears the command as soon as it receives J:1, so the
        # action duration is enforced here (VOICE_ACTION_TIME), not by the App.
        j = sc.get('J')
        if j != prev_j:                       # edge on J value change (repeat commands trigger too)
            prev_j = j
            if j not in (None, ''):
                speak = j
                sc.set("J", 1)               # ack: App clears the pending command
                ack_ts = time.time()
                print(f'speaker: {speak}')
        # enforce the action duration on the device (works whether or not the App cleared J)
        if speak is not None and time.time() - ack_ts > VOICE_ACTION_TIME:
            sc.set("J", 0)                   # done
            speak = None

        # execute the voice action once per new command; hold it for VOICE_ACTION_TIME
        if speak is not None:
            if speak != last_cmd:
                last_cmd = speak
                if speak in ["forward", "move forward", "go forward", "move ahead"]:
                    px.forward(VOICE_SPEED)
                elif speak in ["backward", "move backward", "back up", "reverse"]:
                    px.backward(min(VOICE_SPEED, REVERSE_MAX))
                elif speak in ["left", "turn left", "from left", "go left"]:
                    px.set_dir_servo_angle(-30)
                    px.forward(60)
                    sleep(1.2)
                    px.set_dir_servo_angle(0)
                    px.stop()                 # turn done -> stop (no trailing forward)
                    sc.set("J", 0)           # finish immediately
                    speak = None
                    last_cmd = None
                elif speak in ["right", "turn right", "from right", "go right", "white", "rice"]:
                    px.set_dir_servo_angle(30)
                    px.forward(60)
                    sleep(1.2)
                    px.set_dir_servo_angle(0)
                    px.stop()                 # turn done -> stop (no trailing forward)
                    sc.set("J", 0)           # finish immediately
                    speak = None
                    last_cmd = None
                elif speak in ["stop", "halt", "brake"]:
                    px.stop()
                    sc.set("J", 0)           # stop is instant: finish immediately
                    speak = None
                    last_cmd = None
        elif last_cmd is not None:
            px.stop()                         # action finished -> stop the car
            last_cmd = None

        # line_track and avoid_obstacles
        web_mode = web.get_mode()
        line_track_switch = sc.get('I') == True or web_mode == "line"
        avoid_obstacles_switch = sc.get('E') == True or web_mode == "obstacle"
        extra = web_mode if web_mode in web.EXTRA_MODES else None
        if extra != active_extra:
            if extra:
                modes.start(extra)
            else:
                modes.stop()
            active_extra = extra
        if web.take_confirm():
            modes.confirm()
        web.set_telemetry(distance=distance, grayscale=grayscale_data, speed=speed, status=modes.status(),
                          objects=modes.objects())
        if extra:
            modes.step(distance, grayscale_data)
            time.sleep(0.01)                   # leave CPU for the camera and face/colour detection
            continue
        auto_now = line_track_switch == True or avoid_obstacles_switch == True
        if was_auto and not auto_now:                  # left line/obstacle mode: stop driving by itself
            px.stop()
            px.set_dir_servo_angle(0)
            speed = 0
        was_auto = auto_now
        if line_track_switch == True:
            speed = LINE_TRACK_SPEED
            line_track(distance, grayscale_data)
        elif avoid_obstacles_switch == True:
            speed = AVOID_OBSTACLES_SPEED
            avoid_obstacles(distance, grayscale_data)
    
        # joystick moving (voice command in progress -> joystick waits)
        web_drive = web.get_drive()
        if speak is None and line_track_switch != True and avoid_obstacles_switch != True and web_drive is not None:
            steer, speed = web_drive
            px.set_dir_servo_angle(utils.mapping(steer, -100, 100, -30, 30))
            if speed > 0 and edge_stop(grayscale_data):
                speed = 0                              # don't drive off the table
            elif speed > 0 and manual_obstacle_stop(distance):
                speed = 0                              # don't drive into things
            elif speed > 0:
                px.forward(speed)
            elif speed < 0:
                speed = -speed
                px.backward(min(speed, REVERSE_MAX))
            else:
                px.stop()
            web_driving = True
        elif speak is None and line_track_switch != True and avoid_obstacles_switch != True and web_driving:
            px.stop()                                  # page stopped sending: stop the car
            web_driving = False
        elif speak is None and line_track_switch != True and avoid_obstacles_switch != True:
            Joystick_K_Val = sc.get('K')
            if Joystick_K_Val != None and isinstance(Joystick_K_Val, list) and len(Joystick_K_Val) == 2:
                dir_angle = utils.mapping(Joystick_K_Val[0], -100, 100, -30, 30)
                speed = Joystick_K_Val[1]
                px.set_dir_servo_angle(dir_angle)
                if speed > 0:
                    px.forward(speed)
                elif speed < 0:
                    speed = -speed
                    px.backward(min(speed, REVERSE_MAX))
                else:
                    px.stop()

        # camera servos control
        web_head = web.take_head()
        if web_head is not None:
            px.set_cam_pan_angle(web_head[0])
            px.set_cam_tilt_angle(web_head[1])
        Joystick_Q_Val = sc.get('Q')
        if Joystick_Q_Val != last_q and isinstance(Joystick_Q_Val, list) and len(Joystick_Q_Val) == 2:
            last_q = Joystick_Q_Val
            pan = min(90, max(-90, Joystick_Q_Val[0]))
            tilt = min(65, max(-35, Joystick_Q_Val[1]))
            px.set_cam_pan_angle(pan)
            px.set_cam_tilt_angle(tilt)

        # image recognition
        n_value = sc.get('N')
        if n_value != last_values.get('N'):
            last_values['N'] = n_value
            if n_value == True:
                Vilib.color_detect(DETECT_COLOR)
            else:
                Vilib.color_detect("close")

        o_value = sc.get('O')
        if o_value != last_values.get('O'):
            last_values['O'] = o_value
            Vilib.face_detect_switch(o_value)  

        p_value = sc.get('P')
        if p_value != last_values.get('P'):
            last_values['P'] = p_value
            if not TF_SUPPORTED:
                print("[WARNING] Object detection is currently not available for this OS.")
            else:
                Vilib.object_detect_switch(p_value) 


if __name__ == "__main__":
    try:
        main()
    finally:
        print("stop and exit")
        px.stop()
        Vilib.camera_close()




