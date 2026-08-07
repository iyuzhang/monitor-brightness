# Security policy

## Supported versions

Security fixes are applied to the latest version on the `main` branch.

## Design notes

- The application runs as the logged-in desktop user. There is no root daemon.
- Sudo is used only by the installer for apt packages, udev rules, and installed files.
- The local Unix socket is stored below `XDG_RUNTIME_DIR` and has mode `0600`.
- X11 hotkey support uses XRecord. It receives keyboard events but only compares brightness-key keycodes; events are not logged, persisted, or transmitted.
- The application has no network functionality or telemetry.

## Reporting a vulnerability

Please use GitHub's private security advisory feature instead of a public issue. Include the affected version, reproduction steps, and impact. Do not include private monitor serial numbers or unrelated system data.
