#!/usr/bin/env bash
# Run a mission on the car straight from this laptop, using the file as it is here
# (no commit or push needed).
#
#   tools/run.sh 7             runs missions/07_*.py
#   tools/run.sh my_playground runs missions/my_playground.py
#   tools/run.sh path/to/file.py
#
# Ctrl+C stops the program and the motors. Needs the "picarx" SSH shortcut (see SETUP.md).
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
# -t gives a real terminal, so Ctrl+C reaches the program and its "finally: px.stop()" runs.
ssh -t picarx 'sudo python3 -u /tmp/mission.py 2>&1 | grep --line-buffered -v -E "^(vilib|picamera)"'
