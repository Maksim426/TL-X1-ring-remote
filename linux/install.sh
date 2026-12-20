#!/usr/bin/env bash
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/ring-remote"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$HOME/.local/share/applications"
SYSTEMD_DIR="$HOME/.config/systemd/user"

WITH_UDEV=0
INSTALL_DEPS=1
DO_UNINSTALL=0

for arg in "$@"; do
  case "$arg" in
    --with-udev) WITH_UDEV=1 ;;
    --without-udev) WITH_UDEV=0 ;;
    --no-deps) INSTALL_DEPS=0 ;;
    --uninstall) DO_UNINSTALL=1 ;;
    -h|--help)
      cat << 'EOF'
Использование: ./install.sh [ОПЦИИ]
  --with-udev     Установить правило udev и добавить пользователя в группу input (через sudo)
  --without-udev  Не устанавливать udev-правило
  --no-deps       Не проверять/не ставить системные пакеты Python/GTK4/evdev
  --uninstall     Удалить установленную пользовательскую копию
  -h, --help      Показать эту справку
EOF
      exit 0
      ;;
    *)
      echo "Неизвестный параметр: $arg (см. --help)" >&2
      exit 2
      ;;
  esac
done

if [[ "$DO_UNINSTALL" -eq 1 ]]; then
  exec bash "$SRC_DIR/uninstall.sh"
fi

run_privileged() {
  if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    return 1
  fi
}

check_and_install_deps() {
  if command -v python3 >/dev/null 2>&1 && python3 -c 'import evdev, gi; gi.require_version("Gtk","4.0"); gi.require_version("Adw","1"); from gi.repository import Gtk, Adw' >/dev/null 2>&1; then
    return 0
  fi

  echo "==> Проверка системных зависимостей (python3, evdev, GTK4, libadwaita)..."
  if command -v apt-get >/dev/null 2>&1; then
    run_privileged apt-get update && run_privileged apt-get install -y python3 python3-evdev python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 || true
  elif command -v pacman >/dev/null 2>&1; then
    run_privileged pacman -S --needed --noconfirm python python-evdev python-gobject gtk4 libadwaita || true
  elif command -v dnf >/dev/null 2>&1; then
    run_privileged dnf install -y python3 python3-evdev python3-gobject gtk4 libadwaita || true
  elif command -v zypper >/dev/null 2>&1; then
    run_privileged zypper install -y python3 python3-evdev python3-gobject gtk4 libadwaita || true
  else
    echo "Внимание: неизвестный пакетный менеджер. Установите python3, python-evdev, python-gobject, gtk4 и libadwaita вручную." >&2
  fi
}

echo "==> Установка Пульт TL-X1 (ring-remote) для Linux"
if [[ "$INSTALL_DEPS" -eq 1 ]]; then
  check_and_install_deps
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$APPS_DIR" "$SYSTEMD_DIR"

install -m 644 "$SRC_DIR/config.py" "$APP_DIR/config.py"
install -m 755 "$SRC_DIR/ringd.py" "$APP_DIR/ringd.py"
install -m 755 "$SRC_DIR/gui.py" "$APP_DIR/gui.py"
install -m 755 "$SRC_DIR/ring-remote" "$BIN_DIR/ring-remote"
install -m 755 "$SRC_DIR/uninstall.sh" "$APP_DIR/uninstall.sh"
install -m 644 "$SRC_DIR/packaging/ring-remote.service" "$SYSTEMD_DIR/ring-remote.service"
install -m 644 "$SRC_DIR/packaging/io.github.ringremote.RingRemote.desktop" "$APPS_DIR/io.github.ringremote.RingRemote.desktop"

AUTOSTART_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
mkdir -p "$AUTOSTART_DIR"
cat > "$AUTOSTART_DIR/ring-remote-daemon.desktop" << EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Пульт TL-X1 (фоновый демон)
Comment=Фоновый сервис перехвата 7-кнопочного Bluetooth-пульта TL-X1
Exec=$BIN_DIR/ring-remote --daemon
Icon=audio-headphones-symbolic
Terminal=false
NoDisplay=true
Categories=Utility;
X-GNOME-Autostart-enabled=true
EOF

if [[ "$WITH_UDEV" -eq 1 ]]; then
  if run_privileged install -m 644 "$SRC_DIR/packaging/99-ring-remote.rules" /etc/udev/rules.d/99-ring-remote.rules; then
    run_privileged udevadm control --reload-rules || true
    run_privileged udevadm trigger --subsystem-match=input || true
    if [[ -n "${USER:-}" && "${EUID:-$(id -u)}" -ne 0 ]]; then
      run_privileged usermod -aG input "$USER" || true
      echo "==> udev-правило установлено, пользователь '$USER' добавлен в группу input (перезайдите в сессию)"
    else
      echo "==> udev-правило установлено"
    fi
  else
    echo "Внимание: не удалось установить udev-правило (нет прав sudo/root)." >&2
  fi
fi

LOCK_FILE="${XDG_RUNTIME_DIR:-/tmp}/ring-remote-daemon.lock"
if [[ -f "$LOCK_FILE" ]]; then
  OLD_PID="$(tr -cd '0-9' < "$LOCK_FILE" 2>/dev/null || true)"
  if [[ -n "$OLD_PID" && -r "/proc/$OLD_PID/cmdline" ]] && grep -qa "ringd.py" "/proc/$OLD_PID/cmdline" 2>/dev/null; then
    kill -TERM "$OLD_PID" >/dev/null 2>&1 || true
    sleep 0.3
  fi
fi

STARTED_DAEMON=0
if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload >/dev/null 2>&1 || true
  systemctl --user enable ring-remote.service >/dev/null 2>&1 || true
  if systemctl --user restart ring-remote.service >/dev/null 2>&1 || systemctl --user start ring-remote.service >/dev/null 2>&1; then
    STARTED_DAEMON=1
  fi
fi
if [[ "$STARTED_DAEMON" -eq 0 ]] && command -v python3 >/dev/null 2>&1 && python3 -c 'import evdev' >/dev/null 2>&1; then
  python3 "$APP_DIR/ringd.py" --daemon --if-not-running >/dev/null 2>&1 || true
fi

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
fi

case ":${PATH}:" in
  *":${BIN_DIR}:"*) ;;
  *) echo "==> Примечание: добавьте $BIN_DIR в PATH или запускайте: $BIN_DIR/ring-remote" ;;
esac

echo "==> Готово! Запуск GUI: ring-remote (фоновый демон настроен в автозапуск)"
echo "==> Диагностика: python3 $APP_DIR/ringd.py --check"
