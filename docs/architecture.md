# Architecture

## Control flow

```text
tray slider / X11 keys / CLI
              │
              ▼
       Qt Controller queue
              │
              ▼
       DdcBackend worker
              │
              ▼
 ddcutil → /dev/i2c-N → monitor DDC/CI VCP 0x10
```

`app.py` owns the GUI, debounce timer, one-worker queue, X11 listener, and local IPC server. `brightness_backend.py` owns display discovery, ddcutil output parsing, value normalization, and actionable errors.

## Responsiveness

Display-number selection makes every new ddcutil process resolve attached displays. Discovery therefore caches each monitor's `/dev/i2c-N` bus and subsequent reads and writes select the bus directly.

Writes use `--sleep-multiplier 0.1 --noverify`. If a monitor rejects fast timing, the backend retries once with ddcutil's standard timing. The UI allows only one write in flight and retains only the newest pending slider value, preventing a long queue of obsolete values after a fast drag.

## Process model

Only one tray process is active. CLI invocations send a small JSON command over `$XDG_RUNTIME_DIR/monitor-brightness.sock`; the socket is accessible only to its owner. If the tray is not running, `up`, `down`, and `set` execute directly.

DDC calls run in a single-worker executor because monitor I²C transactions should be serialized. Results return to the Qt main thread through signals.

## Hotkeys

On X11, a daemon thread uses the Record extension to observe core key events without grabbing them away from the desktop. The default XF86 brightness keys or user-recorded combinations are matched by keysym and normalized modifiers. Settings are stored in `~/.config/monitor-brightness/config.json`. Wayland users bind the CLI commands through their compositor or desktop settings.

## Privileges

The installer adds the desktop user to the `i2c` group and installs a udev rule for `/dev/i2c-*`. The running application is never privileged. The `i2c-dev` module is configured to load at boot.
