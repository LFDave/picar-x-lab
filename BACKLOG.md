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

## Ideas for more AI / camera modes

Roughly easiest first. "Local" = runs on the car, no internet.

- [ ] **Verkehrsschilder** (local): print stop / left / right / U-turn signs; the car obeys them while driving.
      vilib ships a traffic-sign model (`/opt/vilib/traffic_sign_150_dr0.2.tflite`).
- [ ] **QR-Schatzkarte** (local): QR codes on the floor or wall say "links", "tanzen", "sing"; the car drives from
      code to code. Kids can make their own codes. vilib has QR reading.
- [ ] **Ich sehe was, was du nicht siehst** (local): the car picks an object it sees and says its colour; the kid
      guesses by voice (Vosk grammar with the German object names).
- [ ] **Rotes Licht, grünes Licht** (local): the car says "grün" and looks away, then "rot" and watches; if it sees
      movement (frame difference) it says "Erwischt!".
- [ ] **Wächter** (local): guard a room; when it sees a person it says "Halt, wer da?" and saves a photo.
- [ ] **Eigene KI trainieren** (local model, trained in the browser): the kid takes photos of their own toys in
      Google Teachable Machine, exports a TFLite model, and the car recognises those toys. Real machine learning,
      great for learning how training data matters.
- [ ] **Haustier-Erkennung** (local): the car looks for our pet and barks or meows when it finds it.
      Step 1 needs no training: the object model already knows "dog" and "cat", so the car can react to any dog or
      cat and play a bark/meow sound. Step 2, to know *our* pet: a Teachable Machine model with the classes
      "unser Hund", "anderer Hund", "nichts" (30–100 photos each, from the car camera or phone), or, from very few
      photos, compare the camera picture with the pet's photo using a MobileNet feature vector (fun but less reliable).
- [ ] **Gesten-Steuerung** (local, needs MediaPipe for Python 3.13 on arm64, check first): open hand = stop,
      point left/right = steer.
- [ ] **Mit dem Auto reden / Was siehst du?** (cloud): speech-to-text, an LLM (for example Claude) for answers and
      for describing the camera picture, Piper for the voice. Needs an API key and sends the kid's voice and
      camera pictures to a cloud service: parent decision first.
