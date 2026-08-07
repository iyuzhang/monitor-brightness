import json
from pathlib import Path
import tempfile
import unittest

from app import DEFAULT_SHORTCUTS, ShortcutSettings, shortcut_label


class ShortcutSettingsTests(unittest.TestCase):
    def test_defaults_are_brightness_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = ShortcutSettings(Path(directory) / "config.json")
            self.assertEqual(settings.shortcuts(), DEFAULT_SHORTCUTS)

    def test_custom_shortcut_is_private_and_persistent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            settings = ShortcutSettings(path)
            settings.set("down", "F5", 4 | 8)
            reloaded = ShortcutSettings(path)
            self.assertEqual(
                reloaded.shortcuts()["down"],
                {"keysym": "F5", "modifiers": 4 | 8},
            )
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_invalid_config_falls_back_to_defaults(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"shortcuts": {"up": {"keysym": 12}}}))
            settings = ShortcutSettings(path)
            self.assertEqual(settings.shortcuts()["up"], DEFAULT_SHORTCUTS["up"])

    def test_shortcut_label_is_readable(self):
        self.assertEqual(shortcut_label("F5", 4 | 8), "Ctrl+Alt+F5")
        self.assertEqual(
            shortcut_label("XF86_MonBrightnessDown", 0),
            "亮度降低键（Fn）",
        )


if __name__ == "__main__":
    unittest.main()
