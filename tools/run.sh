#!/usr/bin/env bash
# Run a mission on the car straight from this laptop, using the file as it is here
# (no commit or push needed).
#
#   tools/run.sh 7             runs missions/07_*.py
#   tools/run.sh my_playground runs missions/my_playground.py
#   tools/run.sh path/to/file.py
#
# Ctrl+C stops the program and the motors. Needs the "picarx" SSH shortcut (see SETUP.md).
# If the phone-app service runs, it is paused for the mission and started again afterwards.
set -euo pipefail
cd "$(dirname "$0")/.."

arg="${1:?usage: tools/run.sh <mission number | name | file.py>}"
if [ -f "$arg" ]; then
  file="$arg"
else
  [[ "$arg" =~ ^[0-9]$ ]] && arg="0$arg"
  matches=(missions/${arg}*.py)
  [ -f "${matches[0]}" ] || { echo "No mission matches '$1'. Missions:"; ls missions; exit 1; }
  file="${matches[0]}"
fi

echo ">>> $file -> car"
scp -q "$file" picarx:/tmp/mission.py

# The phone-app service uses the motors and the camera too: pause it, and start it again afterwards
# (also after Ctrl+C or an error).
# On exit (also after Ctrl+C or a dropped connection): stop a mission that may still run on the car
# (SIGINT, so its "finally: px.stop()" runs), then start the app service again if we paused it.
paused=0
cleaned=0
cleanup() {
  [ "$cleaned" = 1 ] && return; cleaned=1
  ssh picarx 'sudo pkill -INT -f "^python3 -u /tmp/mission.py" && sleep 1; true'
  if [ "$paused" = 1 ]; then echo ">>> resuming phone app control"; ssh picarx 'sudo systemctl start picarx-app'; fi
}
trap cleanup EXIT
trap 'cleanup; exit 130' INT TERM HUP
if ssh picarx 'systemctl is-active --quiet picarx-app'; then
  echo ">>> pausing phone app control"
  ssh picarx 'sudo systemctl stop picarx-app'
  paused=1
fi

# -t gives a real terminal, so Ctrl+C reaches the program and its "finally: px.stop()" runs.
# run in the background and wait, so the traps above fire at once on a signal
ssh -t picarx 'sudo python3 -u /tmp/mission.py 2>&1 | grep --line-buffered -v -E "^(vilib|picamera)"' &
wait $!
