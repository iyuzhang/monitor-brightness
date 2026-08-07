#!/bin/sh
set -eu

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
APP_DIR=/opt/monitor-brightness
LAUNCHER=/usr/local/bin/monitor-brightness
DESKTOP_FILE=/usr/share/applications/monitor-brightness.desktop
AUTOSTART_DIR=${XDG_CONFIG_HOME:-"$HOME/.config"}/autostart

stop_running_app() {
    if command -v monitor-brightness >/dev/null 2>&1; then
        monitor-brightness quit >/dev/null 2>&1 || true
    fi
    systemctl --user stop monitor-brightness.service >/dev/null 2>&1 || true
    pkill -u "$(id -u)" -f '^python3 /opt/monitor-brightness/app\.py --tray$' 2>/dev/null || true
    pkill -u "$(id -u)" -f '^python3 /usr/lib/monitor-brightness/app\.py --tray$' 2>/dev/null || true
}

if [ "$(id -u)" -eq 0 ]; then
    echo "请用普通用户运行 ./install.sh（不要在前面加 sudo）；脚本会在需要时自行询问密码。" >&2
    exit 1
fi

if [ "${1:-}" = "--uninstall" ]; then
    echo "正在卸载显示器亮度…"
    stop_running_app
    sudo rm -f "$LAUNCHER" "$DESKTOP_FILE" \
        /usr/share/metainfo/io.github.iyuzhang.MonitorBrightness.metainfo.xml \
        /etc/udev/rules.d/60-monitor-brightness-i2c.rules \
        /etc/modules-load.d/monitor-brightness.conf
    sudo rm -f "$APP_DIR/app.py" "$APP_DIR/brightness_backend.py"
    sudo rmdir "$APP_DIR" 2>/dev/null || true
    rm -f "$AUTOSTART_DIR/monitor-brightness.desktop"
    echo "已卸载。i2c 用户组被保留，不影响系统。"
    exit 0
fi

if ! command -v apt-get >/dev/null 2>&1; then
    echo "此安装器目前支持 Ubuntu/Debian（需要 apt-get）。" >&2
    exit 1
fi

echo "即将安装 ddcutil、托盘界面和亮度键支持。sudo 只在安装时使用。"
if ! sudo apt-get update; then
    echo >&2
    echo "系统软件源更新失败，因此尚未安装任何程序。" >&2
    if grep -Rqs 'mirrors.tuna.tsinghua.edu.cn/ubuntu' \
        /etc/apt/sources.list /etc/apt/sources.list.d 2>/dev/null; then
        echo "检测到清华 Ubuntu 镜像源。该镜像不可用时，可将 ubuntu.sources 中的地址改为：" >&2
        echo "  https://archive.ubuntu.com/ubuntu" >&2
    fi
    echo "修复软件源并成功运行 sudo apt-get update 后，请重新执行 ./install.sh。" >&2
    exit 1
fi
sudo apt-get install -y ddcutil python3-pyqt5 python3-xlib

sudo groupadd --force i2c
sudo usermod -aG i2c "$(id -un)"
sudo install -Dm644 "$PROJECT_DIR/packaging/60-monitor-brightness-i2c.rules" \
    /etc/udev/rules.d/60-monitor-brightness-i2c.rules
sudo install -Dm644 "$PROJECT_DIR/packaging/i2c-dev.conf" \
    /etc/modules-load.d/monitor-brightness.conf
sudo modprobe i2c-dev
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=i2c-dev || true

sudo install -d -m755 "$APP_DIR"
sudo install -d -m755 /usr/local/bin /usr/share/applications /usr/share/metainfo
sudo install -m755 "$PROJECT_DIR/app.py" "$APP_DIR/app.py"
sudo install -m644 "$PROJECT_DIR/brightness_backend.py" "$APP_DIR/brightness_backend.py"
sudo install -m755 "$PROJECT_DIR/monitor-brightness" "$LAUNCHER"
sudo install -m644 "$PROJECT_DIR/packaging/monitor-brightness.desktop" "$DESKTOP_FILE"
sudo install -m644 "$PROJECT_DIR/packaging/io.github.iyuzhang.MonitorBrightness.metainfo.xml" \
    /usr/share/metainfo/io.github.iyuzhang.MonitorBrightness.metainfo.xml

mkdir -p "$AUTOSTART_DIR"
install -m644 "$PROJECT_DIR/packaging/monitor-brightness.desktop" \
    "$AUTOSTART_DIR/monitor-brightness.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    sudo update-desktop-database /usr/share/applications
fi

STARTED=false
if [ -n "${DISPLAY:-}" ] && monitor-brightness doctor >/dev/null 2>&1; then
    stop_running_app
    if command -v setsid >/dev/null 2>&1; then
        setsid -f "$LAUNCHER" --tray >/dev/null 2>&1
        STARTED=true
    fi
fi

echo
echo "安装完成。"
if [ "$STARTED" = true ]; then
    echo "  • 程序已启动，点击系统托盘里的太阳图标即可调节"
else
    echo "  • 请注销并重新登录一次，让 I²C 权限和开机自启生效"
fi
echo "  • X11 会自动响应键盘亮度键；Wayland 可把以下命令绑定为快捷键："
echo "      monitor-brightness up"
echo "      monitor-brightness down"
