#!/usr/bin/env python3
"""Monitor Brightness tray app and command-line entry point."""

from __future__ import annotations

import argparse
from concurrent.futures import Future, ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
import socketserver
import sys
import tempfile
import threading
from typing import Any, Callable

from brightness_backend import BrightnessError, DdcBackend, Monitor


APP_ID = "monitor-brightness"
VERSION = "0.1.0"
DEFAULT_STEP = 10
SLIDER_DEBOUNCE_MS = 60


def runtime_socket() -> Path:
    configured = os.environ.get("XDG_RUNTIME_DIR")
    base = Path(configured) if configured else Path(tempfile.gettempdir()) / f"{APP_ID}-{os.getuid()}"
    return base / f"{APP_ID}.sock"


def send_to_running(command: str, value: int | None = None) -> bool:
    payload = json.dumps({"command": command, "value": value}).encode() + b"\n"
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(0.5)
    try:
        client.connect(str(runtime_socket()))
        client.sendall(payload)
        return True
    except OSError:
        return False
    finally:
        client.close()


class _IpcHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        try:
            request = json.loads(self.rfile.readline(4096))
            self.server.callback(str(request.get("command", "show")), request.get("value"))  # type: ignore[attr-defined]
        except (ValueError, TypeError, json.JSONDecodeError):
            return


class IpcServer:
    def __init__(self, callback: Callable[[str, int | None], None]) -> None:
        self.path = runtime_socket()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path.parent.chmod(0o700)
        if self.path.exists():
            self.path.unlink()
        self.server = socketserver.UnixStreamServer(str(self.path), _IpcHandler)
        self.path.chmod(0o600)
        self.server.callback = callback  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


def load_qt() -> dict[str, Any]:
    try:
        from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
        from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
        from PyQt6.QtWidgets import (
            QApplication,
            QComboBox,
            QFrame,
            QHBoxLayout,
            QLabel,
            QMenu,
            QPushButton,
            QSlider,
            QSystemTrayIcon,
            QVBoxLayout,
            QWidget,
        )
        compat = {
            "popup_flags": Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint,
            "osd_flags": Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint,
            "horizontal": Qt.Orientation.Horizontal,
            "translucent": Qt.WidgetAttribute.WA_TranslucentBackground,
            "no_activate": Qt.WidgetAttribute.WA_ShowWithoutActivating,
            "transparent": Qt.GlobalColor.transparent,
            "antialiasing": QPainter.RenderHint.Antialiasing,
            "tray_trigger": QSystemTrayIcon.ActivationReason.Trigger,
            "tray_warning": QSystemTrayIcon.MessageIcon.Warning,
        }
    except ImportError:
        try:
            from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
            from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
            from PyQt5.QtWidgets import (
                QAction,
                QApplication,
                QComboBox,
                QFrame,
                QHBoxLayout,
                QLabel,
                QMenu,
                QPushButton,
                QSlider,
                QSystemTrayIcon,
                QVBoxLayout,
                QWidget,
            )
            compat = {
                "popup_flags": Qt.Popup | Qt.FramelessWindowHint,
                "osd_flags": Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint,
                "horizontal": Qt.Horizontal,
                "translucent": Qt.WA_TranslucentBackground,
                "no_activate": Qt.WA_ShowWithoutActivating,
                "transparent": Qt.transparent,
                "antialiasing": QPainter.Antialiasing,
                "tray_trigger": QSystemTrayIcon.Trigger,
                "tray_warning": QSystemTrayIcon.Warning,
            }
        except ImportError as exc:
            raise BrightnessError("缺少图形界面组件，请运行项目里的 ./install.sh") from exc
    values = locals()
    values.update(compat)
    return values


def run_gui() -> int:
    qt = load_qt()
    QObject = qt["QObject"]
    pyqtSignal = qt["pyqtSignal"]
    QTimer = qt["QTimer"]
    Qt = qt["Qt"]
    QApplication = qt["QApplication"]
    QWidget = qt["QWidget"]
    QFrame = qt["QFrame"]
    QLabel = qt["QLabel"]
    QSlider = qt["QSlider"]
    QComboBox = qt["QComboBox"]
    QPushButton = qt["QPushButton"]
    QVBoxLayout = qt["QVBoxLayout"]
    QHBoxLayout = qt["QHBoxLayout"]
    QMenu = qt["QMenu"]
    QAction = qt["QAction"]
    QSystemTrayIcon = qt["QSystemTrayIcon"]
    QIcon = qt["QIcon"]
    QPainter = qt["QPainter"]
    QPen = qt["QPen"]
    QColor = qt["QColor"]
    QPixmap = qt["QPixmap"]
    popup_flags = qt["popup_flags"]
    osd_flags = qt["osd_flags"]
    horizontal = qt["horizontal"]
    translucent = qt["translucent"]
    no_activate = qt["no_activate"]
    transparent = qt["transparent"]
    antialiasing = qt["antialiasing"]
    tray_trigger = qt["tray_trigger"]
    tray_warning = qt["tray_warning"]

    class Signals(QObject):
        request = pyqtSignal(str, object)
        state = pyqtSignal(int, object)
        refreshed = pyqtSignal(object)
        write_finished = pyqtSignal(object)
        error = pyqtSignal(str)

    class Controller(QObject):
        def __init__(self) -> None:
            super().__init__()
            self.backend = DdcBackend()
            self.signals = Signals()
            self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ddc")
            self.monitors: list[Monitor] = []
            self.value = 50
            self.selected_display: int | None = None
            self.pending_value: int | None = None
            self.write_in_flight = False
            self.apply_timer = QTimer(self)
            self.apply_timer.setSingleShot(True)
            self.apply_timer.timeout.connect(self._submit_pending)
            self.signals.refreshed.connect(self._accept_refresh)
            self.signals.write_finished.connect(self._accept_write_result)

        def _done(self, future: Future[Any], success: Callable[[Any], None] | None = None) -> None:
            try:
                result = future.result()
                if success:
                    success(result)
            except Exception as exc:
                self.signals.error.emit(str(exc))

        def _read_state(self) -> tuple[list[Monitor], int]:
            monitors = self.backend.detect()
            selected = next(
                (item for item in monitors if item.display == self.selected_display),
                monitors[0],
            )
            return monitors, self.backend.get_percent(selected.display)

        def refresh(self) -> None:
            future = self.executor.submit(self._read_state)
            future.add_done_callback(
                lambda item: self._done(item, self.signals.refreshed.emit)
            )

        def _accept_refresh(self, result: tuple[list[Monitor], int]) -> None:
            self.monitors, self.value = result
            if self.selected_display is not None and not any(
                item.display == self.selected_display for item in self.monitors
            ):
                self.selected_display = None
            self.signals.state.emit(self.value, self.monitors)

        def select(self, display: int | None) -> None:
            self.selected_display = display
            self.refresh()

        def adjust(self, delta: int) -> None:
            self.set_value(self.value + delta)

        def set_value(self, value: int) -> None:
            self.value = max(0, min(100, int(value)))
            self.pending_value = self.value
            self.signals.state.emit(self.value, self.monitors)
            self.apply_timer.start(SLIDER_DEBOUNCE_MS)

        def _submit_pending(self) -> None:
            if self.pending_value is None or self.write_in_flight:
                return
            value, self.pending_value = self.pending_value, None
            targets = [
                item.display
                for item in self.monitors
                if self.selected_display is None or item.display == self.selected_display
            ]
            self.write_in_flight = True
            future = self.executor.submit(self._set_known_displays, value, targets)

            def finished(item: Future[Any]) -> None:
                try:
                    item.result()
                    self.signals.write_finished.emit(None)
                except Exception as exc:
                    self.signals.write_finished.emit(str(exc))

            future.add_done_callback(finished)

        def _accept_write_result(self, error: str | None) -> None:
            self.write_in_flight = False
            if error:
                self.signals.error.emit(error)
            if self.pending_value is not None:
                self.apply_timer.start(0)

        def _set_known_displays(self, value: int, targets: list[int]) -> None:
            # Detection is comparatively slow. Reuse the most recent scan while
            # the slider or an auto-repeating keyboard key is being used.
            if not targets:
                self.backend.set_all(value)
                return
            for display_number in targets:
                self.backend.set_percent(display_number, value)

        def close(self) -> None:
            self.executor.shutdown(wait=False, cancel_futures=True)

    class Popup(QFrame):
        selected = pyqtSignal(object)
        changed = pyqtSignal(int)

        def __init__(self) -> None:
            super().__init__(None, popup_flags)
            self.setObjectName("brightnessPopup")
            self.setFixedWidth(360)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(18, 16, 18, 16)
            top = QHBoxLayout()
            self.title = QLabel("外接显示器亮度")
            self.title.setStyleSheet("font-size: 16px; font-weight: 600")
            self.value_label = QLabel("--%")
            top.addWidget(self.title)
            top.addStretch()
            top.addWidget(self.value_label)
            layout.addLayout(top)
            self.slider = QSlider(horizontal)
            self.slider.setRange(0, 100)
            self.slider.setSingleStep(DEFAULT_STEP)
            self.slider.valueChanged.connect(self.changed.emit)
            layout.addWidget(self.slider)
            self.status = QLabel()
            self.status.setWordWrap(True)
            self.status.setStyleSheet("color: #d93025; padding: 4px 0")
            self.status.hide()
            layout.addWidget(self.status)
            bottom = QHBoxLayout()
            self.selector = QComboBox()
            self.selector.currentIndexChanged.connect(self._selection_changed)
            self.minus = QPushButton("−")
            self.plus = QPushButton("+")
            self.minus.setFixedWidth(42)
            self.plus.setFixedWidth(42)
            self.minus.clicked.connect(lambda: self.changed.emit(max(0, self.slider.value() - DEFAULT_STEP)))
            self.plus.clicked.connect(lambda: self.changed.emit(min(100, self.slider.value() + DEFAULT_STEP)))
            bottom.addWidget(self.selector, 1)
            bottom.addWidget(self.minus)
            bottom.addWidget(self.plus)
            layout.addLayout(bottom)
            self.setStyleSheet(
                "QFrame#brightnessPopup { background: palette(window); border: 1px solid palette(mid); border-radius: 10px; }"
                "QSlider { min-height: 32px; } QPushButton { min-height: 30px; font-size: 18px; }"
            )

        def _selection_changed(self, index: int) -> None:
            self.selected.emit(self.selector.itemData(index))

        def update_state(self, value: int, monitors: list[Monitor]) -> None:
            self.status.hide()
            self.slider.setEnabled(True)
            self.selector.setEnabled(True)
            self.minus.setEnabled(True)
            self.plus.setEnabled(True)
            self.slider.blockSignals(True)
            self.slider.setValue(value)
            self.slider.blockSignals(False)
            self.value_label.setText(f"{value}%")
            previous = self.selector.currentData()
            self.selector.blockSignals(True)
            self.selector.clear()
            self.selector.addItem(f"全部显示器（{len(monitors)}）", None)
            for monitor in monitors:
                self.selector.addItem(monitor.name, monitor.display)
            wanted = self.selector.findData(previous)
            self.selector.setCurrentIndex(max(0, wanted))
            self.selector.blockSignals(False)

        def show_error(self, message: str) -> None:
            self.status.setText(message)
            self.status.show()
            self.slider.setEnabled(False)
            self.selector.setEnabled(False)
            self.minus.setEnabled(False)
            self.plus.setEnabled(False)

    class Osd(QWidget):
        def __init__(self) -> None:
            super().__init__(None, osd_flags)
            self.setAttribute(translucent)
            self.setAttribute(no_activate)
            layout = QHBoxLayout(self)
            layout.setContentsMargins(22, 14, 22, 14)
            self.label = QLabel()
            self.label.setStyleSheet("background: rgba(25,25,25,220); color: white; border-radius: 12px; padding: 14px 24px; font-size: 18px;")
            layout.addWidget(self.label)
            self.timer = QTimer(self)
            self.timer.setSingleShot(True)
            self.timer.timeout.connect(self.hide)

        def display(self, value: int) -> None:
            self.label.setText(f"☀  外接显示器  {value}%")
            self.adjustSize()
            screen = QApplication.primaryScreen().availableGeometry()
            self.move(screen.center().x() - self.width() // 2, screen.bottom() - self.height() - 90)
            self.show()
            self.raise_()
            self.timer.start(900)

    def make_icon() -> Any:
        icon = QIcon.fromTheme("display-brightness-symbolic")
        if not icon.isNull():
            return icon
        pixmap = QPixmap(64, 64)
        pixmap.fill(transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(antialiasing)
        painter.setPen(QPen(QColor("#f4b400"), 5))
        painter.drawEllipse(22, 22, 20, 20)
        for x1, y1, x2, y2 in [(32, 5, 32, 15), (32, 49, 32, 59), (5, 32, 15, 32), (49, 32, 59, 32), (12, 12, 19, 19), (45, 45, 52, 52), (12, 52, 19, 45), (45, 19, 52, 12)]:
            painter.drawLine(x1, y1, x2, y2)
        painter.end()
        return QIcon(pixmap)

    app = QApplication(sys.argv[:1])
    app.setApplicationName("显示器亮度")
    app.setQuitOnLastWindowClosed(False)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        raise BrightnessError("当前桌面没有可用的系统托盘")

    controller = Controller()
    popup = Popup()
    osd = Osd()
    tray = QSystemTrayIcon(make_icon())
    tray.setToolTip("外接显示器亮度")
    menu = QMenu()
    show_action = QAction("调整亮度…")
    up_action = QAction("增加亮度")
    down_action = QAction("降低亮度")
    scan_action = QAction("重新扫描显示器")
    quit_action = QAction("退出")
    for action in [show_action, up_action, down_action, scan_action]:
        menu.addAction(action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)

    def show_popup() -> None:
        controller.refresh()
        popup.adjustSize()
        geometry = tray.geometry()
        if geometry.isValid():
            screen_object = QApplication.screenAt(geometry.center()) or QApplication.primaryScreen()
            screen = screen_object.availableGeometry()
            x = max(screen.left() + 8, min(
                geometry.center().x() - popup.width() // 2,
                screen.right() - popup.width() - 8,
            ))
            if geometry.center().y() < screen.center().y():
                y = geometry.bottom() + 8
            else:
                y = geometry.top() - popup.height() - 8
            popup.move(x, y)
        else:
            screen = QApplication.primaryScreen().availableGeometry()
            popup.move(screen.right() - popup.width() - 20, screen.top() + 50)
        popup.show()
        popup.raise_()

    def request(command: str, value: object = None) -> None:
        if command == "up":
            controller.adjust(int(value or DEFAULT_STEP))
            osd.display(controller.value)
        elif command == "down":
            controller.adjust(-int(value or DEFAULT_STEP))
            osd.display(controller.value)
        elif command == "set":
            controller.set_value(int(value))
            osd.display(controller.value)
        elif command == "refresh":
            controller.refresh()
        elif command == "quit":
            app.quit()
        else:
            show_popup()

    signals = Signals()
    signals.request.connect(request)
    if send_to_running("show"):
        return 0
    ipc = IpcServer(lambda command, value: signals.request.emit(command, value))
    ipc.start()

    popup.changed.connect(controller.set_value)
    popup.selected.connect(controller.select)
    controller.signals.state.connect(popup.update_state)
    def show_error(message: str) -> None:
        popup.show_error(message)
        tray.showMessage("显示器亮度", message, tray_warning, 5000)

    controller.signals.error.connect(show_error)
    show_action.triggered.connect(show_popup)
    up_action.triggered.connect(lambda: request("up", DEFAULT_STEP))
    down_action.triggered.connect(lambda: request("down", DEFAULT_STEP))
    scan_action.triggered.connect(controller.refresh)
    quit_action.triggered.connect(app.quit)
    tray.activated.connect(lambda reason: show_popup() if reason == tray_trigger else None)
    tray.show()

    hotkeys = X11BrightnessKeys(lambda delta: signals.request.emit("up" if delta > 0 else "down", abs(delta)))
    hotkeys.start()
    controller.refresh()

    def cleanup() -> None:
        ipc.close()
        controller.close()

    app.aboutToQuit.connect(cleanup)
    return app.exec()


class X11BrightnessKeys:
    """Observe brightness key presses through XRecord without grabbing them."""

    def __init__(self, callback: Callable[[int], None]) -> None:
        self.callback = callback
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        if os.environ.get("XDG_SESSION_TYPE", "x11").lower() != "x11" or not os.environ.get("DISPLAY"):
            return
        self.thread = threading.Thread(target=self._listen, name="brightness-keys", daemon=True)
        self.thread.start()

    def _listen(self) -> None:
        try:
            from Xlib import X, XK, display, protocol
            from Xlib.ext import record

            XK.load_keysym_group("xf86")
            local = display.Display()
            recorder = display.Display()
            up = local.keysym_to_keycode(XK.string_to_keysym("XF86MonBrightnessUp"))
            down = local.keysym_to_keycode(XK.string_to_keysym("XF86MonBrightnessDown"))

            def receive(reply: Any) -> None:
                if reply.category != record.FromServer or reply.client_swapped or not reply.data:
                    return
                data = reply.data
                while data:
                    event, data = protocol.rq.EventField(None).parse_binary_value(data, local.display, None, None)
                    if event.type == X.KeyPress:
                        if event.detail == up:
                            self.callback(DEFAULT_STEP)
                        elif event.detail == down:
                            self.callback(-DEFAULT_STEP)

            context = recorder.record_create_context(
                0,
                [record.AllClients],
                [{
                    "core_requests": (0, 0),
                    "core_replies": (0, 0),
                    "ext_requests": (0, 0, 0, 0),
                    "ext_replies": (0, 0, 0, 0),
                    "delivered_events": (0, 0),
                    "device_events": (X.KeyPress, X.KeyRelease),
                    "errors": (0, 0),
                    "client_started": False,
                    "client_died": False,
                }],
            )
            recorder.record_enable_context(context, receive)
        except Exception as exc:
            print(f"无法监听 X11 亮度键：{exc}", file=sys.stderr)


def direct_command(command: str, value: int | None) -> int:
    backend = DdcBackend()
    if command == "set":
        target = max(0, min(100, int(value if value is not None else 50)))
        backend.set_all(target)
    else:
        delta = int(value or DEFAULT_STEP)
        target = backend.adjust_all(delta if command == "up" else -delta)
    print(target)
    return 0


def doctor() -> int:
    backend = DdcBackend()
    print(f"Monitor Brightness {VERSION}")
    print(f"desktop={os.environ.get('XDG_CURRENT_DESKTOP', 'unknown')}")
    print(f"session={os.environ.get('XDG_SESSION_TYPE', 'unknown')}")
    monitors = backend.detect()
    for monitor in monitors:
        percent = backend.get_percent(monitor.display)
        bus = f"/dev/i2c-{monitor.bus}" if monitor.bus is not None else "unknown bus"
        print(f"display={monitor.display} bus={bus} brightness={percent}% name={monitor.name}")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="控制支持 DDC/CI 的外接显示器亮度")
    sub = parser.add_subparsers(dest="command")
    for name in ("up", "down"):
        item = sub.add_parser(name, help="增加/降低亮度")
        item.add_argument("value", type=int, nargs="?", default=DEFAULT_STEP, help="变化百分比（默认 10）")
    set_parser = sub.add_parser("set", help="设置绝对亮度")
    set_parser.add_argument("value", type=int, help="0 到 100")
    sub.add_parser("show", help="显示托盘调节窗口")
    sub.add_parser("refresh", help="重新扫描显示器")
    sub.add_parser("quit", help="退出正在运行的托盘程序")
    sub.add_parser("doctor", help="检查依赖、权限和显示器连接")
    parser.add_argument("--tray", action="store_true", help="启动托盘程序（默认行为）")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.command:
            value = getattr(args, "value", None)
            if args.command == "doctor":
                return doctor()
            if send_to_running(args.command, value):
                return 0
            if args.command == "quit":
                return 0
            if args.command in {"up", "down", "set"}:
                return direct_command(args.command, value)
        return run_gui()
    except BrightnessError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
