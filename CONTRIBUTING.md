# Contributing

Thanks for helping improve Monitor Brightness.

## Before opening an issue

Run `monitor-brightness doctor` and search existing issues. For hardware-related bugs, include:

- Ubuntu version and desktop environment
- X11 or Wayland
- Monitor model and connection type
- Whether DDC/CI is enabled in the monitor menu
- Output from `monitor-brightness doctor`
- Output from `ddcutil detect --brief`

Remove serial numbers or other identifiers if you consider them sensitive.

## Development

The backend has no third-party Python dependencies. The GUI needs PyQt5 or PyQt6, and X11 hotkeys need python-xlib.

```bash
make test
```

Keep DDC operations off the Qt main thread. New parsing or fallback behavior should include a backend unit test that uses `FakeRunner`; tests must not change a physical monitor.

## Pull requests

Keep changes focused, explain user-visible behavior, and update both READMEs when installation or usage changes. By contributing, you agree that your contribution is licensed under the MIT License.
