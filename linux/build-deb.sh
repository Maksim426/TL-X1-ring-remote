#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RAW_VERSION="${1:-1.0.0}"
VERSION="${RAW_VERSION#v}"
if [[ ! "$VERSION" =~ ^[0-9] ]]; then
  VERSION="1.0.0~${VERSION}"
fi
VERSION="$(printf '%s' "$VERSION" | tr -c '0-9A-Za-z.+~:-' '-' | sed 's/^-*//;s/-*$//')"
if [[ -z "$VERSION" ]]; then
  VERSION="1.0.0"
fi
OUT_ARG="${2:-$SRC_DIR/dist}"
mkdir -p "$OUT_ARG"
OUT_DIR="$(cd "$OUT_ARG" && pwd)"
PKG_NAME="tl-x1-ring-remote"

WORK_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

BUILD_ROOT="$WORK_DIR/${PKG_NAME}_${VERSION}_all"
mkdir -p \
  "$BUILD_ROOT/DEBIAN" \
  "$BUILD_ROOT/usr/share/ring-remote" \
  "$BUILD_ROOT/usr/bin" \
  "$BUILD_ROOT/usr/share/applications" \
  "$BUILD_ROOT/etc/xdg/autostart" \
  "$BUILD_ROOT/usr/lib/systemd/user" \
  "$BUILD_ROOT/usr/lib/udev/rules.d"

install -m 644 "$SRC_DIR/config.py" "$BUILD_ROOT/usr/share/ring-remote/config.py"
sed -i "s/^VERSION = \".*\"/VERSION = \"${VERSION}\"/" "$BUILD_ROOT/usr/share/ring-remote/config.py"
install -m 755 "$SRC_DIR/ringd.py" "$BUILD_ROOT/usr/share/ring-remote/ringd.py"
install -m 755 "$SRC_DIR/gui.py" "$BUILD_ROOT/usr/share/ring-remote/gui.py"

cat > "$BUILD_ROOT/usr/bin/ring-remote" << 'EOF'
#!/usr/bin/env bash
case "${1:-}" in
  --daemon|--background|--bg)
    if command -v systemctl >/dev/null 2>&1 && systemctl --user cat ring-remote.service >/dev/null 2>&1; then
      if systemctl --user start ring-remote.service >/dev/null 2>&1; then
        exit 0
      fi
    fi
    exec /usr/bin/python3 /usr/share/ring-remote/ringd.py --daemon --if-not-running
    ;;
  --stop-daemon|--stop)
    if command -v systemctl >/dev/null 2>&1; then
      systemctl --user stop ring-remote.service >/dev/null 2>&1 || true
    fi
    exec /usr/bin/python3 /usr/share/ring-remote/ringd.py --stop
    ;;
  --status)
    exec /usr/bin/python3 /usr/share/ring-remote/ringd.py --status
    ;;
  *)
    exec /usr/bin/python3 /usr/share/ring-remote/gui.py "$@"
    ;;
esac
EOF
chmod 755 "$BUILD_ROOT/usr/bin/ring-remote"

cat > "$BUILD_ROOT/usr/bin/ringd" << 'EOF'
#!/usr/bin/env bash
exec /usr/bin/python3 /usr/share/ring-remote/ringd.py "$@"
EOF
chmod 755 "$BUILD_ROOT/usr/bin/ringd"

cat > "$BUILD_ROOT/usr/lib/systemd/user/ring-remote.service" << 'EOF'
[Unit]
Description=TL-X1 Ring Remote daemon (ringd)
After=bluetooth.target graphical-session.target
Wants=graphical-session.target

[Service]
Type=simple
ExecStart=/usr/bin/python3 /usr/share/ring-remote/ringd.py
Restart=always
RestartSec=2
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
EOF

cat > "$BUILD_ROOT/etc/xdg/autostart/ring-remote-daemon.desktop" << 'EOF'
[Desktop Entry]
Type=Application
Version=1.0
Name=Пульт TL-X1 (фоновый демон)
Comment=Фоновый сервис перехвата 7-кнопочного Bluetooth-пульта TL-X1
Exec=/usr/bin/ring-remote --daemon
Icon=audio-headphones-symbolic
Terminal=false
NoDisplay=true
Categories=Utility;
X-GNOME-Autostart-enabled=true
EOF

install -m 644 "$SRC_DIR/packaging/99-ring-remote.rules" "$BUILD_ROOT/usr/lib/udev/rules.d/99-ring-remote.rules"
install -m 644 "$SRC_DIR/packaging/io.github.ringremote.RingRemote.desktop" "$BUILD_ROOT/usr/share/applications/io.github.ringremote.RingRemote.desktop"

cat > "$BUILD_ROOT/DEBIAN/control" << EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.11), python3-evdev, python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1
Recommends: wireplumber | pulseaudio-utils, brightnessctl, wtype | xdotool, libnotify-bin, xdg-utils
Maintainer: Maksim Polienko <maksimpoliebko100@gmail.com>
Description: Управление 7-кнопочным Bluetooth-пультом TL-X1
 Перехватывает нажатия физических кнопок пульта TL-X1 (▲ ◄ ♡ ► ▼, ⏻, камера),
 поддерживает режимы, удержание смены режима и автоповтор через uinput.
 Поддерживает Hyprland/Caelestia и другие рабочие столы Linux.
EOF

cat > "$BUILD_ROOT/DEBIAN/postinst" << 'EOF'
#!/usr/bin/env bash
set -e
if command -v udevadm >/dev/null 2>&1; then
  udevadm control --reload-rules || true
  udevadm trigger --subsystem-match=input || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
echo "TL-X1 Ring Remote установлен."
echo "Добавьте пользователя в группу input: sudo usermod -aG input \$USER"
echo "Включите демон: systemctl --user enable --now ring-remote.service"
exit 0
EOF
chmod 755 "$BUILD_ROOT/DEBIAN/postinst"

DEB_PATH="$OUT_DIR/${PKG_NAME}_${VERSION}_all.deb"
rm -f "$DEB_PATH"
dpkg-deb --build --root-owner-group "$BUILD_ROOT" "$DEB_PATH"
chmod 644 "$DEB_PATH"

# 1. Портативный архив для любого дистрибутива (Arch, Fedora, NixOS и т.д.)
SRC_NAME="$(basename "$SRC_DIR")"
STAGE_DIR="$WORK_DIR/tar"
mkdir -p "$STAGE_DIR/$SRC_NAME"
tar \
  --exclude='./dist' \
  --exclude='./__pycache__' \
  --exclude='*.pyc' \
  -cf - -C "$SRC_DIR" . | tar -xf - -C "$STAGE_DIR/$SRC_NAME"
sed -i "s/^VERSION = \".*\"/VERSION = \"${VERSION}\"/" "$STAGE_DIR/$SRC_NAME/config.py"
TAR_PATH="$OUT_DIR/${PKG_NAME}-${VERSION}-${SRC_NAME}.tar.gz"
rm -f "$TAR_PATH"
tar -czf "$TAR_PATH" -C "$STAGE_DIR" "$SRC_NAME"
chmod 644 "$TAR_PATH"

# 2. Единый самораспаковывающийся установщик .sh (для любого Linux)
INSTALLER_PATH="$OUT_DIR/${PKG_NAME}-${VERSION}-${SRC_NAME}-installer.sh"
cat > "$INSTALLER_PATH" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

HAS_UDEV_FLAG=0
SKIP_DEFAULT_UDEV=0
for arg in "$@"; do
  case "$arg" in
    --with-udev|--without-udev) HAS_UDEV_FLAG=1 ;;
    --uninstall|-h|--help) SKIP_DEFAULT_UDEV=1 ;;
  esac
done

if [[ "$HAS_UDEV_FLAG" -eq 1 || "$SKIP_DEFAULT_UDEV" -eq 1 ]]; then
  PASS_ARGS=("$@")
else
  if ! command -v sudo >/dev/null 2>&1 && [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
    PASS_ARGS=("--without-udev" "$@")
  else
    PASS_ARGS=("--with-udev" "$@")
  fi
fi

awk '/^__ARCHIVE_BELOW__$/{flag=1;next} flag{print}' "$0" | base64 -d | tar -xz -C "$TMP_DIR"
INSTALL_SCRIPT="$(find "$TMP_DIR" -maxdepth 2 -type f -name 'install.sh' | head -n 1)"
if [[ -z "$INSTALL_SCRIPT" ]]; then
  echo "Ошибка: не найден install.sh внутри распакованного архива" >&2
  exit 1
fi
bash "$INSTALL_SCRIPT" "${PASS_ARGS[@]}"
exit $?

__ARCHIVE_BELOW__
EOF
base64 "$TAR_PATH" >> "$INSTALLER_PATH"
chmod 755 "$INSTALLER_PATH"

# Проверка, что все 3 файла созданы и непустые
for f in "$DEB_PATH" "$TAR_PATH" "$INSTALLER_PATH"; do
  if [[ ! -s "$f" ]]; then
    echo "Ошибка: не создан файл $f" >&2
    exit 1
  fi
done

echo "Собраны пакеты:"
ls -lh "$OUT_DIR"
