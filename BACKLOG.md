# Backlog

Improvements to make to this setup. Newest at the bottom.

- [ ] **SSH key in the imaging step.** Create the SSH key on the laptop *before* flashing
      (`ssh-keygen -t ed25519 -f ~/.ssh/picarx -N ""`) and paste `~/.ssh/picarx.pub` into Raspberry Pi Imager's
      SSH setting ("public-key authentication"), so the first login works with the key: no password, no `ssh-copy-id`.
      Update SETUP.md step 1 and 2 accordingly, including the `~/.ssh/config` `Host picarx` shortcut.
- [x] **Auto-start app control.** Done: `picarx-app` service (`tools/install_app_service.sh`); `tools/run.sh` pauses it. Run `~/picar-x/example/12.app_control.py` as a systemd service at boot, so the kid
      only switches the car on and opens the SunFounder Controller app. Needs: a way to stop it while running own
      programs (both use the motors), e.g. `sudo systemctl stop picarx-app`, and a note in README/SETUP.
- [ ] **HTTPS for the steering website.** `tools/web_control.py` switches to HTTPS once `/etc/picarx-web/cert.pem` and
      `key.pem` exist. Options: own CA with mkcert (install the CA once on every phone/laptop), or a real Let's Encrypt
      certificate for a domain with a DNS API (no device setup). Needed for the browser microphone and to avoid warnings.
