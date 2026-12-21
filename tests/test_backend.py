import subprocess
import unittest

from brightness_backend import BrightnessError, DdcBackend


class FakeRunner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, argv, timeout):
        self.calls.append((list(argv), timeout))
        return self.responses.pop(0)


def completed(stdout="", stderr="", returncode=0):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


class BackendTests(unittest.TestCase):
    def test_parse_terse_vcp(self):
        self.assertEqual(DdcBackend.parse_vcp("VCP 10 C 37 100\n"), (37, 100))

    def test_parse_verbose_vcp(self):
        text = "VCP code 0x10 (Brightness): current value = 62, max value = 100"
        self.assertEqual(DdcBackend.parse_vcp(text), (62, 100))

    def test_detects_multiple_displays_and_model(self):
        runner = FakeRunner([
            completed("Display 1\n   I2C bus: /dev/i2c-6\n   Model: Dell U2720Q\nDisplay 2\n")
        ])
        monitors = DdcBackend(runner=runner).detect()
        self.assertEqual(
            [(item.display, item.name, item.bus) for item in monitors],
            [(1, "Dell U2720Q", 6), (2, "显示器 2", None)],
        )

    def test_detect_ignores_blank_names_before_other_fields(self):
        runner = FakeRunner([
            completed(
                "Display 1\n   Model:   \n   Serial number: 1234\n"
                "Display 2\n   Monitor:\n   I2C bus: /dev/i2c-8\n"
            )
        ])
        monitors = DdcBackend(runner=runner).detect()
        self.assertEqual(
            [(item.name, item.bus) for item in monitors],
            [("显示器 1", None), ("显示器 2", 8)],
        )

    def test_set_percent_uses_cached_nonstandard_maximum(self):
        runner = FakeRunner([completed("VCP 10 C 25 50\n"), completed()])
        backend = DdcBackend(runner=runner)
        self.assertEqual(backend.get_percent(2), 50)
        backend.set_percent(2, 80)
        self.assertEqual(
            runner.calls[-1][0],
            [
                "ddcutil",
                "setvcp",
                "--display",
                "2",
                "--sleep-multiplier",
                "0.1",
                "--noverify",
                "10",
                "40",
            ],
        )

    def test_cached_bus_is_used_for_fast_writes(self):
        runner = FakeRunner([
            completed("Display 1\n   I2C bus: /dev/i2c-8\n   Monitor: LG:27UP850:123\n"),
            completed(),
        ])
        backend = DdcBackend(runner=runner)
        monitors = backend.detect()
        self.assertEqual(monitors[0].name, "LG 27UP850")
        backend.set_percent(1, 70)
        self.assertEqual(runner.calls[-1][0][2:4], ["--bus", "8"])

    def test_detect_falls_back_to_display_when_bus_disappears(self):
        runner = FakeRunner([
            completed("Display 1\n   I2C bus: /dev/i2c-8\n"),
            completed("Display 1\n"),
            completed("VCP 10 C 40 100\n"),
            completed(),
        ])
        backend = DdcBackend(runner=runner)
        backend.detect()
        backend.detect()
        backend.get_percent(1)
        backend.set_percent(1, 60)
        self.assertEqual(runner.calls[-2][0][2:4], ["--display", "1"])
        self.assertEqual(runner.calls[-1][0][2:4], ["--display", "1"])

    def test_detect_keeps_maximum_only_for_unchanged_bus(self):
        runner = FakeRunner([
            completed("Display 1\n   I2C bus: /dev/i2c-8\n"),
            completed("VCP 10 C 25 50\n"),
            completed("Display 1\n   I2C bus: /dev/i2c-8\n"),
            completed(),
            completed("Display 1\n   I2C bus: /dev/i2c-9\n"),
            completed(),
        ])
        backend = DdcBackend(runner=runner)
        backend.detect()
        backend.get_percent(1)
        backend.set_all(80)
        self.assertEqual(runner.calls[-1][0][-1], "40")
        backend.set_all(80)
        self.assertEqual(runner.calls[-1][0][2:4], ["--bus", "9"])
        self.assertEqual(runner.calls[-1][0][-1], "80")

    def test_fast_write_retries_with_standard_timing(self):
        runner = FakeRunner([
            completed(stderr="DDC communication failed", returncode=1),
            completed(),
        ])
        backend = DdcBackend(runner=runner)
        backend.set_percent(1, 45)
        self.assertEqual(len(runner.calls), 2)
        self.assertNotIn("--sleep-multiplier", runner.calls[-1][0])

    def test_permission_error_is_actionable(self):
        runner = FakeRunner([completed(stderr="open /dev/i2c-4: Permission denied", returncode=1)])
        with self.assertRaisesRegex(BrightnessError, "I²C 权限"):
            DdcBackend(runner=runner).detect()

    def test_missing_monitor_is_actionable(self):
        runner = FakeRunner([completed("No displays found\n")])
        with self.assertRaisesRegex(BrightnessError, "没有发现"):
            DdcBackend(runner=runner).detect()


if __name__ == "__main__":
    unittest.main()
