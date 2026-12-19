#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/ring-remote"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$HOME/.local/share/applications"
SYSTEMD_DIR="$HOME/.config/systemd/user"

echo "==> Установка Кольцо-пульт TL-X1 (ring-remote) для Linux"
mkdir -p "$APP_DIR" "$BIN_DIR" "$APPS_DIR" "$SYSTEMD_DIR"

install -m 644 "$SRC_DIR/config.py" "$APP_DIR/config.py"
install -m 755 "$SRC_DIR/ringd.py" "$APP_DIR/ringd.py"
install -m 755 "$SRC_DIR/gui.py" "$APP_DIR/gui.py"
install -m 755 "$SRC_DIR/ring-remote" "$BIN_DIR/ring-remote"
install -m 644 "$SRC_DIR/packaging/ring-remote.service" "$SYSTEMD_DIR/ring-remote.service"
install -m 644 "$SRC_DIR/packaging/io.github.ringremote.RingRemote.desktop" "$APPS_DIR/io.github.ringremote.RingRemote.desktop"

if [[ "${1:-}" == "--with-udev" ]] && command -v sudo >/dev/null 2>&1; then
  sudo install -m 644 "$SRC_DIR/packaging/99-ring-remote.rules" /etc/udev/rules.d/99-ring-remote.rules
  sudo udevadm control --reload-rules
  sudo udevadm trigger
  sudo usermod -aG input "$USER" || true
  echo "==> udev-правило установлено, пользователь '$USER' добавлен в группу input (перезайдите в сессию)"
fi

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
  systemctl --user enable --now ring-remote.service || true
fi

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

echo "==> Готово! Запуск GUI: ring-remote"
echo "==> Диагностика: python3 $APP_DIR/ringd.py --check"
