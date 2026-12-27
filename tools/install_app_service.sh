#!/usr/bin/env bash
# Install the phone-app remote control as a boot service on the car. Run ON THE PI from the repo folder:
#   bash tools/install_app_service.sh
set -euo pipefail
cd "$(dirname "$0")"
sed -e "s#/home/picaradm#$HOME#g" -e "s#PICARX_USER=picaradm#PICARX_USER=$USER#" picarx-app.service | sudo tee /etc/systemd/system/picarx-app.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now picarx-app
sleep 5
systemctl --no-pager --lines=8 status picarx-app
