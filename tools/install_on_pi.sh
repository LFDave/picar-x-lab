#!/usr/bin/env bash
# Installs the SunFounder PiCar-X software on a fresh Raspberry Pi OS (64-bit, Trixie).
# Follows https://docs.sunfounder.com/projects/picar-x-v20/en/latest/python/install_all_modules.html
# Run ON THE PI:   bash tools/install_on_pi.sh
set -euo pipefail

echo ">>> Updating the system (this can take a while)"
sudo apt update
sudo apt -y upgrade
sudo apt -y install git python3-pip python3-setuptools python3-smbus i2c-tools

echo ">>> Enabling I2C"
sudo raspi-config nonint do_i2c 0

cd ~
echo ">>> robot-hat"
[ -d robot-hat ] || git clone -b 2.5.x https://github.com/sunfounder/robot-hat.git --depth 1
(cd robot-hat && sudo python3 install.py)

echo ">>> vilib (camera)"
[ -d vilib ] || git clone https://github.com/sunfounder/vilib.git --depth 1
(cd vilib && sudo python3 install.py)

echo ">>> picar-x"
[ -d picar-x ] || git clone -b 2.1.x https://github.com/sunfounder/picar-x.git --depth 1
(cd picar-x && sudo pip3 install . --break-system-packages)

echo ">>> sunfounder-controller (phone app remote control)"
[ -d sunfounder-controller ] || git clone https://github.com/sunfounder/sunfounder-controller.git --depth 1
(cd sunfounder-controller && sudo pip3 install . --break-system-packages)

echo ">>> LiteRT (TensorFlow Lite) for object recognition (tools/vision.py)"
sudo pip3 install ai-edge-litert --break-system-packages

echo ">>> Sound (answer y to the questions)"
(cd robot-hat && sudo bash i2samp.sh)

echo
echo "Done. Reboot now with:  sudo reboot"
