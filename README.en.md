# Monitor Brightness

[简体中文](README.md) | English

A lightweight external-monitor brightness controller for Ubuntu desktops. It changes the monitor's real backlight through DDC/CI and provides a tray slider, login autostart, CLI controls, and laptop-like brightness keys on X11.

![Monitor Brightness tray popup](docs/images/monitor-brightness-example.jpg)

## Features

- Tray slider for all monitors or an individual display
- Automatic `XF86MonBrightnessUp/Down` support on X11
- Record custom increase/decrease shortcuts directly in the tray popup
- CLI commands suitable for Wayland global shortcuts
- Coalesced slider writes, with automatic fallback if fast DDC timing fails
- KDE Plasma and GNOME on Ubuntu 22.04/24.04
- No network access, telemetry, or privileged background service

## Requirements

- An external monitor with DDC/CI enabled in its on-screen menu
- An Ubuntu or Debian-based distribution using `apt`
- A connection path that passes DDC/CI; some docks, KVMs, and adapters do not

Internal laptop eDP panels generally do not support DDC/CI and remain controlled by the desktop's native brightness service.

## Install

### Recommended: `.deb` package

Download `monitor-brightness_*_all.deb` from GitHub Releases and open it with your software center. Then launch “Monitor Brightness” from the application menu.

Or install it from the download directory:

```bash
sudo apt install ./monitor-brightness_*_all.deb
```

If the first launch reports an I²C permission error, log out and back in once.

### One-command source install

Download or clone the source, then run as your regular desktop user:

```bash
cd monitor-brightness
./install.sh
```

Do not run `sudo ./install.sh`. The installer requests authorization when installing packages and configuring I²C permissions, then launches the app. It starts automatically on later logins.

## Usage

Click the sun icon in the system tray, or use:

```bash
monitor-brightness up
monitor-brightness down 5
monitor-brightness set 60
monitor-brightness show
monitor-brightness doctor
```

The default keyboard step is 10%. Multiple monitors are synchronized by default and can also be selected individually in the popup.

### Configure brightness shortcuts

Open the tray popup and use the “Keyboard shortcuts” section. Click the decrease button and press `Fn+F5`, then click the increase button and press `Fn+F6`. Changes apply immediately and persist across logins; “Restore defaults” selects the standard XF86 brightness keys again.

Most keyboards do not expose `Fn` as a separate key. They translate `Fn+F5/F6` into standard monitor-brightness events, which the popup displays as an Fn brightness key. Function keys and modified combinations are also supported.

### X11 and Wayland

Default and custom brightness keys work automatically on X11. On a laptop with an external monitor, the desktop continues to adjust the internal panel while this app adjusts the external display.

Wayland does not allow an ordinary application to silently observe global keys. Bind these commands in your desktop's custom shortcut settings:

```text
XF86MonBrightnessUp   → monitor-brightness up
XF86MonBrightnessDown → monitor-brightness down
```

## Troubleshooting

Run:

```bash
monitor-brightness doctor
```

If no display is detected, enable DDC/CI in the monitor menu, test `ddcutil detect`, and rule out a dock, KVM, or adapter that blocks DDC/CI. NVIDIA's proprietary driver can require additional I²C configuration.

Please include the `doctor` output when filing a bug. Never run `monitor-brightness` with sudo.

## Uninstall

```bash
./install.sh --uninstall
```

The `ddcutil` package and the shared `i2c` group are intentionally retained because other DDC/CI applications may use them.

## Development

```bash
make test
```

Build the Debian package with `make deb`. Backend tests use a fake `ddcutil` and do not need a physical monitor. See [docs/architecture.md](docs/architecture.md).

## Privacy and security

The app does not use the network. X11 hotkey support receives keyboard events through XRecord, but only compares the two brightness-key keycodes and never stores other keys. The local command socket is mode `0600`. See [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
