#!/bin/sh
set -eu
umask 022

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VERSION=$(tr -d '[:space:]' < "$PROJECT_DIR/VERSION")
OUTPUT_DIR=${1:-"$PROJECT_DIR/dist"}
BUILD_DIR=$(mktemp -d)
PACKAGE_ROOT="$BUILD_DIR/monitor-brightness"

cleanup() {
    rm -rf "$BUILD_DIR"
}
trap cleanup EXIT HUP INT TERM

mkdir -p \
    "$PACKAGE_ROOT/DEBIAN" \
    "$PACKAGE_ROOT/usr/bin" \
    "$PACKAGE_ROOT/usr/lib/monitor-brightness" \
    "$PACKAGE_ROOT/usr/share/applications" \
    "$PACKAGE_ROOT/usr/share/metainfo" \
    "$PACKAGE_ROOT/usr/share/doc/monitor-brightness" \
    "$PACKAGE_ROOT/etc/xdg/autostart" \
    "$PACKAGE_ROOT/usr/lib/modules-load.d" \
    "$OUTPUT_DIR"

sed "s/@VERSION@/$VERSION/g" \
    "$PROJECT_DIR/packaging/debian/control" > "$PACKAGE_ROOT/DEBIAN/control"
install -m755 "$PROJECT_DIR/packaging/debian/postinst" "$PACKAGE_ROOT/DEBIAN/postinst"
install -m755 "$PROJECT_DIR/monitor-brightness" "$PACKAGE_ROOT/usr/bin/monitor-brightness"
install -m755 "$PROJECT_DIR/app.py" "$PACKAGE_ROOT/usr/lib/monitor-brightness/app.py"
install -m644 "$PROJECT_DIR/brightness_backend.py" \
    "$PACKAGE_ROOT/usr/lib/monitor-brightness/brightness_backend.py"
install -m644 "$PROJECT_DIR/packaging/monitor-brightness.desktop" \
    "$PACKAGE_ROOT/usr/share/applications/monitor-brightness.desktop"
install -m644 "$PROJECT_DIR/packaging/io.github.iyuzhang.MonitorBrightness.metainfo.xml" \
    "$PACKAGE_ROOT/usr/share/metainfo/io.github.iyuzhang.MonitorBrightness.metainfo.xml"
install -m644 "$PROJECT_DIR/packaging/monitor-brightness.desktop" \
    "$PACKAGE_ROOT/etc/xdg/autostart/monitor-brightness.desktop"
install -m644 "$PROJECT_DIR/packaging/i2c-dev.conf" \
    "$PACKAGE_ROOT/usr/lib/modules-load.d/monitor-brightness.conf"
install -m644 "$PROJECT_DIR/README.md" "$PACKAGE_ROOT/usr/share/doc/monitor-brightness/README.md"
install -m644 "$PROJECT_DIR/LICENSE" "$PACKAGE_ROOT/usr/share/doc/monitor-brightness/copyright"

dpkg-deb --root-owner-group --build "$PACKAGE_ROOT" \
    "$OUTPUT_DIR/monitor-brightness_${VERSION}_all.deb"
