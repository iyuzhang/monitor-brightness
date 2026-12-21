"""Small, dependency-free wrapper around ddcutil.

The GUI deliberately keeps DDC/CI details in this module so the backend can be
tested without Qt and reused from the command line.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
import shutil
import subprocess
import threading
from typing import Callable, Iterable, Sequence


class BrightnessError(RuntimeError):
    """An actionable error that is safe to show to the user."""


@dataclass(frozen=True)
class Monitor:
    display: int
    name: str
    bus: int | None = None


Runner = Callable[[Sequence[str], float], subprocess.CompletedProcess[str]]


def _default_runner(argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


class DdcBackend:
    def __init__(self, runner: Runner = _default_runner, executable: str = "ddcutil") -> None:
        self.runner = runner
        self.executable = executable
        self._lock = threading.RLock()
        self._max_values: dict[int, int] = {}
        self._display_buses: dict[int, int] = {}

    def ensure_available(self) -> None:
        if self.runner is _default_runner and shutil.which(self.executable) is None:
            raise BrightnessError("没有找到 ddcutil，请先运行项目里的 ./install.sh")

    def _run(self, args: Sequence[str], timeout: float = 12.0) -> str:
        self.ensure_available()
        argv = [self.executable, *args]
        try:
            result = self.runner(argv, timeout)
        except subprocess.TimeoutExpired as exc:
            raise BrightnessError("显示器响应超时，请确认已在显示器菜单中开启 DDC/CI") from exc
        except OSError as exc:
            raise BrightnessError(f"无法运行 ddcutil：{exc}") from exc

        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            if "Permission denied" in detail or "EACCES" in detail:
                raise BrightnessError("没有 I²C 权限，请重新运行 ./install.sh 后注销并登录")
            message = detail.splitlines()[-1] if detail else f"退出码 {result.returncode}"
            raise BrightnessError(f"ddcutil 执行失败：{message}")
        return result.stdout

    def detect(self) -> list[Monitor]:
        output = self._run(["detect", "--brief"], timeout=20.0)
        displays = [int(value) for value in re.findall(r"(?mi)^\s*Display\s+(\d+)\s*$", output)]
        monitors: list[Monitor] = []
        for number in displays:
            # A stable, friendly model name is not present in every ddcutil
            # version's --brief output, so never make detection depend on it.
            block_match = re.search(
                rf"(?ms)^\s*Display\s+{number}\s*$.*?(?=^\s*Display\s+\d+\s*$|\Z)",
                output,
            )
            block = block_match.group(0) if block_match else ""
            model_match = re.search(r"(?mi)^[ \t]*(Model|Monitor):[ \t]*(\S[^\r\n]*)", block)
            name = f"显示器 {number}"
            if model_match:
                name = model_match.group(2).strip()
                if model_match.group(1).lower() == "monitor":
                    # The synopsis is MFG:model:serial. A serial number is not
                    # useful in the tray and should not leak into doctor logs.
                    synopsis = name.split(":")
                    if len(synopsis) >= 2:
                        name = f"{synopsis[0]} {synopsis[1]}"
            bus_match = re.search(r"(?mi)^\s*I2C bus:\s*/dev/i2c-(\d+)\s*$", block)
            bus = int(bus_match.group(1)) if bus_match else None
            monitors.append(Monitor(number, name, bus))

        with self._lock:
            self._max_values = {
                item.display: self._max_values[item.display]
                for item in monitors
                if item.display in self._max_values and self._display_buses.get(item.display) == item.bus
            }
            self._display_buses = {item.display: item.bus for item in monitors if item.bus is not None}

        if not monitors:
            raise BrightnessError("没有发现支持 DDC/CI 的外接显示器")
        return monitors

    @staticmethod
    def parse_vcp(output: str) -> tuple[int, int]:
        verbose = re.search(
            r"current\s+value\s*=\s*(\d+).*?max(?:imum)?\s+value\s*=\s*(\d+)",
            output,
            re.IGNORECASE | re.DOTALL,
        )
        if verbose:
            return int(verbose.group(1)), int(verbose.group(2))

        # ddcutil --terse output: VCP 10 C <current> <maximum>
        terse = re.search(r"(?mi)^\s*VCP\s+10\s+C\s+(\d+)\s+(\d+)\s*$", output)
        if terse:
            return int(terse.group(1)), int(terse.group(2))
        raise BrightnessError(f"无法解析显示器亮度：{output.strip() or '空响应'}")

    def get_percent(self, display: int) -> int:
        with self._lock:
            selection = self._selection_args(display)
            output = self._run([
                "getvcp",
                *selection,
                "--sleep-multiplier",
                "0.1",
                "--terse",
                "10",
            ])
            current, maximum = self.parse_vcp(output)
            if maximum <= 0:
                raise BrightnessError("显示器返回了无效的最大亮度")
            self._max_values[display] = maximum
            return round(current * 100 / maximum)

    def set_percent(self, display: int, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        with self._lock:
            maximum = self._max_values.get(display, 100)
            raw_value = round(percent * maximum / 100)
            selection = self._selection_args(display)
            try:
                self._run([
                    "setvcp",
                    *selection,
                    "--sleep-multiplier",
                    "0.1",
                    "--noverify",
                    "10",
                    str(raw_value),
                ])
            except BrightnessError:
                # Some displays need the standard DDC timing. Retrying without
                # the fast options keeps the responsive path broadly compatible.
                self._run(["setvcp", *selection, "10", str(raw_value)])

    def _selection_args(self, display: int) -> list[str]:
        bus = self._display_buses.get(display)
        if bus is not None:
            return ["--bus", str(bus)]
        return ["--display", str(display)]

    def selected(self, displays: Iterable[int] | None = None) -> list[Monitor]:
        monitors = self.detect()
        if displays is None:
            return monitors
        wanted = set(displays)
        selected = [monitor for monitor in monitors if monitor.display in wanted]
        if not selected:
            raise BrightnessError("指定的显示器当前不可用")
        return selected

    def read_first(self, displays: Iterable[int] | None = None) -> tuple[list[Monitor], int]:
        monitors = self.selected(displays)
        return monitors, self.get_percent(monitors[0].display)

    def set_all(self, percent: int, displays: Iterable[int] | None = None) -> list[Monitor]:
        monitors = self.selected(displays)
        errors: list[str] = []
        for monitor in monitors:
            try:
                self.set_percent(monitor.display, percent)
            except BrightnessError as exc:
                errors.append(f"{monitor.name}: {exc}")
        if errors:
            raise BrightnessError("；".join(errors))
        return monitors

    def adjust_all(self, delta: int, displays: Iterable[int] | None = None) -> int:
        monitors, current = self.read_first(displays)
        target = max(0, min(100, current + int(delta)))
        for monitor in monitors:
            self.set_percent(monitor.display, target)
        return target
