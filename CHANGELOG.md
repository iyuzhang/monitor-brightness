# Changelog

All notable changes are documented here. This project follows Semantic Versioning.

## [Unreleased]

## [0.2.0] - 2026-08-07

### Added

- Record custom increase/decrease shortcuts directly from the tray popup
- Persist shortcut settings per user with safe file permissions
- Restore-default action and Wayland guidance in the shortcut UI

### Fixed

- Correct python-xlib names for the default XF86 monitor brightness keys
- Ignore lock modifiers and reject unsafe unmodified typing keys

## [0.1.0] - 2026-08-07

### Added

- DDC/CI brightness control through ddcutil
- PyQt system tray popup with multi-monitor selection
- X11 brightness-key support and on-screen display
- Login autostart and one-command Ubuntu installer
- CLI and local single-instance command forwarding
- `doctor` diagnostics command

### Performance

- Cache the I²C bus instead of resolving a display number for every write
- Use fast DDC timing with a compatibility retry
- Coalesce stale slider writes while an I²C operation is running
