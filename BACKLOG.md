# Backlog

Improvements to make to this setup. Newest at the bottom.

- [ ] **SSH key in the imaging step.** Create the SSH key on the laptop *before* flashing
      (`ssh-keygen -t ed25519 -f ~/.ssh/picarx -N ""`) and paste `~/.ssh/picarx.pub` into Raspberry Pi Imager's
      SSH setting ("public-key authentication"), so the first login works with the key: no password, no `ssh-copy-id`.
      Update SETUP.md step 1 and 2 accordingly, including the `~/.ssh/config` `Host picarx` shortcut.
